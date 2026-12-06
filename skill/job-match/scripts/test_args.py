import json
import subprocess
import sys
import unittest
from pathlib import Path

from args import ArgsError, parse

DOSSIERS = ["acme-senior-engineer.md", "globex-staff.md"]


def ok(tokens, has_posting=False):
    return parse(tokens, DOSSIERS, has_posting)


class SelectorRules(unittest.TestCase):
    def test_no_selector_with_posting_selects_posting(self):
        self.assertEqual(ok([], has_posting=True)["select"], "posting")

    def test_empty_selects_new(self):
        self.assertEqual(ok([]), {"select": "new", "exclude": [], "top": None, "typesafe": False})

    def test_all_selects_all(self):
        self.assertEqual(ok(["all"])["select"], "all")

    def test_dossier_filename_selects_that_file(self):
        self.assertEqual(ok(["globex-staff.md"])["select"], "globex-staff.md")

    def test_selector_wins_over_posting_in_message(self):
        self.assertEqual(ok(["all"], has_posting=True)["select"], "all")

    def test_exclude_without_selector_means_all(self):
        self.assertEqual(ok(["--exclude", "applied,rejected"]), {
            "select": "all", "exclude": ["applied", "rejected"], "top": None, "typesafe": False,
        })

    def test_exclude_with_all(self):
        self.assertEqual(ok(["all", "--exclude", "offer"])["exclude"], ["offer"])

    def test_exclude_with_posting_or_dossier_stops(self):
        with self.assertRaises(ArgsError):
            ok(["--exclude", "applied"], has_posting=True)
        with self.assertRaises(ArgsError):
            ok(["acme-senior-engineer.md", "--exclude", "applied"])

    def test_unknown_status_stops(self):
        with self.assertRaises(ArgsError):
            ok(["--exclude", "ghosted"])

    def test_exclude_without_value_stops(self):
        for tokens in (["--exclude"], ["--exclude", "--top", "3"]):
            with self.subTest(tokens=tokens), self.assertRaises(ArgsError):
                ok(tokens)


class ModifierRules(unittest.TestCase):
    def test_top_legal_with_every_selector(self):
        self.assertEqual(ok(["--top", "3"])["top"], 3)
        self.assertEqual(ok(["all", "--top", "3"])["top"], 3)
        self.assertEqual(ok(["globex-staff.md", "--top", "1"])["top"], 1)
        self.assertEqual(ok(["--top", "2"], has_posting=True)["top"], 2)

    def test_top_must_be_single_positive_integer(self):
        for tokens in (["--top"], ["--top", "0"], ["--top", "-1"], ["--top", "x"], ["--top", "2.5"], ["--top", "²"],
                       ["--top", "2", "--top", "3"]):
            with self.subTest(tokens=tokens), self.assertRaises(ArgsError):
                ok(tokens)

    @unittest.skipUnless(hasattr(sys, "set_int_max_str_digits"), "no integer-string digit limit")
    def test_top_past_digit_limit_stops(self):
        with self.assertRaises(ArgsError):
            ok(["--top", "9" * (sys.get_int_max_str_digits() + 1)])

    def test_typesafe_takes_no_value_and_is_legal_with_every_selector(self):
        self.assertTrue(ok(["--typesafe"])["typesafe"])
        self.assertTrue(ok(["all", "--typesafe"])["typesafe"])
        self.assertTrue(ok(["--typesafe"], has_posting=True)["typesafe"])
        with self.assertRaises(ArgsError):
            ok(["--typesafe", "yes"])

    def test_typesafe_repeated_stops(self):
        with self.assertRaises(ArgsError):
            ok(["--typesafe", "--typesafe"])


class StopRules(unittest.TestCase):
    def test_unmatched_md_filename_stops(self):
        with self.assertRaises(ArgsError):
            ok(["missing.md"])

    def test_two_selectors_stop(self):
        for tokens in (["all", "globex-staff.md"], ["acme-senior-engineer.md", "globex-staff.md"]):
            with self.subTest(tokens=tokens), self.assertRaises(ArgsError):
                ok(tokens)

    def test_unknown_flag_stops(self):
        with self.assertRaises(ArgsError):
            ok(["--fast"])

    def test_leftover_token_stops(self):
        with self.assertRaises(ArgsError):
            ok(["acme"])


class Cli(unittest.TestCase):
    def run_cli(self, payload):
        script = Path(__file__).with_name("args.py")
        done = subprocess.run([sys.executable, str(script)], input=json.dumps(payload).encode(),
                              capture_output=True, check=False)
        return done.returncode, json.loads(done.stdout)

    def test_valid_exits_zero(self):
        code, out = self.run_cli({"tokens": ["all", "--top", "5"], "dossiers": DOSSIERS, "has_posting": False})
        self.assertEqual((code, out["select"], out["top"]), (0, "all", 5))

    def test_error_exits_one(self):
        code, out = self.run_cli({"tokens": ["--top", "0"], "dossiers": DOSSIERS, "has_posting": False})
        self.assertEqual(code, 1)
        self.assertIn("--top", out["error"])

    def test_malformed_payload_reports_error_json(self):
        for payload in ({"tokens": ["--top", 3]}, {"tokens": "all"}, {"tokens": [], "dossiers": None},
                        {"tokens": [], "has_posting": "false"}, {"tokens": []}, {"dossiers": []}, []):
            with self.subTest(payload=payload):
                code, out = self.run_cli(payload)
                self.assertEqual(code, 1)
                self.assertIn("error", out)


if __name__ == "__main__":
    unittest.main()
