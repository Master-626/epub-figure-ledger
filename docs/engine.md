# Edition comparison and decision contract

**What this can establish:** where a static image occurs in the reading order, what the two EPUB files actually say around it, whether particular bytes or words changed, and which *explicit prior human records* are candidates for reuse. It does not tell you whether an alt is good, generate new alt text, certify EPUB accessibility, or modify a publication. The editor asserts that the files are editions of the same work.

## A first review

Run from the source directory (or substitute **python epub-figure-ledger.pyz** for **python -m figure_ledger** if using the packaged executable):

```console
python -m figure_ledger compare examples/before.epub examples/after.epub --out first-look
python -m figure_ledger compare examples/before.epub examples/after.epub --prior examples/prior-reviews.json --out with-prior
python -m figure_ledger compare examples/before.epub examples/after.epub --prior examples/prior-reviews.json --decisions examples/decisions.json --out replayed
```

Open the generated **index.html** directly. **ledger.json** is the machine-readable equivalent, including text evidence and safe raster previews. Both outputs are **private editorial artifacts**, not redacted dashboards. Book excerpts, chapter paths, edition fingerprints and previously written notes may be sensitive. A new destination is required: no overwrite, upload or modification of either book.

## Old approvals vs new decisions

1. **Start with a single edition, not a guessed approval.** Run `python -m figure_ledger prior-template BEFORE.epub --out prior.json`. It emits the before EPUB SHA-256 and one source locator (chapter member, one-based image ordinal within the chapter, asset digest) for each occurrence. All three fields initially say **unreviewed**. If you already have human review records, enter their actual **approved** or **revise** status and their original notes for alt, decorative status or long description. Delete entries you do not wish to supply. Do not mark a field approved just because the EPUB contains text.
2. **Compare with the prior.** Pass `--prior prior.json`. Source edition, source occurrence and digest must agree; missing/duplicate locators fail the operation rather than rebinding by ordinal. The ledger keeps the original, unmodified record beside its source even when it cannot travel. An unchanged, unambiguous identity **and** a real, approved old record for that field are needed for a carry candidate. Explicit “revise” records are not approvals. A field marked *eligible* is not evidence that anyone previously reviewed it; **carry** is the actual, sourced candidate, not automatic acceptance.
3. **Record this edition pair's decisions.** Whole-row actions are **accept**, **revise**, **defer**. An optional field disposition is **inherit** (only when a supplied prior approval can travel), **reviewed** (the editor checked the new edition), or **defer**. Notes are plain text, at most 1,000 Unicode code points. “Accept” is an editorial disposition, never a conformance statement. An ambiguous group retains its individual old/new chapter and ordinal locators. The editor may document a manual investigation in its note; the program does **not** turn that note into a machine pairing or permit inheritance for the group.
4. **Replay, don't patch.** Export the decision JSON and pass `--decisions` on a new comparison. Replay requires the exact SHA-256 of both EPUB files and, if present, the same normalized prior record set. The before and after hashes are directional. Repacking a ZIP with unchanged book text still yields a different edition fingerprint. Unknown row IDs, duplicate decisions/object keys, invalid notes or unsupported inheritance reject the entire handoff. With new editions, create a new comparison, not a forced replay.

The included demonstration prior contains **seven explicitly recorded field assessments**, not judgments extracted from the book. Only the unchanged datum's alt and decorative assessments can travel. The records for a changed graphic, changed description, moved occurrence, shifted decorative mark and ambiguous tags remain held. The included **decisions.json** demonstrates two current row dispositions. Both decision formats are data, not credentials or signed attestations; their provenance is the editor's responsibility.

## Inventory, alignment and change signals

- Walk the OPF spine in reading order and count each occurrence of a supported XHTML image, image-typed object or outer SVG separately. Inline SVG is one occurrence, not one per path/image child. Reused resource bytes do not collapse uses. Decorative and informative uses of one image remain distinct; the inspector can show within-edition reuse counts and mixed roles.
- Prefer a unique same-chapter element ID (the image ID, otherwise its containing figure ID). A cross-chapter ID can match a moved use only if unique throughout **both** editions. Next try a unique exact use signature (chapter, resource digest, semantic/text evidence) and finally a unique resource digest among the remaining candidates. Conflicting explicit anchors cannot be paired by bytes. **A digest-only match is weak and cannot carry prior reviews.**
- Never align on list index, sibling proximity, filename alone or a fuzzy score. Residual shared IDs/resources connect unresolved candidates into groups. A 2→2 ambiguous group is **one case, four source occurrences**. A one-sided case means there is no supported counterpart in the other inventory, not proof of editorial intent.
- Show differences in resource/graphic digest, caption, language, alt, context, chapter, position, title/name, resolved description, reference/role/visibility and decorative cues. Surrounding context is the nearest same-section heading and nearby paragraph evidence, not a claim to model every sentence's meaning. Reference text uses same-document ARIA IDs, local XHTML long-description targets, or SVG title/desc when supported. Missing and explicitly empty alt remain distinct. Decorative indicators are source markup evidence, not a judgment that the graphic *ought* to be decorative.
- Compare full text digests before creating display excerpts. An equal excerpt does not conceal a difference later in the text. Moved/changed positions are deliberately conservative even if other fields match. Missing resources, unknown language/context or unresolved description targets block carry. Case IDs reflect reading order for navigation, never evidence for pairing.

## Automation

```python
from figure_ledger import compare, read_decisions
model = compare("before.epub", "after.epub",
                prior=read_decisions("prior.json"),
                decisions=read_decisions("edits.json"))
for row in model["rows"]:
    print(row["id"], row["state"], row["basis"], row["flags"], row["carry"].keys())
```

Version 1 ledger: **schema**, **binding**, **summary**, **rows**, **warnings**, **thumbnails**. Each row contains arrays of before/after occurrences, flags, matching basis, per-field eligibility, sourced prior records, carry candidates and an optional current decision. `before_occurrences` and `after_occurrences` count individual uses; `review` counts rows with no structurally reusable field, not tasks completed by a person. `decided` counts rows with explicit decisions (including defer). `carried_fields` counts available sourced carry candidates, not how many were accepted. Versioned digest binding is for integrity and accidental mismatch prevention, not authentication. The same input bytes, prior/decisions and program version yield deterministic exports.

## Read boundary

Standard-library ZIP/XML reading in memory; no extraction, scripts, document rendering or network lookups. EPUB 3 single-rendition UTF-8 XML; local XHTML/SVG spine documents only. Archives with encryption/obfuscation, duplicate/unsafe member names, split or ZIP64 records, DTD/entity declarations (apart from the bare HTML5 doctype), custom base URLs or repeated spine entries are rejected. Ordinary compressed archives are supported within limits: 96 MiB archive / 192 MiB declared expansion, 4,096 members, 24 MiB per member, 4 MiB per XML document / 24 MiB total XML, 512 spine items and 6,000 occurrences per edition. ZIP is never expanded to the filesystem. Output is written only after both books and decisions validate. Correct a failed import in a separate copy; rerun in a new output directory.

A private report can show bounded, validated/re-encoded PNG thumbnails. Other image formats, vectors, unavailable/remote resources and alternate source sets may still yield evidence; original SVG/HTML is **never embedded or executed**. The tool does not simulate CSS layout, computed accessibility trees, scripts, iframe content, screen readers, font rendering, dynamically selected images or CSS backgrounds. A report describes supported *static* occurrences, not every possible visual result of running a book. For broader format and accessibility evaluation see [EPUB 3](https://www.w3.org/TR/epub-33/) and [EPUB Accessibility](https://www.w3.org/TR/epub-a11y-11/).
