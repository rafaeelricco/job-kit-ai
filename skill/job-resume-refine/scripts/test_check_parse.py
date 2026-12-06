import subprocess
import unittest
from unittest import mock
from types import SimpleNamespace

from check_parse import extract, normalize


class ExtractTests(unittest.TestCase):
    def test_normalize_folds_dashes_quotes_and_whitespace(self):
        self.assertEqual(normalize("Sep. 2025 --\n  Present “Acme’s”"), 'Sep. 2025 - Present "Acme\'s"')

    def test_extract_reports_missing_pdftotext(self):
        with mock.patch("check_parse.subprocess.run", side_effect=FileNotFoundError):
            with self.assertRaises(FileNotFoundError):
                extract("/nonexistent.pdf")

    def test_extract_modes_explicit_encoding_and_timeout(self):
        for layout in (False, True):
            with mock.patch("check_parse.subprocess.run", return_value=SimpleNamespace(
                    returncode=0, stdout="Resume", stderr="")) as run:
                self.assertEqual(extract("/resume.pdf", layout=layout), "Resume")
            args, kwargs = run.call_args
            self.assertEqual("-layout" in args[0], layout)
            self.assertIn("UTF-8", args[0])
            self.assertIn("unix", args[0])
            self.assertEqual(args[0][-2:], ["/resume.pdf", "-"])
            self.assertEqual(kwargs["encoding"].lower(), "utf-8")
            self.assertGreater(kwargs["timeout"], 0)
            self.assertLessEqual(kwargs["timeout"], 60)
            self.assertFalse(kwargs.get("shell", False))

    def test_extract_wraps_timeout_and_decode_errors(self):
        for error in (subprocess.TimeoutExpired("pdftotext", 30),
                      UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid")):
            with mock.patch("check_parse.subprocess.run", side_effect=error):
                with self.assertRaises(RuntimeError):
                    extract("/resume.pdf")


if __name__ == "__main__":
    unittest.main()
