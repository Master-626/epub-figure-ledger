# Focused maintenance change set

## Scope and compatibility

This change set corrects text-evidence extraction and malformed-JSON error handling,
adds one optional CLI feature, and supplies portable regression coverage and a
separate lightweight CI workflow. Runtime dependencies remain empty and Python
3.10+ remains supported.

- The existing `compare` and `prior-template` commands, default completion text,
  exit codes, decision/prior JSON schemas and review artifact schemas are retained.
- `.github/workflows/release.yml` is byte-for-byte unchanged, including triggers,
  matrix, strict browser gates, EPUBCheck job and pinned action SHAs.
- `RELEASE-FILES.txt` retains every original entry, in the same sorted allowlist
  format, and adds only the six new text files listed below. The release kit
  includes the new tests and CI configuration; no original asset is dropped.
- `tools/build_release.py`, release filenames, version and zipapp entry point are
  unchanged. `tools/replay_release.py` has an import-only lint cleanup.
- No EPUB, image, video or other tracked binary is changed or included in this
  changes-only ZIP. `docs/demo.html` also remains byte-for-byte unchanged.
- Corrected line/block text evidence can appropriately change classification or
  reject previously permitted inheritance for affected books. This corrects the
  evidence; it does not change any JSON format or invent an editorial approval.

## Demonstrable bugs fixed

### 1. XHTML boundaries disappeared from comparison evidence

**Failing case:** compare otherwise identical figures whose captions are
`north<br/>east` and `northeast`, supplying a bound, approved prior alt review.
The original extractor returned `northeast` for both, classified the occurrence
as unchanged and allowed that prior review to carry. Adjacent description list
items, paragraphs and table cells had the same problem.

**Fix:** retain whitespace at explicit XHTML line/block/list/table boundaries.
Inline fragments such as `north<span>east</span>` still form `northeast`.
Script/style bodies remain excluded; this is source-text extraction, not CSS
layout computation. Changed caption/description evidence now blocks inheritance.

**Regression command:**

```sh
python -m unittest discover -s tests -p test_epub_text.py -v
```

### 2. Oversized JSON integers escaped the CLI error path

**Failing case:** on a runtime with an integer-string digit limit, read a handoff
containing an integer longer than that limit. For a deterministic reproduction,
temporarily set the limit to 640 and use a 641-digit integer as `schema`.
`json.loads` raises a plain `ValueError`; the original parser did not catch it,
so both `--prior` and `--decisions` could terminate with a traceback.

**Fix:** translate the parsing `ValueError` into the existing `LedgerError`
diagnostic and CLI exit status 2. Preserve existing `LedgerError` exceptions
first, so duplicate-key, missing-file and size-limit messages remain specific.
Failures leave stdout empty and create no review directory.

**Regression command:**

```sh
python -m unittest discover -s tests -p test_decisions_io.py -v
```

### 3. Optional browser tests failed with the SDK but no Chromium

**Failing case:** install the Playwright Python SDK without its browser binary,
leave both required-browser flags unset, and run unittest discovery. The original
test setup attempted to launch the missing executable and failed the offline run.

**Fix:** skip only Playwright's missing-default-executable error when neither
required flag is set and no explicit executable was requested. Missing SDKs
continue to skip. Required-browser flags, an explicit `ATLAS_BROWSER_EXE`, other
Playwright failures and non-Playwright failures continue to fail. The existing
release browser job therefore retains its strict behavior.

**Regression command:**

```sh
python -m unittest discover -s tests -p test_browser_gate.py -v
```

## One small feature: summary JSON on stdout

```sh
python -m figure_ledger compare examples/before.epub examples/after.epub --out counted-review --summary-json > summary.json
```

`--summary-json` emits exactly the existing `ledger.json` summary object with
sorted keys and one trailing newline, after both normal reports are written.
It works with prior and decision replay. It changes only stdout; the report
filenames, contents and schemas are unchanged by this option. Without it, the
original human-readable completion message remains. Errors retain stderr/status 2
and do not emit success JSON. The same option works through the release `.pyz`.

## Tests and CI

Four new stdlib `unittest.TestCase` suites add **29 tests**:

- 7 text-boundary tests: captions, descriptions, list/table/block separation,
  inline-word preservation, inert content and prior-carry consequences.
- 7 CLI tests: summary fidelity, byte-identical report output, actual module
  entry-point replay, no-clobber, invalid books, null handoffs and write cleanup.
- 7 JSON I/O tests: BOM/non-ASCII input, malformed encoding/syntax, deep nesting,
  duplicate keys, the inclusive 4 MiB limit, missing files and excessive integers.
- 8 browser-gate tests: optional skipping, successful launch and all strict
  failure paths, using mocks without requiring a browser or Playwright.

The new workflow runs on push and pull request with Ubuntu/Python 3.11 and 3.13.
It installs `ruff==0.14.7` and `pytest==8.4.2` only as development checks; no
runtime dependencies or package extras are added. It uses the same pinned
checkout/setup-python action SHAs as the original workflow, read-only permissions,
and no `continue-on-error`. The browser SDK is not installed in this workflow.

Ruff selects E4, E9 and F for import/syntax/correctness checks while retaining the
repository's existing compact statement style. Two line-specific E402 annotations
document the necessary local-source import bootstrap in `tools/build_demo.py`.
No files are exempted from lint and no tests are disabled in pytest configuration.

### Validation

The requested checks were run on a complete verification copy, using the edited
text files and authentic, unchanged original assets:

| Check | Result |
|---|---|
| `python -m ruff check .` on Python 3.11 and 3.13 | All checks passed. |
| `python -m pytest -q` on Python 3.11.18 | 60 passed, 4 optional UI tests skipped. |
| `python -m pytest -q` on Python 3.13.5 | 60 passed, 4 optional UI tests skipped. |
| `python -m unittest discover -s tests -q` on Python 3.10.22 | 60 tests passed; optional UI class skipped. |
| `python -m unittest discover -s tests -v` on Python 3.12.16 with Playwright installed but no Chromium | 60 tests passed; optional UI class skipped. |
| `python tools/build_demo.py --check` | Passed; original 2,792,070-byte demo reproduced. |
| `python tools/replay_release.py` | Passed; clean archive unpack/rebuild and two isolated offline zipapp replays. |

The supplied attachment strips nine `examples/art/*.png` files and three
`docs/media/` files. For verification only, artwork was recovered byte-for-byte
from the supplied EPUB members (including the revised float mapping); media was
read from the public repository. All twelve files were checked against the public
repository's Git blob hashes. They were placed only in a separate verification
copy, not modified or included in the patch. No placeholder assets or weakened
release checks were used. Apply this ZIP to the complete repository for the same
fixture/release checks.

Local execution was on Linux. Windows was not executed locally; tests use stdlib
temporary paths and portable subprocess calls, and the original Windows/Python
3.13 release job remains intact. Real browser interaction and EPUBCheck were not
rerun locally; their existing required CI gates remain intact.

## Every changed or new file

| File | Status | Why |
|---|---|---|
| `.github/workflows/ci.yml` | New | Add independent push/PR Ruff + pytest gates on Ubuntu/Python 3.11 and 3.13 with pinned action SHAs. |
| `CHANGES.md` | New | Document reproductions, the feature, tests, compatibility, every file and deletion list. |
| `README.md` | Changed | Clarify source/release quick starts, artifacts, replay, summary output, limits and verification; add a short Chinese summary and preserve existing images/links. |
| `README.zh-CN.md` | Changed | Keep the Chinese instructions consistent with source execution, summary output and verification. |
| `RELEASE-FILES.txt` | Changed | Add the six new text files to the sorted release allowlist; preserve every original entry. |
| `figure_ledger/__main__.py` | Changed | Add the optional `compare --summary-json` stdout feature. |
| `figure_ledger/engine.py` | Changed | Handle oversized JSON integers as clean data errors without masking specific existing diagnostics. |
| `figure_ledger/epub.py` | Changed | Preserve XHTML text boundaries in evidence and remove an unused exception binding for Ruff. |
| `pyproject.toml` | Changed | Configure Ruff and pytest while retaining all packaging metadata and empty runtime dependencies. |
| `tests/test_browser_gate.py` | New | Test optional skipping and strict browser-failure behavior without a real browser or SDK. |
| `tests/test_cli.py` | New | Test the summary feature, default/report compatibility, replay and failure cleanup. |
| `tests/test_decisions_io.py` | New | Test bounded JSON input and clean parser/CLI failures. |
| `tests/test_engine.py` | Changed | Remove an unused `struct` import; existing tests are unchanged. |
| `tests/test_epub_text.py` | New | Test source text boundaries and their effects on comparison and prior carry. |
| `tests/test_ui_browser.py` | Changed | Skip a missing optional default Chromium while preserving required/explicit/error failures. |
| `tools/build_demo.py` | Changed | Annotate the two intentional post-bootstrap imports for Ruff; behavior is unchanged. |
| `tools/replay_release.py` | Changed | Split a multiple import into separate statements for Ruff; behavior is unchanged. |

## Files to delete

None.

## Suggested PR title

Fix EPUB text evidence and JSON errors; add summary output and offline CI

## Suggested one-line repository description

Offline EPUB edition comparison for figure context, alt text, and version-bound editorial reviews.
