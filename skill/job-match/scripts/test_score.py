import copy
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from typing import Dict, List, Optional

from models import LEVELS
from score import experience_points, role_type_points, score_all


FACTORS = (
    "primary_stack",
    "experience",
    "seniority",
    "role_type",
    "location",
    "domain",
    "language",
    "preferences",
)

POSTING = """Senior Full Stack Engineer

We need strong TypeScript experience across our services.
You will build React interfaces every day.
Postgres powers our data layer.
Nice to have: GraphQL in production.
Expect a 24/7 on-call rotation every other week.
"""

QUOTES = {
    "TypeScript": "We need strong TypeScript experience across our services.",
    "React": "You will build React interfaces every day.",
    "Postgres": "Postgres powers our data layer.",
    "GraphQL": "Nice to have: GraphQL in production.",
}

CANDIDATE = {
    "roles": ["Full Stack Engineer"],
    "skills": ["TypeScript", "React.js", "Postgres", "GraphQL"],
    "years_experience": 8,
    "experience": [{"company": "Acme", "position": "Senior Engineer"}],
}

URL = "https://example.com/jobs/1"


def job(**overrides) -> Dict[str, object]:
    value: Dict[str, object] = {
        "url": URL,
        "title": "Senior Full Stack Engineer",
        "seniority": "Senior",
        "years_experience": "6+ years",
        "required_skills": ["TypeScript", "React", "Postgres"],
        "preferred_skills": ["GraphQL"],
        "quotes": dict(QUOTES),
    }
    value.update(overrides)
    return value


def match(risks: Optional[List[object]] = None, **cells) -> Dict[str, object]:
    breakdown = {name: None for name in FACTORS}
    breakdown.update({"seniority": 15, "location": 10, "domain": 5, "language": None, "preferences": 5})
    breakdown.update(cells)
    return {"url": URL, "score_breakdown": breakdown, "risks": risks or []}


def run(job_value=None, match_value=None, candidate=None, posting: Optional[str] = POSTING) -> Dict[str, object]:
    payload: Dict[str, object] = {
        "candidate": candidate or CANDIDATE,
        "jobs": [job_value or job()],
        "matches": [match_value or match()],
    }
    if posting is not None:
        payload["postings"] = {URL: posting}
    (row,) = score_all(payload)
    return row


def level(**kwargs) -> str:
    row = run(**kwargs)
    assert "score_error" not in row, row
    return row["level"]


class ExperienceTests(unittest.TestCase):
    def test_points(self):
        cases = (
            (6, "6+ years", 20),
            (6, "1099 contract, 5+ years", 20),
            (9, "8-10 years", 20),
            (5, "8-10 years", 10),
            (5, "senior", None),
            (None, "6+", None),
            (5, None, None),
        )
        for candidate, required, expected in cases:
            with self.subTest(candidate=candidate, required=required):
                self.assertEqual(experience_points(candidate, required), expected)


class RoleTypeTests(unittest.TestCase):
    def test_points(self):
        cases = (
            ("Senior Full-Stack Engineer (Remote)", ["full stack engineer"], 15),
            ("Engineering Lead", ["Engineer"], 0),
            ("Senior Full-Stack Engineer", ["fullstack-engineer"], 15),
            ("Senior Front End Engineer", ["frontend-engineer"], 15),
            ("Software Engineering Manager", ["software-engineer"], 0),
            ("Engineer", [], None),
        )
        for title, roles, expected in cases:
            with self.subTest(title=title, roles=roles):
                self.assertEqual(role_type_points(title, roles), expected)


class LevelBoundaryTests(unittest.TestCase):
    """One rule of contract-match.md "Fit levels" per test, crossed from the Perfect fixture."""

    def test_everything_met_and_quoted_is_perfect(self):
        self.assertEqual(level(), "perfect_fit")

    def test_no_required_skills_is_insufficient_even_with_every_other_cell_full(self):
        self.assertEqual(level(job_value=job(required_skills=[], quotes={})), "insufficient_info")

    def test_all_core_cells_unknown_is_insufficient(self):
        candidate = dict(CANDIDATE, roles=[], years_experience=None)
        self.assertEqual(
            level(candidate=candidate, match_value=match(seniority=None)), "insufficient_info"
        )

    def test_one_core_cell_known_is_judged(self):
        candidate = dict(CANDIDATE, roles=[], years_experience=None)
        self.assertEqual(level(candidate=candidate), "strong")

    def test_two_misses_is_low_one_is_medium(self):
        one = job(required_skills=["TypeScript", "React", "Postgres", "Kotlin"])
        two = job(required_skills=["TypeScript", "React", "Postgres", "Kotlin", "Rust"])
        self.assertEqual(level(job_value=one), "medium")
        self.assertEqual(level(job_value=two), "low")

    def test_short_experience_counts_as_a_miss(self):
        short = job(years_experience="10+ years")
        self.assertEqual(level(job_value=short), "medium")
        both = job(years_experience="10+ years", required_skills=["TypeScript", "React", "Kotlin"])
        self.assertEqual(level(job_value=both), "low")

    def test_role_type_zero_alone_is_medium(self):
        self.assertEqual(level(job_value=job(title="Senior Full-Stack Developer")), "medium")

    def test_role_type_zero_with_another_core_gap_is_low(self):
        title = "Senior Full-Stack Developer"
        one_miss = job(title=title, required_skills=["TypeScript", "React", "Postgres", "Kotlin"])
        self.assertEqual(level(job_value=one_miss), "low")
        self.assertEqual(level(job_value=job(title=title), match_value=match(seniority=8)), "low")

    def test_seniority_two_steps_low_one_step_medium(self):
        self.assertEqual(level(match_value=match(seniority=0)), "low")
        self.assertEqual(level(match_value=match(seniority=8)), "medium")

    def test_quoted_risk_caps_at_medium(self):
        risk = {"text": "heavy on-call", "quote": "Expect a 24/7 on-call rotation every other week."}
        row = run(match_value=match(risks=[risk]))
        self.assertEqual(row["level"], "medium")
        self.assertEqual(row["reasons"]["risks"], [risk])

    def test_unquoted_risk_is_dropped_not_counted(self):
        risk = {"text": "toxic culture", "quote": "Our culture is toxic."}
        row = run(match_value=match(risks=[risk]))
        self.assertEqual(row["level"], "perfect_fit")
        self.assertEqual(row["risks"], [])
        self.assertEqual(row["evidence_dropped"], [{"list": "risks", "item": risk}])

    def test_held_skill_without_verified_quote_caps_at_medium(self):
        quotes = dict(QUOTES, Postgres="Postgres is our database of record.")  # not in posting
        self.assertEqual(level(job_value=job(quotes=quotes)), "medium")

    def test_quote_that_does_not_name_its_term_is_unverified(self):
        quotes = dict(QUOTES, Postgres=QUOTES["React"])
        self.assertEqual(level(job_value=job(quotes=quotes)), "medium")

    def test_no_posting_supplied_never_reaches_strong(self):
        self.assertEqual(level(posting=None), "medium")

    def test_missing_preferred_skill_is_strong_not_perfect(self):
        candidate = dict(CANDIDATE, skills=["TypeScript", "React", "Postgres"])
        self.assertEqual(level(candidate=candidate), "strong")

    def test_unknown_experience_is_strong_not_perfect(self):
        self.assertEqual(level(job_value=job(years_experience=None)), "strong")

    def test_partial_location_is_strong_not_perfect(self):
        self.assertEqual(level(match_value=match(location=5)), "strong")

    def test_minor_zero_cell_is_strong_not_perfect(self):
        for name in ("location", "domain", "language", "preferences"):
            with self.subTest(cell=name):
                self.assertEqual(level(match_value=match(**{name: 0})), "strong")

    def test_this_dot_labs_shape_is_not_perfect(self):
        """Issue #207: the title's stack, Angular unheld, previously scored 100/100."""
        posting = (
            "Senior Software Engineer (JavaScript, React, Angular, Vue)\n"
            "We are hiring experienced engineers for JavaScript, React, Angular, Vue.\n"
        )
        sentence = "We are hiring experienced engineers for JavaScript, React, Angular, Vue."
        terms = ["JavaScript", "React", "Angular", "Vue"]
        value = job(
            title="Senior Software Engineer (JavaScript, React, Angular, Vue)",
            years_experience=None,
            required_skills=terms,
            preferred_skills=[],
            quotes={t: sentence for t in terms},
        )
        candidate = dict(CANDIDATE, roles=["Software Engineer"], skills=["JavaScript", "React", "Vue"])
        row = run(job_value=value, candidate=candidate, posting=posting)
        self.assertEqual(row["level"], "medium")
        self.assertEqual([m["term"] for m in row["reasons"]["missing"]], ["Angular"])


class HardeningTests(unittest.TestCase):
    """Defects the #207 adversarial review proved; each pins one fix."""

    def test_unknown_seniority_is_strong_not_perfect(self):
        self.assertEqual(level(match_value=match(seniority=None)), "strong")

    def test_unknown_role_type_is_strong_not_perfect(self):
        self.assertEqual(level(candidate=dict(CANDIDATE, roles=[])), "strong")

    def test_non_dict_risks_are_dropped_without_error(self):
        row = run(match_value=match(risks=["x", 3, None]))
        self.assertEqual(row["level"], "perfect_fit")
        self.assertEqual([d["item"] for d in row["evidence_dropped"]], ["x", 3, None])

    def test_single_object_risk_is_judged_not_lost(self):
        value = match()
        value["risks"] = {"text": "heavy on-call", "quote": "Expect a 24/7 on-call rotation every other week."}
        self.assertEqual(level(match_value=value), "medium")

    def test_blank_risk_text_is_dropped(self):
        risk = {"text": "  ", "quote": "Expect a 24/7 on-call rotation every other week."}
        self.assertEqual(level(match_value=match(risks=[risk])), "perfect_fit")

    def test_error_row_carries_no_retired_or_forged_keys(self):
        value = match(seniority=16)
        value.update({"match_score": 99, "level": "perfect_fit", "strengths": ["x"]})
        row = run(match_value=value)
        self.assertIn("score_error", row)
        for key in ("match_score", "level", "strengths"):
            self.assertNotIn(key, row)

    def test_blank_required_terms_are_insufficient(self):
        self.assertEqual(level(job_value=job(required_skills=["", "  "], quotes={})), "insufficient_info")

    def test_duplicate_required_terms_count_once(self):
        value = job(required_skills=["TypeScript", "React", "Postgres", "Kotlin", "kotlin"])
        self.assertEqual(level(job_value=value), "medium")

    def test_held_case_variant_duplicate_keeps_level(self):
        value = job(required_skills=["TypeScript", "React", "Postgres", "react"])
        self.assertEqual(level(job_value=value), "perfect_fit")

    def test_quote_must_name_term_as_whole_token(self):
        posting = POSTING + "Good communication is required.\n"
        value = job(required_skills=["TypeScript", "React", "Go"], quotes=dict(QUOTES, Go="Good communication is required."))
        candidate = dict(CANDIDATE, skills=CANDIDATE["skills"] + ["Go"])
        self.assertEqual(level(job_value=value, candidate=candidate, posting=posting), "medium")

    def test_names_needs_a_token_boundary_on_both_sides(self):
        from score import names
        self.assertFalse(names("Django experience required.", "Go"))
        self.assertFalse(names("Good communication is required.", "Go"))
        self.assertTrue(names("We write Go daily.", "Go"))

    def test_off_code_cell_is_a_row_error(self):
        for name, bad in (("seniority", 5), ("location", 7), ("domain", 3)):
            with self.subTest(cell=name):
                row = run(match_value=match(**{name: bad}))
                self.assertIn("is not a contract code", row["score_error"])

    def test_malformed_job_fails_only_its_rows(self):
        other = "https://example.com/jobs/2"
        payload = {
            "candidate": CANDIDATE,
            "jobs": [job(), dict(job(), url=other, quotes={"React": 3})],
            "matches": [match(), dict(match(), url=other)],
            "postings": {URL: POSTING},
        }
        good, bad = score_all(payload)
        self.assertEqual(good["level"], "perfect_fit")
        self.assertEqual(bad["score_error"], "job.quotes must be an object of strings")


class ReasonsTests(unittest.TestCase):
    def test_insufficient_info_names_the_absent_evidence(self):
        empty = run(job_value=job(required_skills=[], quotes={}))
        self.assertEqual(empty["level"], "insufficient_info")
        self.assertIn({"factor": "required_skills", "code": None, "printed": None}, empty["reasons"]["factors"])
        candidate = dict(CANDIDATE, roles=[], years_experience=None)
        blank = run(job_value=job(years_experience=None), match_value=match(seniority=None), candidate=candidate)
        self.assertEqual(blank["level"], "insufficient_info")
        self.assertEqual(
            [(f["factor"], f["code"]) for f in blank["reasons"]["factors"]],
            [("seniority", None), ("experience", None), ("role_type", None)],
        )

    def test_factors_name_every_non_skill_cause(self):
        cases = (
            (job(years_experience="10+ years"), match(), [("experience", 10, "10+ years")]),
            (job(), match(seniority=8), [("seniority", 8, "Senior")]),
            (job(title="Senior Full-Stack Developer"), match(), [("role_type", 0, "Senior Full-Stack Developer")]),
            (job(), match(), []),
        )
        for value, cells, expected in cases:
            with self.subTest(expected=expected):
                row = run(job_value=value, match_value=cells)
                got = [(f["factor"], f["code"], f["printed"]) for f in row["reasons"]["factors"]]
                self.assertEqual(got, expected)

    def test_held_and_missing_carry_quotes_and_profile_items(self):
        value = job(required_skills=["TypeScript", "React", "Kotlin"], quotes=dict(QUOTES, Kotlin="Kotlin is nowhere"))
        row = run(job_value=value)
        self.assertEqual(
            row["reasons"]["held"],
            [
                {"term": "TypeScript", "quote": QUOTES["TypeScript"], "profile": "TypeScript"},
                {"term": "React", "quote": QUOTES["React"], "profile": "React.js"},
            ],
        )
        self.assertEqual(row["reasons"]["missing"], [{"term": "Kotlin", "quote": None}])

    def test_output_carries_no_number(self):
        row = run()
        for key in ("match_score", "confidence", "decision", "strengths", "gaps", "blockers"):
            self.assertNotIn(key, row)
        self.assertIn(row["level"], LEVELS)

    def test_retired_input_fields_never_ride_through(self):
        value = match()
        value.update({"match_score": 99, "decision": "excellent_match", "level": "perfect_fit"})
        row = run(match_value=value, job_value=job(required_skills=[], quotes={}))
        self.assertEqual(row["level"], "insufficient_info")
        self.assertNotIn("match_score", row)
        self.assertNotIn("decision", row)


class QuoteTests(unittest.TestCase):
    def test_whitespace_folding_only(self):
        quotes = dict(QUOTES, React="You will build   React\ninterfaces every day.")
        self.assertEqual(level(job_value=job(quotes=quotes)), "perfect_fit")

    def test_multi_word_term_split_by_whitespace_is_verified(self):
        candidate = dict(CANDIDATE, skills=CANDIDATE["skills"] + ["Ruby on Rails"])
        for quote in ("Experience with Ruby on\nRails is required.", "Experience with Ruby\xa0on  Rails is required."):
            with self.subTest(quote=quote):
                value = job(
                    required_skills=["TypeScript", "React", "Postgres", "Ruby on Rails"],
                    quotes=dict(QUOTES, **{"Ruby on Rails": quote}),
                )
                self.assertEqual(level(job_value=value, candidate=candidate, posting=POSTING + quote + "\n"), "perfect_fit")

    def test_title_is_a_quote_source(self):
        candidate = dict(CANDIDATE, skills=CANDIDATE["skills"] + ["Angular"])
        value = job(
            title="Senior Full Stack Engineer (Angular)",
            required_skills=["TypeScript", "React", "Postgres", "Angular"],
            quotes=dict(QUOTES, Angular="Senior Full Stack Engineer (Angular)"),
        )
        self.assertEqual(level(job_value=value, candidate=candidate), "perfect_fit")

    def test_quote_never_spans_title_and_posting(self):
        candidate = dict(CANDIDATE, skills=["TypeScript", "React Native", "Postgres", "GraphQL"])
        quotes = {k: v for k, v in QUOTES.items() if k != "React"}
        quotes["React Native"] = "React Native is required."
        value = job(
            title="Senior Full Stack Engineer React",
            required_skills=["TypeScript", "React Native", "Postgres"],
            quotes=quotes,
        )
        posting = "Native is required.\n" + POSTING
        row = run(job_value=value, candidate=candidate, posting=posting)
        self.assertEqual(row["level"], "medium")
        held = {item["term"]: item["quote"] for item in row["reasons"]["held"]}
        self.assertIsNone(held["React Native"])

    def test_no_case_or_punctuation_folding(self):
        quotes = dict(QUOTES, React="you will build React interfaces every day")
        self.assertEqual(level(job_value=job(quotes=quotes)), "medium")


class PayloadTests(unittest.TestCase):
    def test_worker_derived_cells_are_ignored(self):
        bogus = match(primary_stack={"held": 0, "required": 9}, experience=0, role_type=0)
        self.assertEqual(level(match_value=bogus), "perfect_fit")

    def test_out_of_range_cell_is_a_row_error(self):
        row = run(match_value=match(seniority=16))
        self.assertEqual(row["score_error"], "seniority: 16 outside 0..15")

    def test_duplicate_job_url_is_a_row_error(self):
        payload = {"candidate": CANDIDATE, "jobs": [job(), job()], "matches": [match()]}
        (row,) = score_all(payload)
        self.assertEqual(row["score_error"], "duplicate JobProfile url")

    def test_missing_job_is_a_row_error(self):
        payload = {"candidate": CANDIDATE, "jobs": [], "matches": [match()]}
        (row,) = score_all(payload)
        self.assertEqual(row["score_error"], "no JobProfile for this url")

    def test_bad_payloads_raise(self):
        for payload in ([match()], "x", {"candidate": {}, "jobs": [], "matches": [], "postings": []}):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                score_all(payload)

    def test_null_postings_reads_as_absent(self):
        payload = {"candidate": CANDIDATE, "jobs": [job()], "matches": [match()], "postings": None}
        (row,) = score_all(payload)
        self.assertEqual(row["level"], "medium")

    def test_rescore_drops_stale_score_outputs(self):
        stale = dict(match(), evidence_dropped=[{"list": "risks", "item": {"text": "x"}}], score_error="old")
        (row,) = score_all({"candidate": CANDIDATE, "jobs": [job()], "matches": [stale], "postings": {URL: POSTING}})
        self.assertNotIn("evidence_dropped", row)
        self.assertNotIn("score_error", row)

    def test_cli_reads_utf8_on_any_locale(self):
        posting = POSTING + "Você vai adorar “Á” trabalhar aqui.\n"
        payload = {"candidate": CANDIDATE, "jobs": [job()], "matches": [match()], "postings": {URL: posting}}
        result = subprocess.run(
            [sys.executable, str(Path(__file__).with_name("score.py"))],
            input=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            capture_output=True,
            check=False,
            env=dict(os.environ, PYTHONIOENCODING="cp1252"),
        )
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(json.loads(result.stdout.decode("utf-8"))[0]["level"], "perfect_fit")

    def test_non_string_posting_is_a_row_error(self):
        payload = {"candidate": CANDIDATE, "jobs": [job()], "matches": [match()], "postings": {URL: 3}}
        (row,) = score_all(payload)
        self.assertEqual(row["score_error"], "posting must be a string")

    def test_score_all_does_not_mutate_payload(self):
        payload = {"candidate": CANDIDATE, "jobs": [job()], "matches": [match()], "postings": {URL: POSTING}}
        before = copy.deepcopy(payload)
        score_all(payload)
        self.assertEqual(payload, before)


if __name__ == "__main__":
    unittest.main()
