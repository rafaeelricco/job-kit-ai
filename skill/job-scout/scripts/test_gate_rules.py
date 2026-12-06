import json
import os
import subprocess
import sys
import unittest

from gate_rules import run, window

HERE = os.path.dirname(os.path.abspath(__file__))
NOW = "2026-10-22T12:00:00Z"


def drops(rows, **kw):
    payload = {"rows": rows, "residence": "Brazil", "date_posted": "week", "seniority": [],
               "exclude_companies": [], "now": NOW}
    payload.update(kw)
    return [r["drop"] for r in run(payload)["rows"]]


def verdicts(rows, residence="Brazil"):
    out = run({"rows": rows, "residence": residence, "date_posted": "all_time", "now": NOW})["rows"]
    return [(r["eligibility"], r["drop"]) for r in out]


def remote(*printed, **kw):
    return dict({"work_model": "Remote", "places": [{"label": p} for p in printed]}, **kw)


def located(label, country, work_model="Remote"):
    return {"work_model": work_model, "places": [{"label": label, "country": country}]}


class Window(unittest.TestCase):
    def test_window_named_values(self):
        self.assertEqual([window(w) for w in ("24_hours", "week", "month")], [1, 7, 31])

    def test_window_no_bound(self):
        for value in ("all_time", "", None):
            self.assertIsNone(window(value), value)

    def test_window_unknown_value_is_an_error(self):
        for value in ("year", 7, ["week"], False, {}, {"month": True}):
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


class Eligibility(unittest.TestCase):
    def test_unknown_row_is_never_dropped(self):
        rows = [remote("Springfield"), remote("Remote"), remote(), remote("United States", "Springfield"),
                remote("United Kingdom", "Remote"), remote("London, UK / Remote"), remote("Remote (EST)"),
                remote("North America"), remote("EMEA"), remote("Worldwide (except Brazil)"), remote("Global, excluding LATAM"),
                remote("Springfield, Lisbon, Shelbyville, Portugal"), remote("Wilmington, DE"),
                remote("LATAM-friendly, US"), remote("Brazil", authorization="unknown"),
                remote("LATAM", exclude=["EMEA"]), {"jd_date": "2026-10-01"}]
        self.assertEqual(verdicts(rows), [("unknown", None)] * len(rows))

    def test_every_place_resolved_and_none_compatible_drops_with_a_reason(self):
        out = run({"rows": [dict(remote("United Kingdom", "The Netherlands"), url="u")], "residence": "Brazil",
                   "date_posted": "all_time", "now": NOW})["rows"]
        self.assertEqual(out, [{"url": "u", "eligibility": "incompatible", "drop": "location",
                                "reason": "hires in United Kingdom, The Netherlands"}])

    def test_any_compatible_place_confirms(self):
        rows = [remote("United States", "Remote - Brazil"), remote("LATAM"), remote("Worldwide"),
                remote("NAMER and LatAm"), remote("Brazil, U.S., Canada"), remote("Springfield", "Brazil")]
        self.assertEqual(verdicts(rows), [("confirmed", None)] * len(rows))

    def test_printed_forms_split_into_labels(self):
        rows = [remote("Anywhere in France, Belgium, Spain"), remote("Europe or US"), remote("Remote: Canada"),
                remote("Toronto, Canada"), remote("Texas, United States"), remote("Chile - Remote"),
                remote("Remote (US/Canada)"), remote("Remote — Portugal"), remote("Germany and Spain"), remote("Remote in Canada")]
        self.assertEqual(verdicts(rows), [("incompatible", "location")] * len(rows))

    def test_a_country_name_with_and_stays_whole(self):
        self.assertEqual(verdicts([remote("Trinidad and Tobago")], residence="Trinidad and Tobago"),
                         [("confirmed", None)])

    def test_lone_city_takes_its_ats_country(self):
        rows = [located("Springfield", "United States"), located("Springfield, IL", "United States"),
                located("Springfield", "Brazil")]
        self.assertEqual(verdicts(rows), [("incompatible", "location"), ("incompatible", "location"),
                                          ("confirmed", None)])
        out = run({"rows": rows[:1], "residence": "Brazil", "now": NOW})["rows"][0]
        self.assertEqual(out["reason"], "hires in Springfield (United States)")

    def test_ats_country_never_decides_a_remote_label_or_a_list(self):
        rows = [located("Remote", "United States"), located("Fully Remote", "United States"),
                located("Remote - North America", "United States"), located("Springfield or Remote", "United States"),
                located("Springfield or Shelbyville", "Portugal"), located("Springfield and Shelbyville", "Portugal")]
        self.assertEqual(verdicts(rows), [("unknown", None)] * len(rows))
        self.assertEqual(verdicts([located("Remote — Brazil", "United States")]), [("confirmed", None)])

    def test_office_address_is_not_residence_evidence(self):
        rows = [located("United States", "", work_model) for work_model in ("Onsite", "Hybrid")]
        self.assertEqual(verdicts(rows), [("unknown", None)] * 2)

    def test_exclusion_overrides_and_authorization(self):
        rows = [remote("LATAM", exclude=["Brazil"]), remote("Brazil", authorization="unmet"),
                remote("Brazil", authorization="met"), remote(include=["Remote, anywhere in South America"]),
                remote(include=["US, Canada"]), remote("United States", authorization="unknown")]
        self.assertEqual(verdicts(rows), [("incompatible", "location"), ("incompatible", "authorization"),
                                          ("confirmed", None), ("confirmed", None),
                                          ("incompatible", "location"), ("incompatible", "location")])

    def test_fixed_drop_wins_and_carries_its_own_reason(self):
        rows = [dict(remote("Springfield"), company="Acme"), dict(remote("Springfield"), jd_date="2020-01-01")]
        out = run({"rows": rows, "residence": "Brazil", "date_posted": "week",
                   "exclude_companies": ["acme"], "now": NOW})["rows"]
        self.assertEqual([(r["eligibility"], r["drop"], r["reason"]) for r in out],
                         [("unknown", "excluded", "company in exclude_companies"),
                          ("unknown", "date", "jd_date 2020-01-01 older than 7 days")])

    def test_one_verdict_per_input_row_in_order(self):
        rows = [dict(remote(label), url=label) for label in ("Brazil", "Springfield", "Canada")]
        out = run({"rows": rows, "residence": "Brazil", "now": NOW})["rows"]
        self.assertEqual([(r["url"], r["eligibility"]) for r in out],
                         [("Brazil", "confirmed"), ("Springfield", "unknown"), ("Canada", "incompatible")])

    def test_bad_input_is_a_gate_error(self):
        for bad in ({"residence": "Atlantis"}, {"residence": None}, {"rows": [{"places": ["Brazil"]}]},
                    {"rows": [{"places": [{"label": "Brazil", "country": 7}]}]},
                    {"rows": [{"work_model": "remote"}]}, {"rows": [{"include": "Brazil"}]},
                    {"rows": [{"authorization": "maybe"}]}, {"rows": [{"authorization": ""}]},
                    {"rows": [{"authorization": None}]}):
            with self.assertRaises(ValueError, msg=bad):
                run(dict({"rows": [], "residence": "Brazil", "now": NOW}, **bad))


class Cli(unittest.TestCase):
    def test_cli_error_shape(self):
        proc = subprocess.run([sys.executable, os.path.join(HERE, "gate_rules.py")],
                              input=json.dumps({"rows": [], "residence": "Brazil", "date_posted": "year", "now": NOW}),
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("gate_error", json.loads(proc.stdout))


if __name__ == "__main__":
    unittest.main()
