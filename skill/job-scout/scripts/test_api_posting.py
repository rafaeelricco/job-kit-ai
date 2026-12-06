import unittest

from api_posting import ATS, facts, jd_date, places, posting, to_text, work_model

# Synthetic jobs in each API's own field names.
ASHBY_JOB = {
    "title": "Senior Backend Engineer", "employmentType": "FullTime", "location": "Berlin",
    "secondaryLocations": [
        {"location": "Lisbon", "address": {"postalAddress": {"addressCountry": "Portugal"}}},
        {"location": "Berlin", "address": {"postalAddress": {"addressCountry": "Germany"}}},
        {"location": "Remote  -\n EMEA", "address": None},
    ],
    "publishedAt": "2026-10-20T08:00:00.000+00:00", "isListed": True, "isRemote": True, "workplaceType": "Hybrid",
    "address": {"postalAddress": {"addressCountry": "Germany", "addressLocality": "Berlin"}},
    "jobUrl": "https://jobs.ashbyhq.com/acme/1", "applyUrl": "https://jobs.ashbyhq.com/acme/1/application",
    "descriptionHtml": "<h2>About</h2><p>We build.</p>", "descriptionPlain": "ABOUT\n\nWe build.",
    "compensation": {"compensationTierSummary": "€90K – €120K • Offers Equity",
                     "scrapeableCompensationSalarySummary": "€90K - €120K"},
}
GREENHOUSE_JOB = {
    "title": "Senior Backend Engineer", "absolute_url": "https://job-boards.greenhouse.io/acme/jobs/1",
    "location": {"name": "Toronto, Canada"}, "first_published": "2026-10-19T08:00:00-04:00",
    "updated_at": "2026-11-01T00:00:00Z", "content": "&lt;p&gt;Rust &amp;amp; Go&lt;/p&gt;",
    "metadata": [{"name": "Workplace Type", "value": "Remote"}, {"name": "Employment Type", "value": "Full-time"}],
}
LEVER_JOB = {
    "text": "Senior Backend Engineer", "hostedUrl": "https://jobs.lever.co/acme/1",
    "applyUrl": "https://jobs.lever.co/acme/1/apply", "createdAt": 1792454400000, "country": "BR",
    "workplaceType": "remote",
    "categories": {"location": "São Paulo", "allLocations": ["São Paulo", "Remote - Brazil"],
                   "commitment": "Full-time"},
    "description": "<p>Opening.</p>", "descriptionPlain": "Opening.",
    "lists": [{"text": "Requirements", "content": "<li>Python</li>"}],
    "salaryRange": {"min": 100000, "max": 150000, "currency": "USD", "interval": "per-year-salary"},
}
EMPTY_FACTS = {
    "posting": None, "jd_date": "—", "work_model": "—", "workplace_type": "—", "is_remote": None,
    "places": [], "employment_type": "—", "compensation": "—", "apply_url": "—",
}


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


class Facts(unittest.TestCase):
    def test_ashby_facts(self):
        self.assertEqual(facts("ashby", ASHBY_JOB), {
            "posting": "ABOUT\n\nWe build.", "jd_date": "2026-10-20", "work_model": "Hybrid",
            "workplace_type": "Hybrid", "is_remote": True,
            "places": [{"label": "Berlin", "country": "Germany"}, {"label": "Lisbon", "country": ""},
                       {"label": "Berlin", "country": ""}, {"label": "Remote - EMEA", "country": ""}],
            "employment_type": "FullTime", "compensation": "€90K – €120K • Offers Equity",
            "apply_url": "https://jobs.ashbyhq.com/acme/1",
        })

    def test_greenhouse_facts(self):
        self.assertEqual(facts("greenhouse", GREENHOUSE_JOB), {
            "posting": "Rust & Go", "jd_date": "2026-10-19", "work_model": "Remote", "workplace_type": "Remote",
            "is_remote": None, "places": [{"label": "Toronto, Canada", "country": ""}],
            "employment_type": "Full-time",
            "compensation": "—", "apply_url": "—",
        })

    def test_lever_facts(self):
        self.assertEqual(facts("lever", LEVER_JOB), {
            "posting": "Opening.\n\n### Requirements\n- Python", "jd_date": "2026-10-20", "work_model": "Remote",
            "workplace_type": "remote", "is_remote": None,
            "places": [{"label": "São Paulo", "country": ""}, {"label": "Remote - Brazil", "country": ""}],
            "employment_type": "Full-time",
            "compensation": "100000–150000 USD per-year-salary", "apply_url": "https://jobs.lever.co/acme/1",
        })

    def test_empty_description_is_a_null_posting_beside_the_other_facts(self):
        cases = (
            ("ashby", dict(ASHBY_JOB, descriptionPlain="  ", descriptionHtml=""), facts("ashby", ASHBY_JOB)),
            ("greenhouse", dict(GREENHOUSE_JOB, content=""), facts("greenhouse", GREENHOUSE_JOB)),
            ("lever", dict(LEVER_JOB, description="", descriptionPlain="", lists=[]), facts("lever", LEVER_JOB)),
        )
        for ats, job, full in cases:
            with self.subTest(ats=ats):
                self.assertEqual(facts(ats, job), dict(full, posting=None))

    def test_fallbacks(self):
        ashby = dict(ASHBY_JOB, compensation={"compensationTierSummary": None,
                                              "scrapeableCompensationSalarySummary": "€90K - €120K"})
        self.assertEqual(facts("ashby", ashby)["compensation"], "€90K - €120K")
        lever = dict(LEVER_JOB, categories={"location": "Lima"}, salaryDescriptionPlain="Up to\n$150k  + bonus")
        self.assertEqual((facts("lever", lever)["places"], facts("lever", lever)["compensation"]),
                         ([{"label": "Lima", "country": ""}], "Up to $150k + bonus"))

    def test_apply_url_is_normalized_like_a_stored_url(self):
        ashby = dict(ASHBY_JOB, applyUrl="https://Jobs.AshbyHQ.com/acme/1/application?utm_source=x&b=2#form")
        self.assertEqual(facts("ashby", ashby)["apply_url"], "https://jobs.ashbyhq.com/acme/1?b=2")
        elsewhere = dict(LEVER_JOB, applyUrl="https://careers.acme.test/apply/1/?gh_src=y")
        self.assertEqual(facts("lever", elsewhere)["apply_url"], "https://careers.acme.test/apply/1")
        self.assertEqual(facts("ashby", dict(ASHBY_JOB, applyUrl="https://[bad/1"))["apply_url"], "—")

    def test_non_finite_pay_is_unknown(self):
        huge = 10 ** 1000
        self.assertEqual(facts("lever", dict(LEVER_JOB, salaryRange={"min": 1, "max": huge}))["compensation"],
                         "1–" + str(huge))
        for low, high in ((float("inf"), 5), (1, float("nan")), (float("-inf"), float("inf")), (True, 5)):
            job = dict(LEVER_JOB, salaryRange={"min": low, "max": high, "currency": "USD"})
            self.assertEqual(facts("lever", job)["compensation"], "—")
        self.assertEqual(facts("lever", dict(LEVER_JOB, salaryRange={"min": 50.5, "max": 60}))["compensation"],
                         "50.5–60")

    def test_apply_url_is_http_or_unknown(self):
        for value in ("mailto:jobs@acme.test", "https://acme.test/a b", "", None, 7):
            self.assertEqual(facts("ashby", dict(ASHBY_JOB, applyUrl=value))["apply_url"], "—")

    def test_an_empty_job_is_all_unknown(self):
        for ats in ATS:
            self.assertEqual(facts(ats, {}), EMPTY_FACTS)

    def test_wrongly_typed_fields_never_raise(self):
        junk = (None, 5, 1e30, True, "x", ["x"], {"x": 1}, [None], [5], [{"location": 5, "address": "x"}])
        for ats, job in (("ashby", ASHBY_JOB), ("greenhouse", GREENHOUSE_JOB), ("lever", LEVER_JOB)):
            for key in job:
                for value in junk:
                    with self.subTest(ats=ats, key=key, value=value):
                        out = facts(ats, dict(job, **{key: value}))
                        self.assertEqual(tuple(out), tuple(EMPTY_FACTS))
                        for name in ("jd_date", "work_model", "workplace_type", "employment_type",
                                     "compensation", "apply_url"):
                            self.assertIsInstance(out[name], str)
                        for place in out["places"]:
                            self.assertTrue(isinstance(place["label"], str) and place["label"])
                            self.assertIsInstance(place["country"], str)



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
