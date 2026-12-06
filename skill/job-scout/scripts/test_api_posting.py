import json
import os
import subprocess
import sys
import unittest

from api_posting import jd_date, places, posting, to_text, work_model

HERE = os.path.dirname(os.path.abspath(__file__))


class Body(unittest.TestCase):
    def test_body_keeps_headings_lists_links_and_order(self):
        text = to_text('<h2>About</h2><p>We build.</p><ul><li>Go</li><li>SQL</li></ul>'
                       '<p>See <a href="https://x.test/faq">FAQ</a></p>')
        self.assertEqual(text, "### About\n\nWe build.\n\n- Go\n- SQL\n\nSee FAQ (https://x.test/faq)")

    def test_body_ashby_plain_else_html(self):
        self.assertEqual(posting("ashby", {"descriptionPlain": "Plain", "descriptionHtml": "<p>Html</p>"}), "Plain")
        self.assertEqual(posting("ashby", {"descriptionPlain": " ", "descriptionHtml": "<p>Html</p>"}), "Html")

    def test_body_greenhouse_decodes_entities(self):
        job = {"content": "&lt;p&gt;Rust &amp;amp; Go&lt;/p&gt;"}
        self.assertEqual(posting("greenhouse", job), "Rust & Go")

    def test_body_lever_prefers_html_description_over_short_plain(self):
        job = {"description": "<p>Opening.</p><p>Full body.</p>", "descriptionPlain": "Opening."}
        self.assertEqual(posting("lever", job), "Opening.\n\nFull body.")

    def test_body_lever_appends_lists_then_additional(self):
        job = {"description": "", "descriptionPlain": "Intro",
               "lists": [{"text": "Requirements", "content": "<li>Python</li>"}],
               "additional": "", "additionalPlain": "Benefits"}
        self.assertEqual(posting("lever", job), "Intro\n\n### Requirements\n- Python\n\nBenefits")

    def test_body_absent_is_null(self):
        self.assertIsNone(posting("greenhouse", {}))
        self.assertIsNone(posting("lever", {"lists": []}))


class Dates(unittest.TestCase):
    def test_date_field_per_ats(self):
        self.assertEqual(jd_date("ashby", {"publishedAt": "2026-10-20T08:00:00Z"}), "2026-10-20")
        self.assertEqual(jd_date("greenhouse", {"first_published": "2026-10-19T08:00:00-04:00",
                                                "updated_at": "2026-11-01T00:00:00Z"}), "2026-10-19")
        self.assertEqual(jd_date("lever", {"createdAt": 1792454400000}), "2026-10-20")

    def test_missing_date_is_unknown(self):
        self.assertEqual(jd_date("greenhouse", {"updated_at": "2026-11-01T00:00:00Z"}), "—")


class Workplace(unittest.TestCase):
    def test_workplace_type_wins(self):
        self.assertEqual(work_model("ashby", {"workplaceType": "Hybrid", "isRemote": True}), "Hybrid")
        self.assertEqual(work_model("ashby", {"workplaceType": "OnSite"}), "Onsite")
        self.assertEqual(work_model("lever", {"workplaceType": "remote"}), "Remote")

    def test_workplace_lever_unspecified_is_unknown(self):
        self.assertEqual(work_model("lever", {"workplaceType": "unspecified"}), "—")

    def test_workplace_ashby_isremote_only_when_type_absent(self):
        self.assertEqual(work_model("ashby", {"isRemote": True}), "Remote")

    def test_workplace_ashby_isremote_false_is_not_onsite(self):
        self.assertEqual(work_model("ashby", {"isRemote": False}), "—")

    def test_workplace_greenhouse_metadata_labels(self):
        def gh(name, value):
            return work_model("greenhouse", {"metadata": [{"name": name, "value": value}]})
        self.assertEqual(gh("Workplace Type", "Remote"), "Remote")
        self.assertEqual(gh("position open to remote", True), "Remote")
        self.assertEqual(gh("Work Model", "hybrid"), "Hybrid")
        self.assertEqual(gh("WORK MODEL", "Office"), "Onsite")
        self.assertEqual(gh("Work Model", "Flexible"), "—")
        self.assertEqual(gh("Team", "Remote"), "—")
        self.assertEqual(work_model("greenhouse", {}), "—")


class Cli(unittest.TestCase):
    def call(self, payload):
        proc = subprocess.run([sys.executable, os.path.join(HERE, "api_posting.py")],
                              input=json.dumps(payload), capture_output=True, text=True)
        return proc.returncode, json.loads(proc.stdout)

    def test_cli_round_trip(self):
        code, out = self.call({"ats": "lever", "job": {"descriptionPlain": "Body", "createdAt": 1792454400000}})
        self.assertEqual((code, out), (0, {"posting": "Body", "jd_date": "2026-10-20", "work_model": "—", "places": []}))

    def test_cli_rejects_unknown_ats(self):
        code, out = self.call({"ats": "workday", "job": {}})
        self.assertEqual(code, 1)
        self.assertIn("api_posting_error", out)



class Places(unittest.TestCase):
    def test_ashby_primary_and_secondary_in_api_order(self):
        job = {"location": "Lisbon",
               "address": {"postalAddress": {"addressCountry": "Portugal", "addressLocality": "Lisbon"}},
               "secondaryLocations": [{"location": "Remote - Spain", "address": {"postalAddress": {}}},
                                      {"location": "Austin", "address": {"postalAddress": {
                                          "addressCountry": "United States", "addressRegion": "Texas"}}},
                                      {"location": "", "address": None}, "junk"]}
        self.assertEqual(places("ashby", job), [{"label": "Lisbon", "country": "Portugal"},
                                                {"label": "Remote - Spain", "country": ""},
                                                {"label": "Austin", "country": "United States"}])

    def test_ashby_country_without_a_locality_or_region_is_not_the_places(self):
        job = {"location": "EMEA", "address": {"postalAddress": {"addressCountry": "United Kingdom"}}}
        self.assertEqual(places("ashby", job), [{"label": "EMEA", "country": ""}])

    def test_greenhouse_prints_one_label(self):
        self.assertEqual(places("greenhouse", {"location": {"name": "Remote, Canada"}}),
                         [{"label": "Remote, Canada", "country": ""}])
        self.assertEqual(places("greenhouse", {}), [])

    def test_lever_prints_every_location(self):
        job = {"categories": {"location": "United States", "allLocations": ["United States", "Brazil"]}}
        self.assertEqual(places("lever", job), [{"label": "United States", "country": ""},
                                                {"label": "Brazil", "country": ""}])
        self.assertEqual(places("lever", {"categories": {"location": "Berlin"}}), [{"label": "Berlin", "country": ""}])
        self.assertEqual(places("lever", {}), [])


if __name__ == "__main__":
    unittest.main()
