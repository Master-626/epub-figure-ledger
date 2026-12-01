# EPUB Figure Ledger

[中文](README.zh-CN.md) · [Interactive example](https://master-626.github.io/epub-figure-ledger/demo.html) · [Download](https://github.com/Master-626/epub-figure-ledger/releases/tag/v1.0.0) · [Watch a review](https://master-626.github.io/epub-figure-ledger/#watch)

![Figure Ledger, showing the actual editorial proof desk](docs/media/cover.png)

An illustration has not necessarily kept its meaning just because its pixels are unchanged. Figure Ledger gives a production editor a facing-page review of **each occurrence** of an image in two editions of the same EPUB. Carry a documented decision forward where the evidence supports it, request a correction where something changed, and keep uncertain matches open.

## Try the original field guide

Download and extract the offline ZIP. Open **docs/demo.html** directly in a modern browser to explore an actual comparison. Or, with Python 3.10+ installed, rebuild it from the two included books:

```sh
python epub-figure-ledger.pyz compare examples/before.epub examples/after.epub --out my-review
```

Open **my-review/index.html**. The offline program needs no account, Java, EPUB reader or package installation. From a Git checkout use `python -m figure_ledger` in place of `python epub-figure-ledger.pyz`.

1. Select a changed plate in the occurrence index. Compare its art, location, alternative text, effective language, caption and context on the two sides.
2. Check cases where the same art appears again. A decorative use is a separate occurrence from a substantive one. A plausible visual match is not an editorial approval.
3. Record an editorial mark and export the decision file **before closing the tab**. To replay it from the same source books, use a new destination:

```sh
python epub-figure-ledger.pyz compare examples/before.epub examples/after.epub --decisions decisions.json --out replay
```

Here `decisions.json` denotes the file you exported. If the original review included a prior review file, supply the same prior when replaying. Changing an edition invalidates the handoff. The program writes review artifacts, not a revised EPUB.

## Carry actual earlier review marks

To start a baseline, run `python epub-figure-ledger.pyz prior-template examples/before.epub --out baseline.json`. The template is **unreviewed**. Record only decisions a person actually made. The offline example already has a small, explicit baseline you can inspect:

```sh
python epub-figure-ledger.pyz compare examples/before.epub examples/after.epub --prior examples/prior-reviews.json --out with-prior
```

Compare the unchanged datum plate with the replaced float drawing. An earlier note is evidence of a review, not permission to reuse it automatically where the figure’s use changed.

## The editorial boundary

| Evidence | Useful conclusion | Not a conclusion |
|---|---|---|
| Different bytes behind an unchanged resource name | Revisit the picture and its description. | The new alt is wrong. |
| Same artwork, a different caption or language | This occurrence needs a fresh contextual decision. | Reuse alt because the filename matches. |
| Multiple plausible counterparts | Leave the candidates together for inspection. | Use spine order to manufacture a pair. |
| A missing description target | The reference cannot support inheritance. | Generate replacement prose automatically. |

[ABE Lab's remediation guidelines](https://www.abelab.eu/outcomes/guidelines_tools/) discuss image alternatives and the human role in fixing publications. [DAISY Ace/SMART](https://smart.daisy.org/user-guide/auto.html) already supports evaluation of a publication and manual image inspection. Figure Ledger addresses a different handoff: **what did a later edition change, and does a particular earlier review still apply?** This is an independent product hypothesis, not an endorsement by either project.

## What ships

- Two original, readable EPUB 3 editions of an illustrated tide-instrument notebook, their artwork, and a repeatable fixture builder. [Fixture notes](docs/fixtures.md)
- Read-only ingestion, conservative occurrence matching, review marks and an edition-bound handoff. [Architecture and boundaries](docs/architecture.md)
- A standalone inspector and command-line zipapp, source, tests, actual screenshots and a playable recording. [CI](https://github.com/Master-626/epub-figure-ledger/actions/workflows/release.yml)

Treat reports and exported notes like the original manuscript: they may contain excerpts, illustrations and editorial notes. They are not anonymized. Built-in examples are original, not customer or third-party books.

```sh
python -m unittest discover -s tests -v
python tools/replay_release.py
python tools/build_release.py new-edition
```

The release tests include independent EPUBCheck for the two books, real browser interaction and portable archive replay. The ordinary reader does not run EPUBCheck, follow links, execute book scripts, or load remote resources. Supported input is unencrypted reflowable EPUB 3; the product does **not** certify accessibility or author image descriptions.

![Running review interface](docs/media/workbench.png)

[MIT](LICENSE). AI-assisted development and original fixture design. No automated test or image comparison substitutes for an editor’s judgment.

