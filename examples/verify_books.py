"""Independent oracle for the two authored Tide Marks books (not a general EPUB parser).

Reads fixed, known fixture members as data; never extracts files or executes a book.
No imports from the Ledger engine or fixture generator. No optional packages.
"""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile, ZIP_STORED
from xml.etree import ElementTree as ET
import argparse
import posixpath
import struct

X="{http://www.w3.org/1999/xhtml}"
OP="{http://www.idpf.org/2007/opf}"
C="{urn:oasis:names:tc:opendocument:xmlns:container}"
LANG="{http://www.w3.org/XML/1998/namespace}lang"
HASHES={"before.epub":"5a9ea9668b5935ae8a9cbf37554a2b95605a6ba0391d487336a0c2a53fa1e72c",
        "after.epub":"815877c71074f3f9f3e43ad688d5bb21658f6c61caf28031f311ae6c3d914563"}

def need(v,msg):
    if not v:raise ValueError(msg)

def inspect(path):
    rows={}
    with ZipFile(path) as z:
        need(z.testzip() is None,"damaged fixture")
        e=z.infolist()[0]
        need(e.filename=="mimetype" and e.compress_type==ZIP_STORED and z.read(e.filename)==b"application/epub+zip","mimetype")
        container=ET.fromstring(z.read("META-INF/container.xml"))
        package=container.find(C+"rootfiles/"+C+"rootfile").get("full-path")
        need(package=="EPUB/book.opf","rootfile")
        opf=ET.fromstring(z.read(package))
        manifest={x.get("id"):x for x in opf.find(OP+"manifest")}
        chapters=[manifest[n.get("idref")].get("href") for n in opf.find(OP+"spine")]
        need(chapters==["nav.xhtml","text/quay.xhtml","text/channel.xhtml","text/locker.xhtml"],"spine")
        paths={v.get("href") for v in manifest.values() if v.get("media-type")=="image/png"}
        need(len(paths)==7,"expected exactly seven graphic resources per edition")
        for doc in chapters:
            root=ET.fromstring(z.read("EPUB/"+doc))
            ids={k.get("id"):k for k in root.iter() if k.get("id")}
            for loc,fig in enumerate(root.iter(X+"figure"),1):
                img=fig.find(X+"img")
                ref=posixpath.normpath(posixpath.join(posixpath.dirname(doc),img.get("src")))
                need(ref in paths,"illustration not in manifest")
                data=z.read("EPUB/"+ref)
                need(data[:8]==b"\x89PNG\r\n\x1a\n" and struct.unpack(">IIBB",data[16:26])==(720,400,8,2),"expected RGB 720×400 PNG")
                textref=img.get("aria-describedby")
                description="".join(ids[textref].itertext()) if textref else ""
                cap=fig.find(X+"figcaption")
                key=fig.get("id") or f"anonymous-{loc}"
                need(key not in rows,"duplicate fixture anchor")
                rows[key]=dict(chapter=doc,ordinal=loc,art=sha256(data).hexdigest(),path=ref,alt=img.get("alt"),
                               caption="".join(cap.itertext()) if cap is not None else "",
                               desc=description,lang=fig.get(LANG) or root.get(LANG),role=img.get("role"))
    return rows

def verify(folder):
    for n,h in HASHES.items():
        need(sha256((folder/n).read_bytes()).hexdigest()==h, f"{n}: bytes differ from the frozen reference")
    a,b=(inspect(folder/n) for n in HASHES)
    need(len(a)==len(b)==9,"occurrence count")
    stable={"datum","float","scale","transect","badge-guide","badge-divider"}
    need({k for k in a if not k.startswith("anonymous-")}==stable|{"leadline"} and
         {k for k in b if not k.startswith("anonymous-")}==stable|{"vane"},"declared identities")
    need(a["datum"]==b["datum"],"datum is a control")
    need(a["float"]["art"]!=b["float"]["art"] and {k for k in a["float"] if a["float"][k]!=b["float"][k]}=={"art"},
         "float graphic alone changes; its resource path is identical")
    need(a["scale"]["art"]==b["scale"]["art"] and (a["scale"]["lang"],b["scale"]["lang"])==("en","fr") and
         all(a["scale"][k]!=b["scale"][k] for k in ("alt","desc","caption")),"scale text/language changes")
    need(a["transect"]["chapter"]=="text/channel.xhtml" and b["transect"]["chapter"]=="text/locker.xhtml" and
         a["transect"]["art"]==b["transect"]["art"] and a["transect"]["desc"]==b["transect"]["desc"]!="","transect moves intact")
    for book in (a,b):
        guide,divider=book["badge-guide"],book["badge-divider"]
        need(guide["art"]==divider["art"] and guide["alt"] and divider["alt"]=="" and divider["role"]=="presentation","reused image roles")
        marks=[v for k,v in book.items() if k.startswith("anonymous-")]
        need(len(marks)==2 and all(marks[0][k]==marks[1][k] for k in marks[0] if k!="ordinal"),"ambiguous marker set")
    return a,b

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path,nargs="?",default=Path(__file__).resolve().parent)
    try:verify(p.parse_args().folder)
    except (OSError,ValueError,KeyError) as e:p.exit(1,f"FAIL: {e}\n")
    print("PASS: original EPUB bytes, navigation, 7 graphics/9 occurrences per edition, expected content and identity changes.")
