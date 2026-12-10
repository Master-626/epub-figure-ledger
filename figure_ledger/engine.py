"""Occurrence-level evidence matching and version-bound, non-mutating editorial decisions."""
from __future__ import annotations

from collections import defaultdict
import json
from .prior import bind_prior, valid_note

from .epub import LedgerError, Thumbnails, bounded, read_edition

FIELDS=("alt","decorative","longdesc")
ACTIONS={"accept","revise","defer"}
FIELD_ACTIONS={"inherit","reviewed","defer"}


def align(a,b):
    left={x["id"]:x for x in a}
    right={x["id"]:x for x in b}
    groups=[]
    def match(key,basis,check=lambda x,y:True):
        bins=defaultdict(lambda:[[],[]])
        for index,items in enumerate((left,right)):
            for x in items.values():
                k=key(x)
                if k is not None:
                    bins[k][index].append(x)
        for old,new in bins.values():
            if len(old)==len(new)==1 and check(old[0],new[0]):
                left.pop(old[0]["id"])
                right.pop(new[0]["id"])
                groups.append((basis,old,new))

    # No position, spine index, filename or similarity score can create a match.
    match(lambda o:(o["chapter"],o["element_id"]) if o["element_id"] else None,"stable-id")
    total=[]
    for edition in (a,b):
        counts=defaultdict(int)
        for o in edition:
            counts[o["element_id"]]+=1
        total.append(counts)
    match(lambda o:o["element_id"] if o["element_id"] and all(c[o["element_id"]]==1 for c in total) else None,"stable-id")
    compatible=lambda x,y:not (x["element_id"] and y["element_id"] and x["element_id"]!=y["element_id"])
    def use(o):
        return (o["chapter"],o["asset_sha256"],tuple(sorted(o["text_sha256"].items())),
                o["kind"],o["decorative"],o["hidden"]) if o["asset_sha256"] else None
    match(use,"exact-occurrence",compatible)
    match(lambda o:o["asset_sha256"] or None,"unique-asset",compatible)
    # Keep unresolved related candidates as whole connected components. A bipartite
    # key index (not an all-pairs search) prevents quadratic behavior on repeated art.
    residual={**left,**right}
    parents={k:k for k in residual}
    def root(k):
        while parents[k]!=k:
            parents[k]=parents[parents[k]]
            k=parents[k]
        return k
    bins=defaultdict(lambda:[[],[]])
    for j,items in enumerate((left,right)):
        for rid,o in items.items():
            keys=[("id",o["element_id"]),("digest",o["asset_sha256"])]
            if o["asset"] and not o["asset"].startswith("["):
                keys.append(("asset",o["asset"]))
            for kind,key in keys:
                if key:
                    bins[kind,key][j].append(rid)
    for old,new in bins.values():
        if old and new:
            first=root(old[0])
            for item in old+new:
                parents[root(item)]=first
    components=defaultdict(lambda:[[],[]])
    for j,items in enumerate((left,right)):
        for k,v in items.items():
            components[root(k)][j].append(v)
    groups.extend(("none",x,y) for x,y in components.values())
    # Reviewer sees after-edition reading order. No matching rule uses it.
    return sorted(groups,key=lambda t:(0,t[2][0]["id"]) if t[2] else (1,t[1][0]["id"]))


def classify(old,new,basis):
    if basis=="none":
        state="ambiguous" if old and new else ("removed" if old else "added")
        return state,[state]
    a,b=old[0],new[0]
    flags=[]
    for field,name in (("asset_sha256","graphic"),("chapter","chapter"),("kind","kind"),
                       ("asset","resource"),("element_id","locator"),("relation_sha256","description-reference"),("decorative","decorative"),("hidden","visibility")):
        if a[field]!=b[field]:
            flags.append(name)
    for field,name in (("caption","caption"),("alt","alt"),("lang","language"),("caption_lang","language"),
                       ("context","context"),("longdesc","longdesc"),("role","role"),
                       ("accessible_label","accessible-label"),("title","title")):
        if a["text_sha256"][field]!=b["text_sha256"][field] and name not in flags:
            flags.append(name)
    # Track order as evidence only. Chapter moves carry their own explicit flag.
    if a["spine"]!=b["spine"] or a["ordinal"]!=b["ordinal"]:
        flags.append("position")
    if a["blockers"] or b["blockers"]:
        flags.append("evidence-gap")
    return ("changed" if flags else "unchanged"),flags


def review_rules(old,new,state,basis):
    eligible=state=="unchanged" and basis in {"stable-id","exact-occurrence"}
    why=("There is no one-to-one cross-edition match." if basis=="none" else
         "Resource equality alone does not establish unchanged editorial purpose." if basis=="unique-asset" else
         "An occurrence property changed or part of the evidence is unavailable.")
    rules={}
    for f in FIELDS:
        has=True
        if f=="alt":
            has=bool(new and (new[0]["alt"] is not None or new[0]["accessible_label"]))
        elif f=="longdesc":
            has=bool(new and new[0]["longdesc"])
        ok=bool(eligible and has)
        rules[f]=dict(eligible=ok,reason=(
            "Old and new evidence matches; carry a prior human review only if one exists." if ok else
            "No source text for this field is available to carry forward." if eligible and not has else why))
    return rules


def compare(before,after,*,decisions=None,prior=None):
    thumbs=Thumbnails()
    warnings=set()
    old_hash,a=read_edition(before,"B",thumbs,warnings)
    new_hash,b=read_edition(after,"A",thumbs,warnings)
    rows=[]
    for i,(basis,old,new) in enumerate(align(a,b),1):
        state,flags=classify(old,new,basis)
        reviews=review_rules(old,new,state,basis)
        rows.append(dict(id=f"F{i:03d}",basis=basis,state=state,flags=flags,before=old,after=new,
                         inherit=any(r["eligible"] for r in reviews.values()),reviews=reviews,decision=None,prior=[],carry={}))
    summary=dict(before_occurrences=len(a),after_occurrences=len(b),matched=sum(r["basis"]!="none" for r in rows),
                 review=sum(not r["inherit"] for r in rows),decided=0,prior_fields=0,carried_fields=0)
    for s in ("changed","unchanged","ambiguous","added","removed"):
        summary[s]=sum(r["state"]==s for r in rows)
    result=dict(schema=1,binding=dict(before_sha256=old_hash,after_sha256=new_hash),summary=summary,
                warnings=sorted(warnings),rows=rows,thumbnails=thumbs)
    if prior is not None:
        bind_prior(result,prior)
    if decisions is not None:
        apply_decisions(result,decisions)
    return result


def _unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:
            raise LedgerError("Duplicate JSON object key in decisions.")
        d[k]=v
    return d


def read_decisions(path):
    try:
        return json.loads(bounded(path,4*1024*1024).decode("utf-8-sig"),object_pairs_hook=_unique)
    except LedgerError:
        raise
    except (UnicodeError,ValueError,RecursionError):
        raise LedgerError("Invalid UTF-8 decisions JSON.") from None


def apply_decisions(model,package):
    """Validate the entire handoff before attaching any decision; edits no EPUB bytes."""
    if not isinstance(package,dict):
        raise LedgerError("Decisions must be a JSON object.")
    if (set(package)!={"schema","binding","decisions"} or type(package["schema"]) is not int or package["schema"]!=1
            or package["binding"]!=model["binding"]):
        raise LedgerError("Decision schema or edition binding mismatch: both original EPUB byte hashes are required.")
    rows={r["id"]:r for r in model["rows"]}
    values=package["decisions"]
    if not isinstance(values,list) or len(values)>len(rows):
        raise LedgerError("Expected one decision at most per comparison row.")
    validated={}
    for item in values:
        if (not isinstance(item,dict) or not {"row_id","action"}<=set(item)
                or not set(item)<={"row_id","action","note","fields"}):
            raise LedgerError("Invalid decision entry fields.")
        rid,action=item["row_id"],item["action"]
        if not isinstance(rid,str) or rid not in rows or rid in validated:
            raise LedgerError("Unknown or repeated row_id in decisions.")
        if not isinstance(action,str) or action not in ACTIONS:
            raise LedgerError("Unknown editorial action.")
        note=item.get("note","")
        if not valid_note(note):
            raise LedgerError("Decision note must be valid text of at most 1000 characters.")
        fields=item.get("fields",{})
        if not isinstance(fields,dict) or not set(fields)<=set(FIELDS):
            raise LedgerError("Invalid field-level review map.")
        value=dict(action=action,note=note)
        if "fields" in item:
            value["fields"]={}
        for field,decision in fields.items():
            if not isinstance(decision,str) or decision not in FIELD_ACTIONS:
                raise LedgerError("Invalid field-level review decision.")
            if decision=="inherit" and field not in rows[rid]["carry"]:
                raise LedgerError("Requested field inheritance is not supported by this occurrence's evidence.")
            value["fields"][field]=decision
        validated[rid]=value
    for r in rows.values():
        r["decision"]=validated.get(r["id"])
    model["summary"]["decided"]=len(validated)
    return model
