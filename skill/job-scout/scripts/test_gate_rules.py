import json
import os
import subprocess
import sys
import unittest

from gate_rules import run, window

HERE = os.path.dirname(os.path.abspath(__file__))
NOW = "2026-10-22T12:00:00Z"


def drops(rows, **kw):
    payload = {"rows": rows, "date_posted": "week", "seniority": [], "exclude_companies": [], "now": NOW}
    payload.update(kw)
    return [r["drop"] for r in run(payload)["rows"]]


class Window(unittest.TestCase):
    def test_window_named_values(self):
        self.assertEqual([window(w) for w in ("24_hours", "week", "month")], [1, 7, 31])

    def test_window_no_bound(self):
        for value in ("all_time", "", False, None, {}, {"week": False}):
            self.assertIsNone(window(value), value)

    def test_window_legacy_bool_map_reads_its_true_key(self):
        self.assertEqual(window({"24_hours": False, "month": True}), 31)

    def test_window_unknown_value_is_an_error(self):
        for value in ("year", 7, ["week"]):
            with self.assertRaises(ValueError):
                window(value)


class Drops(unittest.TestCase):
    def test_jd_date_older_than_window_drops(self):
        self.assertEqual(drops([{"jd_date": "2026-10-14"}, {"jd_date": "2026-10-15"}]), ["date", None])

    def test_blank_date_is_not_a_drop(self):
        self.assertEqual(drops([{"jd_date": "—"}, {"jd_date": ""}, {}]), [None, None, None])

    def test_no_bound_window_never_drops_by_date(self):
        self.assertEqual(drops([{"jd_date": "2020-01-01"}], date_posted="all_time"), [None])

    def test_seniority_outside_ladder_choice_drops(self):
        rows = [{"seniority": "Senior"}, {"seniority": "Junior"}, {"seniority": "—"}, {"seniority": "Lead"}]
        self.assertEqual(drops(rows, seniority=["senior"]), [None, "seniority", None, None])

    def test_empty_seniority_keeps_every_level(self):
        self.assertEqual(drops([{"seniority": "Junior"}]), [None])

    def test_excluded_company_matches_by_filename_slug(self):
        rows = [{"company": "Acme, Inc."}, {"company": "Acme Labs"}]
        self.assertEqual(drops(rows, exclude_companies=["acme-inc"]), ["excluded", None])

    def test_now_takes_any_iso_8601_form(self):
        # 2026-10-22 in UTC either way; the window bound is 2026-10-15.
        for now in ("2026-10-22T12:00:00+00:00", "2026-10-22T12:00:00.123Z", "2026-10-23T01:00:00+09:00"):
            self.assertEqual(drops([{"jd_date": "2026-10-14"}, {"jd_date": "2026-10-15"}], now=now),
                             ["date", None], now)

    def test_now_that_is_not_a_timestamp_is_an_error(self):
        with self.assertRaises(ValueError):
            drops([], now="yesterday")

    def test_first_match_order(self):
        row = {"company": "Acme", "seniority": "Junior", "jd_date": "2020-01-01"}
        self.assertEqual(drops([row], seniority=["senior"], exclude_companies=["acme"]), ["excluded"])
        self.assertEqual(drops([row], seniority=["senior"]), ["seniority"])


class Cli(unittest.TestCase):
    def test_cli_error_shape(self):
        proc = subprocess.run([sys.executable, os.path.join(HERE, "gate_rules.py")],
                              input=json.dumps({"rows": [], "date_posted": "year", "now": NOW}),
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("gate_error", json.loads(proc.stdout))


if __name__ == "__main__":
    unittest.main()
