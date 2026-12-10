"""Build the hosted proof from the two owned EPUBs and their explicit baseline reviews."""
import argparse
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from figure_ledger import compare,read_decisions  # noqa: E402 - load the local checkout after the path bootstrap
from figure_ledger.web import render_report  # noqa: E402 - same local-checkout bootstrap

def payload():
    ex=ROOT/"examples"
    ledger=compare(ex/"before.epub",ex/"after.epub",prior=read_decisions(ex/"prior-reviews.json"))
    return render_report(ledger).encode("utf8")

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--check",action="store_true");a=ap.parse_args()
    p=ROOT/"docs/demo.html";b=payload()
    if a.check:
        if p.read_bytes()!=b:raise SystemExit("Stale demo; rebuild with tools/build_demo.py")
    else:p.write_bytes(b)
    print("Owned fixture demo:",len(b),"bytes")

