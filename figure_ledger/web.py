"""Standalone proof desk. Source book strings are data, never template markup."""
import base64
import hashlib
import json
from importlib.resources import files


def _hash(s):
    return base64.b64encode(hashlib.sha256(s.encode("utf-8")).digest()).decode("ascii")


def render_report(model):
    root=files("figure_ledger").joinpath("assets")
    read=lambda name:root.joinpath(name).read_text(encoding="utf-8")
    css,js=read("desk.css"),read("desk.js")
    data=json.dumps(model,ensure_ascii=True,allow_nan=False,separators=(",",":"))
    data=data.replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    return (read("desk.html").replace("{{CSS_HASH}}",_hash(css)).replace("{{JS_HASH}}",_hash(js))
            .replace("{{CSS}}",css).replace("{{JS}}",js).replace("{{DATA}}",data))
