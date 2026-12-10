"""Source text boundaries must survive evidence extraction and prior replay."""

from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET
import zipfile

from figure_ledger import compare
from figure_ledger.epub import display_text
from figure_ledger.prior import template


XHTML = "http://www.w3.org/1999/xhtml"


def text_of(markup):
    return display_text(ET.fromstring(f'<div xmlns="{XHTML}">{markup}</div>'))


def write_book(path, caption, description=None):
    describedby = ' aria-describedby="details"' if description is not None else ""
    body = (
        f'<html xmlns="{XHTML}" xml:lang="en"><head><title>Atlas</title></head>'
        '<body><section><h1>Direction signs</h1><figure id="sign">'
        f'<img src="art.png" alt="Direction sign"{describedby}/>'
        f'<figcaption>{caption}</figcaption></figure>'
        + (f'<div id="details">{description}</div>' if description is not None else "")
        + "</section></body></html>"
    )
    container = (
        '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
        '<rootfiles><rootfile full-path="book.opf"/></rootfiles></container>'
    )
    package = (
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0"><manifest>'
        '<item id="chapter" href="one.xhtml" media-type="application/xhtml+xml"/>'
        '<item id="art" href="art.png" media-type="image/png"/>'
        '</manifest><spine><itemref idref="chapter"/></spine></package>'
    )
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as book:
        for name, content in (
            ("mimetype", b"application/epub+zip"),
            ("META-INF/container.xml", container),
            ("book.opf", package),
            ("one.xhtml", body),
            ("art.png", b"static fixture bytes; no thumbnail"),
        ):
            book.writestr(zipfile.ZipInfo(name, (2020, 1, 1, 0, 0, 0)), content)


class DisplayTextTests(unittest.TestCase):
    def test_explicit_line_breaks_separate_words(self):
        self.assertEqual(text_of("north<br/>east<br/><br/>south"), "north east south")

    def test_block_list_and_table_boundaries_separate_words(self):
        for markup in (
            "<p>north</p><p>east</p>",
            "<div>north</div><div>east</div>",
            "<ul><li>north</li><li>east</li></ul>",
            "<dl><dt>north</dt><dd>east</dd></dl>",
            "<table><tr><td>north</td><td>east</td></tr></table>",
            "<h2>north</h2><p>east</p>",
        ):
            with self.subTest(markup=markup):
                self.assertEqual(text_of(markup), "north east")

    def test_inline_markup_preserves_split_words_and_existing_spaces(self):
        self.assertEqual(text_of("north<em>east</em>"), "northeast")
        self.assertEqual(text_of("north<span><b>ea</b>st</span>"), "northeast")
        self.assertEqual(text_of("  north <span> east </span>\n"), "north east")

    def test_inert_content_stays_excluded_and_tails_are_retained(self):
        self.assertEqual(
            text_of("north<script>private script</script><br/>east<style>private CSS</style> end"),
            "north east end",
        )


class TextEvidenceTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.before = Path(directory.name) / "before edition.epub"
        self.after = Path(directory.name) / "after edition.epub"

    def approved_prior(self):
        prior = template(self.before)
        prior["records"][0]["fields"]["alt"] = {
            "status": "approved",
            "note": "Reviewed against the original caption and description.",
        }
        return prior

    def test_caption_line_break_change_blocks_prior_carry(self):
        write_book(self.before, "north<br/>east")
        write_book(self.after, "northeast")
        result = compare(self.before, self.after, prior=self.approved_prior())
        row = result["rows"][0]
        self.assertEqual(row["state"], "changed")
        self.assertIn("caption", row["flags"])
        self.assertEqual(row["before"][0]["caption"], "north east")
        self.assertEqual(row["after"][0]["caption"], "northeast")
        self.assertEqual(row["carry"], {})
        self.assertEqual(result["summary"]["carried_fields"], 0)

    def test_description_list_boundaries_change_evidence(self):
        write_book(self.before, "Direction", "<ul><li>north</li><li>east</li></ul>")
        write_book(self.after, "Direction", "<ul><li>northeast</li></ul>")
        row = compare(self.before, self.after, prior=self.approved_prior())["rows"][0]
        self.assertEqual(row["state"], "changed")
        self.assertIn("longdesc", row["flags"])
        self.assertEqual(row["before"][0]["longdesc"], "north east")
        self.assertEqual(row["after"][0]["longdesc"], "northeast")
        self.assertFalse(row["reviews"]["alt"]["eligible"])
        self.assertEqual(row["carry"], {})

    def test_inline_word_markup_does_not_invalidate_unchanged_evidence(self):
        write_book(self.before, "north<span>east</span>")
        write_book(self.after, "northeast")
        row = compare(self.before, self.after, prior=self.approved_prior())["rows"][0]
        self.assertEqual(row["state"], "unchanged")
        self.assertEqual(row["flags"], [])
        self.assertEqual(row["carry"]["alt"]["status"], "approved")


if __name__ == "__main__":
    unittest.main()
