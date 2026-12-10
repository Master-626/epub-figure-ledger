"""Bounded handoff JSON parsing and clean CLI diagnostics without a browser."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

from figure_ledger import LedgerError, read_decisions
from figure_ledger.__main__ import main


class DecisionJsonTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.path = self.directory / "handoff.json"

    def test_utf8_bom_and_non_ascii_notes_round_trip(self):
        package = {"schema": 1, "note": "图例 — café"}
        self.path.write_bytes(b"\xef\xbb\xbf" + json.dumps(package, ensure_ascii=False).encode("utf-8"))
        self.assertEqual(read_decisions(self.path), package)

    def test_invalid_encoding_and_syntax_are_data_errors(self):
        cases = [b"\xff", b'{"schema":', b"{} extra"]
        for data in cases:
            with self.subTest(size=len(data), prefix=data[:20]):
                self.path.write_bytes(data)
                with self.assertRaisesRegex(LedgerError, "Invalid UTF-8 decisions JSON"):
                    read_decisions(self.path)

    def test_excessive_nesting_is_a_data_error(self):
        self.path.write_bytes(b"[" * 20000 + b"]" * 20000)
        with self.assertRaisesRegex(LedgerError, "Invalid UTF-8 decisions JSON"):
            read_decisions(self.path)

    def test_duplicate_key_diagnostics_survive_value_error_translation(self):
        for data in ('{"schema":1,"schema":1}', '{"fields":{"alt":1,"alt":2}}'):
            with self.subTest(data=data):
                self.path.write_text(data, encoding="utf-8")
                with self.assertRaisesRegex(LedgerError, "Duplicate JSON object key"):
                    read_decisions(self.path)

    def test_file_size_limit_is_inclusive(self):
        limit = 4 * 1024 * 1024
        self.path.write_bytes(b"{}" + b" " * (limit - 2))
        self.assertEqual(read_decisions(self.path), {})
        with self.path.open("ab") as stream:
            stream.write(b" ")
        with self.assertRaisesRegex(LedgerError, "Input exceeds its size limit"):
            read_decisions(self.path)

    def test_missing_file_diagnostic_is_preserved(self):
        with self.assertRaisesRegex(LedgerError, "Input file not found"):
            read_decisions(self.path)

    @unittest.skipUnless(hasattr(sys, "set_int_max_str_digits"), "Runtime has no integer digit limit")
    def test_oversized_integer_is_a_data_error_and_clean_cli_failure(self):
        original_limit = sys.get_int_max_str_digits()
        self.addCleanup(sys.set_int_max_str_digits, original_limit)
        limit = sys.int_info.str_digits_check_threshold
        sys.set_int_max_str_digits(limit)
        self.path.write_text('{"schema":' + "9" * (limit + 1) + "}", encoding="utf-8")
        with self.assertRaisesRegex(LedgerError, "Invalid UTF-8 decisions JSON"):
            read_decisions(self.path)
        for option in ("--decisions", "--prior"):
            with self.subTest(option=option):
                stdout, stderr = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                    status = main([
                        "compare", "unused-before.epub", "unused-after.epub",
                        option, str(self.path), "--out", str(self.directory / "review"),
                        "--summary-json",
                    ])
                self.assertEqual(status, 2)
                self.assertEqual(stdout.getvalue(), "")
                self.assertIn("Invalid UTF-8 decisions JSON", stderr.getvalue())
                self.assertNotIn("Traceback", stderr.getvalue())
                self.assertFalse((self.directory / "review").exists())


if __name__ == "__main__":
    unittest.main()
