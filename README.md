# EPUB Figure Ledger

[中文](README.zh-CN.md) · [Interactive example](https://master-626.github.io/epub-figure-ledger/demo.html) · [Download](https://github.com/Master-626/epub-figure-ledger/releases/tag/v1.0.0) · [Watch a review](https://master-626.github.io/epub-figure-ledger/#watch)

![Figure Ledger, showing the actual editorial proof desk](docs/media/cover.png)

Compare **each occurrence** of an illustration across two EPUB editions, review changes to its artwork and surrounding text, and replay an editor's decisions offline. Figure Ledger gives production editors a facing-page proof desk for deciding whether an earlier review still applies. Identical pixels alone do not establish identical meaning.

**Python 3.10+ · standard library only · no server or account · inputs remain unchanged**

## Quick start

From the repository root, compare the two included editions of the original *Tide Marks* field guide:

```sh
python -m figure_ledger compare examples/before.epub examples/after.epub --out my-review
```

Open **my-review/index.html** in a modern browser. Its artwork previews, review data and interface are self-contained; no local web server or package installation is needed. Every run requires a **new output directory**. Existing output is never overwritten.

Prefer a ready-made example? Open **docs/demo.html** directly, or use the [hosted interactive example](https://master-626.github.io/epub-figure-ledger/demo.html).

### Using the downloadable release

Download and extract the offline release ZIP. It includes the same sources and examples plus a portable zipapp:

```sh
python epub-figure-ledger.pyz compare examples/before.epub examples/after.epub --out my-review
```

The `.pyz` requires Python 3.10+; it does not require Java or an EPUB reader. It is built for the release kit and is not needed when running from source. All commands below also work with `python epub-figure-ledger.pyz` in place of `python -m figure_ledger`.

## Review and replay

1. Select a changed plate in the occurrence index. Compare its art, location, alternative text, effective language, caption and context on the two sides.
2. Check cases where the same art appears again. A decorative use is a separate occurrence from a substantive one. A plausible visual match is not an editorial approval.
3. Record an editorial mark and export the decision file **before closing the tab**. To replay it from the same source books, use a new destination:

```sh
python -m figure_ledger compare examples/before.epub examples/after.epub --decisions decisions.json --out replay
```

Here `decisions.json` denotes the file you exported. If the original review included a prior review file, supply the same prior with `--prior` when replaying. Handoffs are bound to the exact EPUB bytes and, when present, the normalized prior records. Changing an edition invalidates the handoff, even if it was only repackaged. The program writes review artifacts, not a revised EPUB.

| Artifact | Purpose |
|---|---|
| `index.html` | Self-contained, offline proof desk; export marks before closing it. |
| `ledger.json` | Full comparison evidence, summary counters and replayed decisions. |
| Exported decisions JSON | Current editorial marks, bound to the compared editions and supplied prior. |
| Prior reviews JSON | Explicit earlier field reviews, bound to the before edition. |

## Carry actual earlier review marks

To start a baseline, run:

```sh
python -m figure_ledger prior-template examples/before.epub --out baseline.json
```

The template is **unreviewed**. Record only decisions a person actually made. The offline example already has a small, explicit baseline you can inspect:

```sh
python -m figure_ledger compare examples/before.epub examples/after.epub --prior examples/prior-reviews.json --out with-prior
```

Compare the unchanged datum plate with the replaced float drawing. An earlier note is evidence of a review, not permission to reuse it automatically where the figure’s use changed.

## Summary JSON for scripts

Add `--summary-json` to print just the existing summary counters to standard output after the report is successfully written:

```sh
python -m figure_ledger compare examples/before.epub examples/after.epub --out counted-review --summary-json > summary.json
```

This emits one JSON object with sorted keys, exactly matching `ledger.json`'s `summary`. It includes occurrence counts, changed/unchanged/ambiguous/added/removed rows, and review counters. It also works with `--prior` and `--decisions`, so `decided` reflects replayed marks. The usual `index.html` and `ledger.json` are still written unchanged by the option. Without the flag, the existing human-readable completion message remains. Input or filesystem errors return status `2`, write a diagnostic to stderr, and emit no success summary.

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

Supported input is unencrypted reflowable EPUB 3 with UTF-8 XML. The static reader does not follow remote resources or execute book scripts. Thumbnail previews support a bounded subset of PNG; other image formats can still contribute identity evidence without a preview. See the [engine contract](docs/engine.md) for matching rules, supported evidence and limits. The product does **not** certify accessibility or author image descriptions.

## Development and verification

The offline test suite uses `unittest` and also runs under pytest. From a complete checkout:

```sh
python -m unittest discover -s tests -v
python tools/build_demo.py --check
python tools/replay_release.py
```

The [Python checks workflow](https://github.com/Master-626/epub-figure-ledger/actions/workflows/ci.yml) runs Ruff and pytest on every push and pull request, using Ubuntu with Python 3.11 and 3.13. It installs the development tools in CI; they are not application dependencies. To reproduce those checks in a separate development environment:

```sh
python -m pip install ruff==0.14.7 pytest==8.4.2
python -m ruff check .
python -m pytest
```

Optional UI tests skip when Playwright is absent or its default Chromium executable is missing. Setting `ATLAS_REQUIRE_BROWSER=1` or `LANE_REQUIRE_BROWSER=1` makes missing browser support a failure. An explicit `ATLAS_BROWSER_EXE` failure and other browser launch errors also remain failures. The existing release workflow retains its Linux/Windows offline checks, required browser acceptance and independent EPUBCheck jobs.

Fixture reproduction and release replay require the tracked artwork in `examples/art/` and media in `docs/media/`. A source export with images removed is insufficient for those checks. `RELEASE-FILES.txt` remains the explicit release allowlist; retain all its assets when building the portable kit:

```sh
python tools/build_release.py new-edition
```

## 中文简介

这是一个完全离线的 EPUB 再版插图审阅工具：逐处比较图片、替代文本、图注、语言、上下文和描述引用，保留不确定配对，并重放与版本绑定的人工决策。需要 Python 3.10+，运行时仅使用标准库，不修改原书。新增 `compare --summary-json` 可在生成正常报告后输出 JSON 汇总，方便脚本读取。详见[中文说明](README.zh-CN.md)。

![Running review interface](docs/media/workbench.png)

[MIT](LICENSE). AI-assisted development and original fixture design. No automated test or image comparison substitutes for an editor’s judgment.

