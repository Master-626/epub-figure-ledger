# Tide Marks: the fixture notebook

**Two editions of one short illustrated book.** Open [the first edition](../examples/before.epub) or [the revised edition](../examples/after.epub) in an EPUB reader. Follow a keeper from a brass bench mark at the quay, across a six-station shore transect, to a locker of instruments. Each book has three linked chapters and a contents/title spread. Its fictional site, prose and all nine original technical plates were made for this project under its MIT license. No third-party book or sample was used. These are not navigational or measurement instructions.

## Before opening the Ledger

There are **seven distinct image resources** per book but **nine uses**. One badge can explain a maker's mark in one place and divide two passages elsewhere. Treating a file digest as an editorial identity loses that distinction. This table is the authored experiment, not an inference from the Ledger.

| Occurrence | What was actually changed | What to check |
|---|---|---|
| `datum` · brass bench mark | No change | Stable use; whether a prior field review exists is a separate question |
| `float` · stilling tube | The waterline and float rise about two scale divisions. Resource path, alt and caption stay the same | Compare the two plate previews |
| `scale` · staff | Same graphic. The figure, caption, alt and extended note were revised into French. The `aria-describedby` ID stays the same | Inspect effective language, caption, nearby text and resolved long description |
| `transect` · crossing | Same art, caption, alt and extended note move from the channel chapter to the locker. Adjacent prose now asks readers to file the survey rather than walk it | Chapter, position and context change |
| `badge-guide` / `badge-divider` | Both use **one PNG**. One explains the logbook seal; the other has explicit empty alt and presentation role. Both shift position when the transect moves out of the chapter | Two separate uses, not one image approval |
| Two unanchored slip tags | The two same-looking, same-worded copies in each edition lack individual stable IDs | One **2 ↔ 2 candidate group**; do not pick partners by reading order |
| `leadline` / `vane` | A sounding lead leaves and a new vane enters | One removed and one added, not a guessed replacement pair |

The six stable-ID pairings include one unchanged and five changed. The other rows are the ambiguous set, an addition and a removal. A position change is an observation, not a judgment that the existing alt is bad.

## Rebuild and independently inspect — no package install

From the repository root, using a **new** directory on your OS:

```sh
python examples/build_books.py /tmp/tide-rebuild
python examples/verify_books.py /tmp/tide-rebuild
python -m unittest discover -s tests -p 'test_examples*.py' -v
```

`build_books.py` writes reproducible ZIP_STORED containers with fixed timestamps, Unix modes, manifest, spine and member order. The first member is the uncompressed EPUB mimetype. PNGs are committed in [examples/art](../examples/art); [draw_plates.py](../examples/draw_plates.py) is optional editable art source (Pillow 13.0). The diagrams use original geometry and stroke numerals. Rebuilding the EPUBs does not require Pillow, fonts, Java or network access.

`verify_books.py` uses Python's ZIP and XML readers **independently of both generator and Ledger**: it checks frozen hashes, spine and manifest, actual PNG geometry, raw alt/role distinction, resolved descriptions, chapter relocation and duplicate occurrences. The tests compare product observations to these facts.

| Edition | Bytes | SHA-256 |
|---|---:|---|
| First | 261601 | `5a9ea9668b5935ae8a9cbf37554a2b95605a6ba0391d487336a0c2a53fa1e72c` |
| Revised | 243708 | `815877c71074f3f9f3e43ad688d5bb21658f6c61caf28031f311ae6c3d914563` |

## Independent EPUBCheck and negative controls

Both distributed EPUBs were checked against EPUB 3.3 by [official W3C EPUBCheck 5.3.0](https://github.com/w3c/epubcheck/releases/tag/v5.3.0), with `--locale en --failonwarnings`. Each returned **0**, with zero fatal/error/warning/info messages. The [official distribution ZIP](https://github.com/w3c/epubcheck/releases/download/v5.3.0/epubcheck-5.3.0.zip) matched the release API's SHA-256 `6c07e68584b2e2ce2f89fe06e1246dfead3eb36b46b340e7d93524f29dcff6c5` (asset ID 288475982). Structural validation does not certify editorial quality or accessibility. A separate offline Chromium readback followed the contents link and rendered the three first-chapter plates and French description from the revised book's XHTML; this does not guarantee identical rendering in every reader.

```sh
# With the verified validator distribution unpacked locally:
java -jar /path/to/epubcheck.jar examples/before.epub --locale en --failonwarnings
java -jar /path/to/epubcheck.jar examples/after.epub --locale en --failonwarnings
python examples/make_controls.py /tmp/tide-negative
```

The generated controls **are not the two validated editions**:

- `unresolved-description.epub` leaves the staff's description reference intact but removes its target ID. The Ledger blocks inheritance for the unresolved description. EPUBCheck returned **1**, one `RSC-005` error.
- `missing-alt.epub` omits the divider's alt attribute and presentation role. The original empty string is not equivalent to a missing attribute; a reviewer must examine the purpose. EPUBCheck **returned 0 with no messages** on this file. That does not establish that the new use is decorative.

The generators run only when invoked separately. The Ledger treats submitted books as data; the independent fixture oracle never executes book content.
