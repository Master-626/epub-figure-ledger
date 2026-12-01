"""Build two deterministic, fully offline EPUB3 books, using only the standard library.

Usage: python examples/build_books.py NEW_DIRECTORY
"""
from html import escape as esc
from pathlib import Path
import argparse
import zipfile

HERE = Path(__file__).resolve().parent
CSS = """html{background:#f9f3e3;color:#193b3b}body{font-family:Georgia,serif;max-width:37em;padding:1.6em 1.1em;margin:0 auto;line-height:1.53}
h1,h2,h3,p,figure{margin:.45em 0}h1{font-size:2.65em;line-height:1.03;letter-spacing:-.04em}h2{font-size:1.55em;line-height:1.14}
p{margin:.8em 0}a{color:#155c57}ol{padding-left:1.55em}li{margin:.65em 0}.kicker,.number,.folio{font: bold .73em/1.4 sans-serif;letter-spacing:.14em;text-transform:uppercase;color:#835737}
.number{margin-top:2em}.intro{font-size:1.15em;color:#3a5a54}.crest{font:normal 2.4em/1 Georgia,serif;color:#e4b46f}
.front{padding:2.5em 1.5em;background:#173b3c;color:#fcf2d9}.front .kicker{color:#e4b46f}.front h1{margin:.6em 0 .2em}.front p{max-width:24em}
figure{margin:1.2em 0 1.65em}figure img{width:100%;height:auto;display:block}figcaption{border-left:.28em solid #bd8d52;padding:.4em .8em;color:#344e47;font-size:.94em}
.rule{border-top:1px solid #aa956e;padding-top:.7em}.note{font-size:.88em}.smallplate{max-width:20em}.pair{max-width:14em}.foil{margin-top:2.5em}
"""

def page(title, body, front=False):
    link = "style.css" if front else "../style.css"
    return (f'<?xml version="1.0" encoding="utf-8"?>\n<html xmlns="http://www.w3.org/1999/xhtml" '
            f'xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en" lang="en">'
            f'<head><title>{esc(title)}</title><link rel="stylesheet" type="text/css" href="{link}"/></head>'
            f'<body>{body}</body></html>')

def figure(image, k, alt, cap="", lang=None, desc=None, decorative=False, cls=""):
    at = (f' id="{k}"' if k else "") + (f' class="{cls}"' if cls else "")
    if lang: at += f' lang="{lang}" xml:lang="{lang}"'
    reference = f' aria-describedby="{desc}"' if desc else ""
    role = ' role="presentation"' if decorative else ""
    return (f'<figure{at}><img src="../art/{image}.png" alt="{esc(alt,quote=True)}"{reference}{role}/>'
            + (f'<figcaption>{esc(cap)}</figcaption>' if cap else "") + '</figure>')

def bodyhead(n,title,lead):
    return (f'<p class="kicker">Lantern Inlet · Instrument notebook</p><p class="number">Leaf {n} / 03</p>'
            f'<h1>{esc(title)}</h1><p class="intro">{esc(lead)}</p>')

def build(rev):
    edition = "Revised" if rev else "First"
    chapters = [("quay","At the quay"),("channel","Across the channel"),("locker","Inside the locker")]
    contents = "".join(f'<li><a href="text/{n}.xhtml">{esc(t)}</a></li>' for n,t in chapters)
    nav = page("Tide Marks · Contents",
               f'<header class="front"><p class="kicker">Lantern Inlet / field series 01</p><p class="crest">≈</p>'
               f'<h1>Tide Marks</h1><p>An instrument notebook from Lantern Inlet.</p><p>{edition} edition</p></header>'
               f'<nav epub:type="toc" id="contents"><h2>Three leaves</h2><ol>{contents}</ol></nav>'
               '<p class="note rule">A short, original illustrated field guide to a fictional harbour. '
               'Drawings are teaching illustrations, not calibrated instruments or navigational charts.</p>'
               '<p class="folio">A Figure Ledger sample · MIT</p>',True)
    q = bodyhead("01","At the quay","Find the mark that stays still before you look at the water that moves.")
    q += '<h2>The fixed point</h2><p>The brass disc in the east landing is a bench mark. The mason’s joint can split; the punch mark in the centre is the point the keeper returns to.</p>'
    q += figure("datum","datum","A cross with a central punch mark on a round brass disc set into the quay.",
                "Plate 01. The punch mark, not the ring of bolts, defines the reference.")
    q += '<h2>The stilling tube</h2><p>A narrow opening admits water to the tube while screening out the small, quick chop. A painted float carries the level to the reading window.</p>'
    q += figure("float","float","Section of a stilling tube with a copper float, scale and leader line.",
                "Plate 02. Read the leader against the graduations inside the tube.")
    q += '<p class="note">In a drawing, check where the leader touches the scale. A tidy caption can survive a drawing revision even when the marked level does not.</p>'
    q += '<h2>The staff</h2><p>Four narrow teeth sit between the broad coloured teeth. Read from the straight reference edge, not the tip of a painted mark.</p>'
    q += (figure("scale","scale","Une mire oblique porte un trait large toutes les cinq divisions.",
                 "Planche 03. Comptez les petits traits à partir du bord droit de la mire.","fr",desc="scale-notes") if rev else
          figure("scale","scale","A diagonal staff with alternating long and short graduation marks.",
                 "Plate 03. Long red graduations separate groups of small dark ticks.",desc="scale-notes"))
    q += ('<p class="note" id="scale-notes" lang="fr" xml:lang="fr">Description détaillée : cinq divisions forment un groupe. La première marque est rouge ; les quatre suivantes sont sombres. Le trait de repère pointe vers le groupe central.</p>' if rev else
          '<p class="note" id="scale-notes">Detailed description: five divisions make a group. One wide red tooth and four dark teeth form its pattern. The leader points to the group near the centre.</p>')
    transect_fig = figure("transect","transect","Six station circles follow a diagonal line from land to water.",
                          "Plate 04. Six stations link a shore mark with a water-end mark.",desc="transect-notes")
    transect_fig += ('<p class="note" id="transect-notes">Detailed description: four interior stations sit between two end stations. '
                     'The survey line crosses the wavy shore boundary only once.</p>')
    c = bodyhead("02","Across the channel","A measurement needs both a position and a reason for keeping it.")
    if not rev:
        c += '<h2>Lay out the crossing</h2><p>Walk the line on the page from upper left to lower right. The sequence matters more here than the spacing.</p>' + transect_fig
    c += '<h2>The inlet seal</h2><p>Letters from this station carry the lighthouse seal. Here the drawing identifies a mark on the logbook cover rather than illustrating a working light.</p>'
    c += figure("badge","badge-guide","Round lighthouse seal with a rust-red band and three strokes of water.",
                "Plate 05. The banded seal identifies the keeper’s field book.",cls="smallplate")
    c += '<p>Look again at the seal below. It separates the observation from the reading exercise; nothing must be read from it a second time.</p>'
    c += figure("badge","badge-divider","",decorative=True,cls="smallplate")
    c += '<p class="folio">End of the channel leaf</p>'
    l = bodyhead("03","Inside the locker","What you record after a walk determines whether the next reader can retrace it.")
    if rev:
        l += '<h2>File the crossing</h2><p>Lay the transect beside the completed log. Check the end stations before filing it under the route name.</p>' + transect_fig
    if rev:
        l += '<h2>A vane at rest</h2><p>The tail has a larger surface than the point. A still vane cannot tell the keeper which way the air will move next.</p>'
        l += figure("vane","vane","A wind vane has a broad split tail on the right and a narrow red arrowhead on the left.",
                    "Plate 08. The shaded fin is the tail, not the pointer.")
    else:
        l += '<h2>A lead in hand</h2><p>The lead hangs by its eye. Its faceted body settles below the line; at rest the rope is the vertical reference.</p>'
        l += figure("leadline","leadline","A dark, faceted sounding weight hangs from a twisted line.",
                    "Plate 07. A brass face distinguishes the plumb from the rope.")
    l += '<h2>Two slips, twice</h2><p>Pairs of blank slips sit in two identical pockets. Neither drawing carries a pocket number. A later editor cannot tell which copy was lifted first.</p>'
    mark = figure("mark",None,"Two unnumbered slip tags tied together.","Plate 06. A pair of unnumbered slips.",cls="pair")
    l += mark+mark+'<p class="note rule">Drawings and text were composed for this exercise; the harbour and instruments are fictional. Keep a separate decision for each meaningful use of a figure.</p>'
    docs = {n:page(t,b) for (n,t),b in zip(chapters,(q,c,l))}
    imgs = ["datum","float","scale","transect","badge","mark","vane" if rev else "leadline"]
    manifest = '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/><item id="css" href="style.css" media-type="text/css"/>'
    manifest += ''.join(f'<item id="{n}" href="text/{n}.xhtml" media-type="application/xhtml+xml"/>' for n in docs)
    manifest += ''.join(f'<item id="im-{n}" href="art/{n}.png" media-type="image/png"/>' for n in imgs)
    opf=(f'<?xml version="1.0" encoding="utf-8"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="book">'
         f'<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="book">urn:lantern:tide-marks:{"revised" if rev else "first"}</dc:identifier>'
         f'<dc:title>Tide Marks · {edition} edition</dc:title><dc:language>en</dc:language><dc:creator>Figure Ledger project</dc:creator>'
         f'<meta property="dcterms:modified">2026-01-0{2 if rev else 1}T00:00:00Z</meta><dc:rights>MIT — original text and technical illustrations.</dc:rights>'
         f'</metadata><manifest>{manifest}</manifest><spine><itemref idref="nav"/>'
         +''.join(f'<itemref idref="{n}"/>' for n in docs)+'</spine></package>')
    container='<?xml version="1.0" encoding="utf-8"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="EPUB/book.opf" media-type="application/oebps-package+xml"/></rootfiles></container>'
    members = {"mimetype":b"application/epub+zip","META-INF/container.xml":container,"EPUB/book.opf":opf,
               "EPUB/nav.xhtml":nav,"EPUB/style.css":CSS}
    members.update({"EPUB/text/"+n+".xhtml":v for n,v in docs.items()})
    for n in imgs:
        fname="float-revised" if n=="float" and rev else n
        members[f"EPUB/art/{n}.png"]=(HERE/"art"/(fname+".png")).read_bytes()
    return members

def write(path,rev):
    with zipfile.ZipFile(path,"x",compression=zipfile.ZIP_STORED) as z:
        for k,v in build(rev).items():
            info=zipfile.ZipInfo(k,(2020,1,1,0,0,0))
            info.create_system=3
            info.external_attr=0o100644<<16
            z.writestr(info,v.encode("utf-8") if isinstance(v,str) else v)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path)
    d=parser.parse_args().directory
    if d.exists():parser.error("destination already exists; use a fresh directory")
    d.mkdir(parents=True)
    write(d/"before.epub",False)
    write(d/"after.epub",True)
    print("Wrote before.epub and after.epub")
