"""Bounded, in-memory EPUB 3 reader. ZIP members are never extracted or executed."""
from __future__ import annotations

import hashlib
import io
import posixpath
import re
import stat
import struct
import zipfile
import zlib
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET

X = "{http://www.w3.org/1999/xhtml}"
S = "{http://www.w3.org/2000/svg}"
P = "{http://www.idpf.org/2007/opf}"
C = "{urn:oasis:names:tc:opendocument:xmlns:container}"
XML = "{http://www.w3.org/XML/1998/namespace}"
XLINK = "{http://www.w3.org/1999/xlink}"
TEXT_BREAKS = {X+tag for tag in (
    "address", "article", "aside", "blockquote", "br", "caption", "dd",
    "details", "div", "dl", "dt", "fieldset", "figcaption", "figure",
    "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6", "header",
    "hgroup", "hr", "legend", "li", "main", "nav", "ol", "p", "pre",
    "section", "summary", "table", "tbody", "td", "tfoot", "th", "thead",
    "tr", "ul",
)}
MIB = 1024 * 1024
MAX_BOOK = 96*MIB
MAX_XML = 4*MIB
MAX_OCC = 6000


class LedgerError(ValueError):
    """A data or delivery error. No original path or book text in the diagnostic."""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def clean(text):
    return " ".join((text or "").split())


def excerpt(text):
    return text if len(text)<=1400 else text[:1399]+"…"


def bounded(path,limit):
    path = Path(path)
    try:
        info = path.lstat()
    except FileNotFoundError:
        raise LedgerError("Input file not found.") from None
    if (not stat.S_ISREG(info.st_mode) or path.is_symlink()
            or getattr(info,"st_file_attributes",0) & getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0)):
        raise LedgerError("Input must be a regular, non-linked file.")
    if info.st_size>limit:
        raise LedgerError("Input exceeds its size limit.")
    with path.open("rb") as f:
        data = f.read(limit+1)
    if len(data)>limit:
        raise LedgerError("Input exceeds its size limit.")
    return data


def member_name(name):
    if (not name or name.startswith("/") or "\\" in name or ":" in name
            or any(ord(c)<32 or ord(c)==127 for c in name)
            or any(p in {"",".",".."} for p in name.rstrip("/").split("/"))):
        raise LedgerError("EPUB contains an unsafe archive member name.")
    return name


def resolve(doc,uri):
    """None means an inert external/opaque URL. Never turn this into a network request."""
    if not uri or any(ord(c)<32 for c in uri):
        return None
    try:
        loc = urlsplit(uri)
    except ValueError:
        return None
    if loc.scheme or loc.netloc or loc.query or uri.startswith(("/","\\")):
        return None
    name = unquote(loc.path,errors="strict") if loc.path else ""
    if not name:
        return (doc,unquote(loc.fragment))
    if name.startswith("/") or "\\" in name or ":" in name:
        raise LedgerError("Unsafe local EPUB reference.")
    path = posixpath.normpath(posixpath.join(posixpath.dirname(doc),name))
    return (member_name(path),unquote(loc.fragment))


def xmldata(data):
    if len(data)>MAX_XML:
        raise LedgerError("XML exceeds 4 MiB per document.")
    try:
        text = data.decode("utf-8-sig")
        if "\0" in text or re.search(r"<\?xml[^>]*encoding\s*=\s*['\"](?!utf-?8['\"])",text[:500],re.I):
            raise LedgerError("Only UTF-8 XML is supported.")
        text = re.sub(r"<!DOCTYPE\s+html\s*>","",text,flags=re.I)
        if re.search(r"<!\s*(ENTITY|DOCTYPE)\b",text,re.I):
            raise LedgerError("DTD and entity declarations are not accepted.")
        root = ET.fromstring(text)
    except (ET.ParseError,UnicodeError,ValueError) as e:
        if isinstance(e,LedgerError):
            raise
        raise LedgerError("Invalid UTF-8 XML document.") from None
    stack=[(root,1)]
    nodes=0
    while stack:
        el,depth=stack.pop()
        nodes+=1
        if depth>96 or nodes>80000:
            raise LedgerError("XML tree exceeds depth or node limit.")
        if XML+"base" in el.attrib or el.tag == X+"base":
            raise LedgerError("Custom XML/HTML base URLs are not supported.")
        stack.extend((child,depth+1) for child in el)
    return root


def display_text(el):
    if el is None:
        return ""
    # Script/style are inert and also excluded from text evidence.
    parts=[]
    def add(e):
        if e.tag not in {X+"script",X+"style",S+"script",S+"style"}:
            # Preserve source line/block boundaries without splitting words
            # across inline markup. This does not attempt to compute CSS layout.
            if e.tag in TEXT_BREAKS:
                parts.append(" ")
            if e.text:
                parts.append(e.text)
            for child in e:
                add(child)
                if child.tail:
                    parts.append(child.tail)
            if e.tag in TEXT_BREAKS:
                parts.append(" ")
    add(el)
    value=clean("".join(parts))
    if len(value)>48000:
        raise LedgerError("An evidence text node exceeds 48,000 characters.")
    return value


def preflight(raw):
    # Bound the central directory before ZipFile allocates one object per member.
    end=raw.rfind(b"PK\x05\x06",max(0,len(raw)-65557))
    if end<0 or end+22>len(raw):
        raise LedgerError("Invalid ZIP end record.")
    disk,start,on_disk,count,cdsize,offset,comment=struct.unpack_from("<4H2IH",raw,end+4)
    if (disk or start or on_disk!=count or not 0<count<=4096 or cdsize>8*MIB
            or offset+cdsize!=end or end+22+comment!=len(raw)):
        raise LedgerError("Unsupported multi-disk, ZIP64 or oversized central directory.")
    pos=offset
    for _ in range(count):
        if pos+46>end or raw[pos:pos+4]!=b"PK\x01\x02":
            raise LedgerError("Invalid ZIP directory record.")
        n,x,c=struct.unpack_from("<3H",raw,pos+28)
        pos+=46+n+x+c
    if pos!=end:
        raise LedgerError("ZIP directory count or size mismatch.")


class Thumbnails(dict):
    """Budget attempts as well as successful encodings, across both editions."""
    def __init__(self):
        super().__init__()
        self.attempts=0
        self.pixels=0
        self.bytes_tried=0

    def try_add(self,digest,data):
        if (digest in self or len(data)<24 or not data.startswith(b"\x89PNG\r\n\x1a\n")
                or self.attempts>=128 or self.bytes_tried+len(data)>48*MIB):
            return
        width,height=struct.unpack_from(">II",data,16)
        pixels=width*height
        if pixels>1024**2 or self.pixels+pixels>16*1024**2:
            return
        self.attempts+=1
        self.pixels+=pixels
        self.bytes_tried+=len(data)
        from .preview import safe_png
        encoded=safe_png(data)
        if encoded and sum(map(len,self.values()))+len(encoded)<=8*MIB:
            self[digest]=encoded


class Archive:
    def __init__(self,raw):
        preflight(raw)
        self.z=zipfile.ZipFile(io.BytesIO(raw))
        entries=self.z.infolist()
        if not entries or len(entries)>4096:
            raise LedgerError("EPUB member count exceeds limit or is empty.")
        self.names=set()
        total=0
        for e in entries:
            n=member_name(e.orig_filename)
            if (n in self.names or e.flag_bits&1 or e.compress_type not in (0,8)
                    or stat.S_IFMT(e.external_attr>>16) not in (0,stat.S_IFREG,stat.S_IFDIR)
                    or e.file_size>24*MIB):
                raise LedgerError("Duplicate, encrypted, special or unsupported EPUB member.")
            self.names.add(n)
            total+=e.file_size
        if total>192*MIB:
            raise LedgerError("Expanded EPUB exceeds 192 MiB.")
        if (entries[0].filename!="mimetype" or entries[0].compress_type!=0
                or self.read("mimetype")!=b"application/epub+zip"):
            raise LedgerError("Not an EPUB: missing first uncompressed mimetype.")
        if "META-INF/encryption.xml" in self.names:
            raise LedgerError("Encrypted or obfuscated editions are not supported.")
        self.docs={}
        self.xml_total=0
        self.digests={}
        self.idmaps={}

    def read(self,name):
        if name not in self.names or name.endswith("/"):
            raise LedgerError("EPUB references a missing local file.")
        return self.z.read(name)

    def xml(self,name):
        if name not in self.docs:
            data=self.read(name)
            self.xml_total+=len(data)
            if self.xml_total>24*MIB:
                raise LedgerError("Combined XML exceeds 24 MiB.")
            self.docs[name]=xmldata(data)
        return self.docs[name]

    def ids(self,doc):
        if doc not in self.idmaps:
            ids={}
            for e in self.xml(doc).iter():
                k=e.get("id") or e.get(XML+"id")
                if k:
                    ids[k]=e if k not in ids else None
            self.idmaps[doc]=ids
        return self.idmaps[doc]


def _parse(raw,side,thumbs,warnings):
    book=Archive(raw)
    root=book.xml("META-INF/container.xml")
    files=root.findall(f"{C}rootfiles/{C}rootfile")
    if len(files)!=1 or root.tag!=C+"container":
        raise LedgerError("Expected exactly one EPUB rendition/rootfile.")
    opf=member_name(files[0].get("full-path",""))
    package=book.xml(opf)
    if package.tag!=P+"package" or not re.fullmatch(r"3(?:\.\d+)*",package.get("version","")):
        raise LedgerError("Only EPUB 3 packages are supported.")
    items,media={},{}
    for m in package.findall(f"{P}manifest/{P}item"):
        iid=m.get("id")
        target=resolve(opf,m.get("href",""))
        if not iid or iid in items:
            raise LedgerError("Missing or duplicate manifest ID.")
        items[iid]=(target,m.get("media-type",""))
        if target:
            if target[0] in media:
                raise LedgerError("Duplicate local resource in manifest.")
            media[target[0]]=m.get("media-type","")
    refs=package.findall(f"{P}spine/{P}itemref")
    if not refs or len(refs)>512:
        raise LedgerError("Expected a nonempty spine with at most 512 items.")
    if len({ref.get("idref") for ref in refs}) != len(refs):
        raise LedgerError("Repeated spine item references are not supported.")
    rows=[]
    for spine_no,ref in enumerate(refs,1):
        item=items.get(ref.get("idref"))
        if not item or not item[0] or item[1] not in {"application/xhtml+xml","image/svg+xml"}:
            raise LedgerError("Unsupported nonlocal or non-XHTML/SVG spine document.")
        doc=item[0][0]
        root=book.xml(doc)
        if root.tag not in {X+"html",S+"svg"}:
            raise LedgerError("Spine media type and root element disagree.")
        parents={c:e for e in root.iter() for c in e}
        preorder=list(root.iter())
        ids=book.ids(doc)
        if any(e.tag in {X+"script",X+"iframe",S+"script"} for e in preorder):
            warnings.add("Scripts and embedded browsing contexts were not evaluated; dynamic imagery is outside this static inventory.")
        figure_total=sum(1 for e in preorder if e.tag in {X+"img",S+"svg",X+"object"})
        if len(rows)+figure_total>MAX_OCC:
            raise LedgerError("Maximum supported figure count exceeded.")
        # A paragraph or heading contributes only its text, never active content.
        nearby={}
        following={}
        headings={}
        starts={X+"section",X+"article",X+"body",X+"aside"}
        def chain(e):
            while e is not None:
                yield e
                e=parents.get(e)
        def nearest(e,tags):
            return next((a for a in chain(e) if a.tag in tags),None)
        def evidence_node(e):
            return e.tag==X+"p" and nearest(e,{X+"figure",X+"figcaption"}) is None
        section_of={e:nearest(e,starts) for e in preorder}
        previous={}
        htags={X+f"h{i}" for i in range(1,7)}
        for e in preorder:
            scope=section_of[e]
            if e.tag in htags:
                headings[scope]=display_text(e)
            if evidence_node(e):
                previous[scope]=display_text(e)
            nearby[e]=(headings.get(scope,""),previous.get(scope,""))
        future={}
        for e in reversed(preorder):
            scope=section_of[e]
            following[e]=future.get(scope,"")
            if evidence_node(e):
                future[scope]=display_text(e)
        ordinal=0
        def lang(e):
            return next((a.get(XML+"lang") or a.get("lang") or "" for a in chain(e)
                         if XML+"lang" in a.attrib or "lang" in a.attrib),"")
        for e in preorder:
            kind={X+"img":"img",S+"svg":"svg",X+"object":"object"}.get(e.tag)
            if kind=="object" and not e.get("type","").startswith("image/"):
                warnings.add("Non-image object content is outside the static occurrence inventory.")
                continue
            if not kind or any(a.tag in {S+"svg",X+"script",X+"style",X+"iframe"} for a in chain(parents.get(e))):
                continue
            ordinal+=1
            blockers=[]
            fig=nearest(e,{X+"figure"})
            cap=next((c for c in fig if c.tag==X+"figcaption"),None) if fig is not None else None
            anchor=e.get("id") or (fig.get("id","") if fig is not None else "")
            if anchor and ids.get(anchor) is None:
                blockers.append("duplicate-id")
                anchor=""
            if nearest(e,{X+"picture"}) is not None or e.get("srcset"):
                blockers.append("alternate-sources")
            if kind=="svg":
                # XML fingerprint only: SVG may depend on CSS, fonts, use or linked images.
                asset=doc+"#"+(anchor or "inline-svg")
                digest=sha(ET.tostring(e,encoding="utf-8"))
                blockers.append("vector-rendering-not-verified")
            else:
                uri=e.get("src" if kind=="img" else "data","")
                target=resolve(doc,uri)
                asset=("#".join(target).rstrip("#") if target else "[external or omitted]") 
                digest=""
                if target and target[0] in book.names and media.get(target[0],"").startswith("image/"):
                    name=target[0]
                    if name not in book.digests:
                        data=book.read(name)
                        book.digests[name]=sha(data)
                        if media[name]=="image/png" and thumbs is not None:
                            thumbs.try_add(book.digests[name],data)
                    digest=book.digests[name]
                    if media[name]=="image/svg+xml":
                        blockers.append("vector-rendering-not-verified")
                    elif media[name] not in {"image/png","image/jpeg","image/gif","image/webp"}:
                        blockers.append("unverified-image-format")
                else:
                    blockers.append("unavailable-resource")
            caption=display_text(cap)
            alt=e.get("alt")
            label=e.get("aria-label","")
            def id_text(tokens):
                result=[]
                for token in tokens.split():
                    obj=ids.get(token)
                    if obj is None:
                        blockers.append("unresolved-description")
                    else:
                        result.append(display_text(obj))
                return clean(" ".join(result))
            if e.get("aria-labelledby"):
                label=id_text(e.get("aria-labelledby"))
            label=clean(label) or (display_text(e.find(S+"title")) if kind=="svg" else "")
            des=[]
            for attr in ("aria-describedby","aria-details"):
                if e.get(attr):
                    des.append(id_text(e.get(attr)))
            if e.get("longdesc"):
                link=resolve(doc,e.get("longdesc"))
                if (link and media.get(link[0])=="application/xhtml+xml" and link[0] in book.names):
                    target=book.ids(link[0]).get(link[1]) if link[1] else book.xml(link[0]).find(X+"body")
                    if target is None:
                        blockers.append("unresolved-description")
                    else:
                        des.append(display_text(target))
                else:
                    blockers.append("unresolved-description")
            if kind=="svg" and e.find(S+"desc") is not None:
                des.append(display_text(e.find(S+"desc")))
            description=clean(" ".join(des))
            relation=sha(repr([(att,e.get(att,"")) for att in ("aria-describedby","aria-details","longdesc","aria-labelledby")]).encode("utf8"))
            hidden=any(a.get("aria-hidden","").lower()=="true" or "hidden" in a.attrib for a in chain(e))
            role=e.get("role","").strip().lower()
            decorative=hidden or role in {"presentation","none"} or (kind=="img" and alt=="")
            if decorative and (clean(alt) or label):
                blockers.append("conflicting-role")
            lang_val=lang(e)
            if not lang_val:
                blockers.append("language-unspecified")
            context=" · ".join(v for v in (*nearby[e],following[e]) if v)
            if not context:
                blockers.append("context-unavailable")
            title=clean(e.get("title",""))
            if not title and fig is not None:
                title=clean(fig.get("title",""))
            # Keep evidence fingerprints over complete text; excerpts never decide equivalence.
            fields=dict(alt=alt,caption=caption,lang=lang_val,context=context,longdesc=description,
                        accessible_label=label,role=role,title=title,caption_lang=lang(cap) if cap is not None else "")
            sig={k:sha((("\0" if v is None else "\1"+v)).encode("utf8")) for k,v in fields.items()}
            rows.append(dict(id=f"{side}{len(rows)+1:04d}",chapter=doc,spine=spine_no,ordinal=ordinal,
                             element_id=anchor,kind=kind,asset=asset,asset_sha256=digest,relation_sha256=relation,decorative=decorative,
                             hidden=hidden,blockers=sorted(set(blockers)),text_sha256=sig,
                             **{k:excerpt(v) if v is not None else None for k,v in fields.items()}))
    reused=defaultdict(list)
    for occurrence in rows:
        if occurrence["asset_sha256"]:
            reused[occurrence["asset_sha256"]].append(occurrence)
    roles={h:{e["decorative"] for e in peers} for h,peers in reused.items()}
    for occurrence in rows:
        h=occurrence["asset_sha256"]
        peers=reused.get(h,[])
        occurrence["reuse_count"]=len(peers)
        occurrence["mixed_roles"]=len(roles.get(h,()))>1
        occurrence["reuse_ids"]=[e["id"] for e in peers[:9] if e["id"]!=occurrence["id"]][:8]
    book.z.close()
    return rows


def read_edition(path,side,thumbs,warnings):
    data=bounded(path,MAX_BOOK)
    try:
        return sha(data),_parse(data,side,thumbs,warnings)
    except (zipfile.BadZipFile,zlib.error,UnicodeError,NotImplementedError,RecursionError,RuntimeError,EOFError):
        raise LedgerError("Unreadable, damaged or unsupported EPUB archive.") from None
