import argparse
import json
import sys
from pathlib import Path
from . import LedgerError, __version__, compare, read_decisions


def main(argv=None):
    parser=argparse.ArgumentParser(prog="figure-ledger",description="Compare static figure occurrences across two EPUB 3 editions.")
    parser.add_argument("--version",action="version",version="%(prog)s "+__version__)
    sub=parser.add_subparsers(dest="command",required=True)
    cp=sub.add_parser("compare",help="write a self-contained, private HTML and JSON ledger")
    cp.add_argument("before",type=Path)
    cp.add_argument("after",type=Path)
    cp.add_argument("--out",type=Path,required=True,help="new output directory (never overwritten)")
    cp.add_argument("--decisions",type=Path,help="replay a version-bound editorial handoff JSON")
    cp.add_argument("--prior",type=Path,help="read explicit field reviews bound to the before edition")
    cp.add_argument("--summary-json",action="store_true",
                    help="print summary JSON to stdout after writing the HTML and JSON reports")
    pt=sub.add_parser("prior-template",help="create an unreviewed single-edition template (never guesses approvals)")
    pt.add_argument("book",type=Path)
    pt.add_argument("--out",type=Path,required=True,help="new JSON file")
    args=parser.parse_args(argv)
    try:
        dest=args.out.resolve()
        if dest.exists() or args.out.is_symlink():
            raise LedgerError("Output exists; choose a new directory. No files overwritten.")
        if args.command=="prior-template":
            from .prior import template
            content=json.dumps(template(args.book),ensure_ascii=False,sort_keys=True,indent=2)+"\n"
            dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open("x",encoding="utf8",newline="\n") as f:
                f.write(content)
            print("Wrote an unreviewed baseline template. Edit only records actually reviewed.")
            return 0
        prior=read_decisions(args.prior) if args.prior else None
        if args.prior and prior is None:
            raise LedgerError("Prior reviews must be a JSON object.")
        pkg=read_decisions(args.decisions) if args.decisions else None
        if args.decisions and pkg is None:
            raise LedgerError("Decisions must be a JSON object.")
        result=compare(args.before,args.after,decisions=pkg,prior=prior)
        from .web import render_report
        files={"ledger.json":json.dumps(result,ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False)+"\n",
               "index.html":render_report(result)}
        dest.mkdir(parents=True,exist_ok=False)
        owned=[]
        try:
            for name,body in files.items():
                target=dest/name
                with target.open("x",encoding="utf8",newline="\n") as f:
                    owned.append(target)
                    f.write(body)
        except BaseException:
            for path in owned:
                path.unlink(missing_ok=True)
            if not any(dest.iterdir()):
                dest.rmdir()
            raise
    except (LedgerError,OSError) as exc:
        msg=str(exc) if isinstance(exc,LedgerError) else "Filesystem error: "+type(exc).__name__
        print("figure-ledger: "+msg,file=sys.stderr)
        return 2
    s=result["summary"]
    if args.summary_json:
        print(json.dumps(s,sort_keys=True,allow_nan=False))
    else:
        print(f"Figure Ledger: {s['before_occurrences']} before, {s['after_occurrences']} after, {s['decided']} editorial decisions. Private ledger.json and index.html written.")
    return 0


if __name__=="__main__":
    sys.exit(main())
