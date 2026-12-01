"""Create two authored accessibility/structure negative controls, not release editions."""
import argparse
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent

def controls(out,source=None):
    original=source if source is not None else HERE/"after.epub"
    replacements = {
        "unresolved-description": ("EPUB/text/quay.xhtml", 'id="scale-notes"', 'id="detached-notes"'),
        "missing-alt": ("EPUB/text/channel.xhtml", 'alt="" role="presentation"', '')
    }
    out.mkdir(parents=True, exist_ok=False)
    for name,(doc,old,new) in replacements.items():
        with ZipFile(original) as inp, ZipFile(out/(name+".epub"),"x") as z:
            for info in inp.infolist():
                data=inp.read(info.filename)
                if info.filename==doc:
                    if data.count(old.encode())!=1:raise ValueError("fixture source mismatch")
                    data=data.replace(old.encode(),new.encode())
                z.writestr(info,data)
    return out

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("new_directory",type=Path)
    controls(cli.parse_args().new_directory)
    print("Created two negative controls (not release editions); see docs/fixtures.md.")
