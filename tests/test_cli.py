"""Offline CLI output, replay and failure cleanup contracts."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from figure_ledger.__main__ import main
from test_engine import BASE, f, writebook


class CliTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.before = self.directory / "before.epub"
        self.after = self.directory / "after.epub"
        writebook(self.before, f())
        writebook(self.after, f(cap="Updated caption"))

    def arguments(self, name="review", *options):
        return [
            "compare", str(self.before), str(self.after),
            "--out", str(self.directory / name), *options,
        ]

    def invoke(self, arguments):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            status = main(arguments)
        return status, stdout.getvalue(), stderr.getvalue()

    def test_summary_json_matches_successfully_written_report(self):
        status, stdout, stderr = self.invoke(self.arguments("review", "--summary-json"))
        output = self.directory / "review"
        report = json.loads((output / "ledger.json").read_text(encoding="utf-8"))
        self.assertEqual(status, 0)
        self.assertEqual(stderr, "")
        self.assertEqual(stdout, json.dumps(report["summary"], sort_keys=True) + "\n")
        self.assertEqual(json.loads(stdout)["changed"], 1)
        self.assertEqual({path.name for path in output.iterdir()}, {"index.html", "ledger.json"})

    def test_flag_preserves_default_message_and_report_bytes(self):
        status, stdout, stderr = self.invoke(self.arguments("default"))
        self.assertEqual(status, 0)
        self.assertEqual(stderr, "")
        self.assertEqual(
            stdout,
            "Figure Ledger: 1 before, 1 after, 0 editorial decisions. "
            "Private ledger.json and index.html written.\n",
        )
        self.assertEqual(self.invoke(self.arguments("summary", "--summary-json"))[0], 0)
        for name in ("ledger.json", "index.html"):
            with self.subTest(name=name):
                self.assertEqual(
                    (self.directory / "default" / name).read_bytes(),
                    (self.directory / "summary" / name).read_bytes(),
                )

    def test_module_entry_point_replays_decisions_before_printing_counts(self):
        self.assertEqual(self.invoke(self.arguments())[0], 0)
        report = json.loads((self.directory / "review" / "ledger.json").read_bytes())
        decisions = self.directory / "decisions.json"
        decisions.write_text(json.dumps({
            "schema": 1,
            "binding": report["binding"],
            "decisions": [{
                "row_id": report["rows"][0]["id"],
                "action": "accept",
                "fields": {"alt": "reviewed"},
                "note": "Checked the updated caption.",
            }],
        }), encoding="utf-8")
        process = subprocess.run(
            [sys.executable, "-m", "figure_ledger", *self.arguments(
                "replayed", "--summary-json", "--decisions", str(decisions),
            )],
            cwd=BASE, capture_output=True, text=True, encoding="utf-8", check=False,
        )
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertEqual(process.stderr, "")
        summary = json.loads(process.stdout)
        replayed = json.loads((self.directory / "replayed" / "ledger.json").read_bytes())
        self.assertEqual(summary, replayed["summary"])
        self.assertEqual(summary["decided"], 1)
        self.assertEqual(replayed["rows"][0]["decision"]["fields"], {"alt": "reviewed"})

    def test_existing_output_fails_without_success_json_or_clobber(self):
        output = self.directory / "review"
        output.mkdir()
        marker = output / "keep.txt"
        marker.write_text("Keep this review.", encoding="utf-8")
        status, stdout, stderr = self.invoke(self.arguments("review", "--summary-json"))
        self.assertEqual(status, 2)
        self.assertEqual(stdout, "")
        self.assertIn("Output exists", stderr)
        self.assertEqual(marker.read_text(encoding="utf-8"), "Keep this review.")
        self.assertEqual(list(output.iterdir()), [marker])

    def test_invalid_book_fails_without_output_or_success_json(self):
        self.after.write_bytes(b"not an EPUB")
        status, stdout, stderr = self.invoke(self.arguments("review", "--summary-json"))
        self.assertEqual(status, 2)
        self.assertEqual(stdout, "")
        self.assertTrue(stderr.startswith("figure-ledger: "))
        self.assertFalse((self.directory / "review").exists())

    def test_second_report_write_failure_cleans_owned_output(self):
        original_open = Path.open

        def failing_open(path, mode="r", *args, **kwargs):
            if path.name == "index.html" and mode == "x":
                raise PermissionError("simulated output failure")
            return original_open(path, mode, *args, **kwargs)

        with mock.patch.object(Path, "open", failing_open):
            status, stdout, stderr = self.invoke(self.arguments("review", "--summary-json"))
        self.assertEqual(status, 2)
        self.assertEqual(stdout, "")
        self.assertIn("Filesystem error: PermissionError", stderr)
        self.assertFalse((self.directory / "review").exists())

    def test_null_prior_and_decisions_fail_without_success_json(self):
        handoff = self.directory / "null.json"
        handoff.write_text("null", encoding="utf-8")
        for option in ("--prior", "--decisions"):
            with self.subTest(option=option):
                status, stdout, stderr = self.invoke(self.arguments(
                    "review", "--summary-json", option, str(handoff),
                ))
                self.assertEqual(status, 2)
                self.assertEqual(stdout, "")
                self.assertIn("must be a JSON object", stderr)
                self.assertFalse((self.directory / "review").exists())


if __name__ == "__main__":
    unittest.main()
