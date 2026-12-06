"""Pin the JSON boundary codecs in models.py: each rejection names its field."""

import re
import unittest

from models import (
    CandidateProfile,
    Experience,
    JobProfile,
    MatchResult,
    ScoreBreakdown,
)


def exact(message: str) -> str:
    return "^" + re.escape(message) + "$"


class ExperienceTests(unittest.TestCase):
    def test_reads_company_position_and_date(self):
        role = Experience.from_json(
            {"company": "Acme", "position": "Engineer", "date": "2020"}
        )
        self.assertEqual(role, Experience("Acme", "Engineer", "2020"))

    def test_date_defaults_to_empty(self):
        role = Experience.from_json({"company": "Acme", "position": "Engineer"})
        self.assertEqual(role.date, "")

    def test_rejects_non_string_company_or_position(self):
        message = exact("experience company and position must be strings")
        for value in (
            {"company": 1, "position": "Engineer"},
            {"company": "Acme", "position": 1},
            {"position": "Engineer"},
        ):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, message):
                    Experience.from_json(value)

    def test_rejects_non_string_date(self):
        with self.assertRaisesRegex(
            ValueError, exact("experience date must be a string")
        ):
            Experience.from_json({"company": "Acme", "position": "E", "date": 1})


class CandidateProfileTests(unittest.TestCase):
    def test_reads_every_field(self):
        candidate = CandidateProfile.from_json(
            {
                "roles": ["Backend"],
                "skills": ["Python"],
                "years_experience": 5,
                "experience": [{"company": "Acme", "position": "Engineer"}],
            }
        )
        self.assertEqual(candidate.roles, ("Backend",))
        self.assertEqual(candidate.skills, ("Python",))
        self.assertEqual(candidate.years_experience, 5)
        self.assertEqual(candidate.role_pairs, frozenset({("Acme", "Engineer")}))

    def test_absent_fields_are_empty(self):
        candidate = CandidateProfile.from_json({})
        self.assertEqual(candidate.roles, ())
        self.assertEqual(candidate.skills, ())
        self.assertIsNone(candidate.years_experience)
        self.assertEqual(candidate.experience, ())

    def test_rejects_experience_that_is_not_an_array_of_objects(self):
        message = exact("candidate.experience must be an array")
        for raw in ({"company": "Acme"}, ["Acme"], "Acme"):
            with self.subTest(raw=raw):
                with self.assertRaisesRegex(ValueError, message):
                    CandidateProfile.from_json({"experience": raw})

    def test_rejects_string_lists_by_name(self):
        for name in ("roles", "skills"):
            for raw in ("Python", ["Python", 1]):
                with self.subTest(name=name, raw=raw):
                    with self.assertRaisesRegex(
                        ValueError,
                        exact(f"candidate.{name} must be an array of strings"),
                    ):
                        CandidateProfile.from_json({name: raw})

    def test_rejects_non_integer_years(self):
        for raw in ("5", True, 5.0):
            with self.subTest(raw=raw):
                with self.assertRaisesRegex(
                    ValueError,
                    exact("candidate.years_experience must be an integer"),
                ):
                    CandidateProfile.from_json({"years_experience": raw})


class JobProfileTests(unittest.TestCase):
    def test_reads_every_field(self):
        job = JobProfile.from_json(
            {
                "url": "https://example.com/1",
                "title": "Engineer",
                "seniority": "Senior",
                "years_experience": "5+",
                "required_skills": ["Python"],
                "preferred_skills": ["Go"],
            }
        )
        self.assertEqual(job.url, "https://example.com/1")
        self.assertEqual(job.title, "Engineer")
        self.assertEqual(job.seniority, "Senior")
        self.assertEqual(job.years_experience, "5+")
        self.assertEqual(job.required_skills, ("Python",))
        self.assertEqual(job.preferred_skills, ("Go",))

    def test_absent_fields_default(self):
        job = JobProfile.from_json({})
        self.assertEqual((job.url, job.title), ("", ""))
        self.assertIsNone(job.seniority)
        self.assertIsNone(job.years_experience)

    def test_rejects_non_string_url_and_title(self):
        for name in ("url", "title"):
            with self.subTest(name=name):
                with self.assertRaisesRegex(
                    ValueError, exact(f"job.{name} must be a string")
                ):
                    JobProfile.from_json({name: 1})

    def test_rejects_optional_strings_by_name(self):
        for name in ("seniority", "years_experience"):
            with self.subTest(name=name):
                with self.assertRaisesRegex(
                    ValueError, exact(f"job.{name} must be a string")
                ):
                    JobProfile.from_json({name: 5})

    def test_rejects_skill_lists_by_name(self):
        for name in ("required_skills", "preferred_skills"):
            with self.subTest(name=name):
                with self.assertRaisesRegex(
                    ValueError, exact(f"job.{name} must be an array of strings")
                ):
                    JobProfile.from_json({name: [1]})


CELLS = (
    "experience",
    "seniority",
    "role_type",
    "location",
    "domain",
    "language",
    "preferences",
)


class ScoreBreakdownTests(unittest.TestCase):
    def test_reads_every_cell(self):
        raw = {name: index for index, name in enumerate(CELLS, start=1)}
        raw["primary_stack"] = {"held": 2, "required": 3}
        breakdown = ScoreBreakdown.from_json(raw)
        for index, name in enumerate(CELLS, start=1):
            self.assertEqual(getattr(breakdown, name), index)
        assert breakdown.primary_stack is not None
        self.assertEqual(
            (breakdown.primary_stack.held, breakdown.primary_stack.required), (2, 3)
        )

    def test_rejects_a_non_object(self):
        with self.assertRaisesRegex(
            ValueError, exact("score_breakdown must be an object")
        ):
            ScoreBreakdown.from_json([])

    def test_rejects_non_integer_cells_by_name(self):
        for name in CELLS:
            for raw in ("1", True):
                with self.subTest(name=name, raw=raw):
                    with self.assertRaisesRegex(
                        ValueError,
                        exact(f"{name}: cell: must be an integer, got {raw!r}"),
                    ):
                        ScoreBreakdown.from_json({name: raw})

    def test_rejects_a_stack_without_counts(self):
        with self.assertRaisesRegex(
            ValueError, exact("primary_stack: cell must carry held/required counts")
        ):
            ScoreBreakdown.from_json({"primary_stack": 3})

    def test_rejects_non_integer_stack_counts(self):
        for key in ("held", "required"):
            for raw in ("1", True, None):
                counts = {"held": 1, "required": 2, key: raw}
                with self.subTest(key=key, raw=raw):
                    with self.assertRaisesRegex(
                        ValueError,
                        exact(f"primary_stack.{key}: must be an integer, got {raw!r}"),
                    ):
                        ScoreBreakdown.from_json({"primary_stack": counts})

    def test_ignored_cells_are_dropped_without_validation(self):
        breakdown = ScoreBreakdown.from_json(
            {"primary_stack": "bad", "experience": "bad", "role_type": "bad"},
            ignored=("primary_stack", "experience", "role_type"),
        )
        self.assertIsNone(breakdown.primary_stack)
        self.assertIsNone(breakdown.experience)
        self.assertIsNone(breakdown.role_type)

    def test_ignoring_one_cell_keeps_the_others(self):
        raw = {"primary_stack": {"held": 1, "required": 2}, "experience": 3, "role_type": 4}
        for name in ("primary_stack", "experience", "role_type"):
            with self.subTest(name=name):
                breakdown = ScoreBreakdown.from_json(raw, ignored=(name,))
                self.assertIsNone(getattr(breakdown, name))
                for other in {"primary_stack", "experience", "role_type"} - {name}:
                    self.assertIsNotNone(getattr(breakdown, other))


class MatchResultTests(unittest.TestCase):
    def test_rejects_a_non_object(self):
        with self.assertRaisesRegex(ValueError, exact("MatchResult must be an object")):
            MatchResult.from_json([])

    def test_url_reads_the_source(self):
        result = MatchResult.from_json(
            {"url": "https://example.com/1", "score_breakdown": {}}
        )
        self.assertEqual(result.url, "https://example.com/1")

    def test_computed_fields_never_ride_through(self):
        result = MatchResult.from_json(
            {"url": "u", "level": "strong", "reasons": {}, "score_breakdown": {}}
        )
        self.assertEqual(set(result.source), {"url", "score_breakdown"})


if __name__ == "__main__":
    unittest.main()
