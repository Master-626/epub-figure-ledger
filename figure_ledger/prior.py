"""Explicit, single-edition prior review records. A book is not evidence of approval."""
import hashlib
import json
from .epub import LedgerError, read_edition

FIELDS=("alt","decorative","longdesc")


def valid_note(note):
    return isinstance(note,str) and len(note)<=1000 and not any(
        ord(c)<32 and c not in "\t\n" or ord(c)==127 or 0xd800<=ord(c)<=0xdfff for c in note)


def template(book):
    digest,items=read_edition(book,"B",None,set())
    return dict(schema=1,edition_sha256=digest,records=[
        dict(chapter=o["chapter"],ordinal=o["ordinal"],asset_sha256=o["asset_sha256"],
             fields={f:dict(status="unreviewed",note="") for f in FIELDS}) for o in items])


def bind_prior(model,prior):
    if (not isinstance(prior,dict) or set(prior)!={"schema","edition_sha256","records"}
            or type(prior["schema"]) is not int or prior["schema"]!=1
            or prior["edition_sha256"]!=model["binding"]["before_sha256"]):
        raise LedgerError("Prior reviews must be explicitly bound to the before EPUB SHA-256.")
    before={}
    for r in model["rows"]:
        for o in r["before"]:
            k=(o["chapter"],o["ordinal"])
            before.setdefault(k,[]).append((o,r))
    data=prior["records"]
    if not isinstance(data,list) or len(data)>sum(map(len,before.values())):
        raise LedgerError("Invalid prior record list.")
    seen=set()
    normalized=[]
    attached=[]
    for entry in data:
        if (not isinstance(entry,dict) or set(entry)!={"chapter","ordinal","asset_sha256","fields"}
                or not isinstance(entry["chapter"],str) or type(entry["ordinal"]) is not int):
            raise LedgerError("Invalid prior record; chapter, ordinal, digest and fields are required.")
        k=(entry["chapter"],entry["ordinal"])
        if k in seen or len(before.get(k,()))!=1:
            raise LedgerError("Prior occurrence locator is duplicate, missing or ambiguous.")
        seen.add(k)
        o,r=before[k][0]
        if entry["asset_sha256"]!=o["asset_sha256"]:
            raise LedgerError("Prior image digest does not match the bound occurrence.")
        fields=entry["fields"]
        if not isinstance(fields,dict) or not set(fields)<=set(FIELDS):
            raise LedgerError("Unexpected prior review field.")
        reviewed={}
        for f,v in fields.items():
            if (not isinstance(v,dict) or set(v)!={"status","note"} or not isinstance(v["status"],str)
                    or v["status"] not in {"unreviewed","approved","revise"} or not valid_note(v["note"])):
                raise LedgerError("Invalid prior field status or note.")
            if v["status"]!="unreviewed":
                reviewed[f]={"status":v["status"],"note":v["note"]}
        if reviewed:
            source=dict(edition_sha256=prior["edition_sha256"],chapter=k[0],ordinal=k[1],asset_sha256=o["asset_sha256"])
            attached.append((r,dict(source=source,fields=reviewed)))
        normalized.append(dict(chapter=k[0],ordinal=k[1],asset_sha256=o["asset_sha256"],fields=fields))
    normalized.sort(key=lambda v:(v["chapter"],v["ordinal"]))
    canonical=dict(schema=1,edition_sha256=prior["edition_sha256"],records=normalized)
    model["binding"]["prior_sha256"]=hashlib.sha256(json.dumps(canonical,ensure_ascii=True,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    for row,rec in attached:
        row["prior"].append(rec)
        for f,v in rec["fields"].items():
            model["summary"]["prior_fields"]+=1
            if row["reviews"][f]["eligible"] and v["status"]=="approved":
                row["carry"][f]={**v,"source":rec["source"]}
                model["summary"]["carried_fields"]+=1
    return model
