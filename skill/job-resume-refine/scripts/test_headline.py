"""One test per Headline rule moved out of contract-refine.md."""
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest import mock

from headline import decide, main, slugify, stem

POSITIONS = ["frontend-engineer", "fullstack-engineer", "software-engineer"]
SENIOR_ROLES = ["Senior Software Engineer", "Software Engineer"]


def run(title, positions=POSITIONS, roles=SENIOR_ROLES, marker=True):
    return decide(title, positions, roles, marker)


class HeadlineTests(unittest.TestCase):
    def test_ladder_word_keeps_base(self):
        from headline import LADDER
        for word in LADDER:
            self.assertEqual(run("Frontend Engineer, {}".format(word.title())), (None, "ladder", None), word)
        self.assertEqual(run("Tech Lead, Frontend"), (None, "ladder", None))

    def test_digit_roman_or_level_code_keeps_base(self):
        for title in ("Software Engineer II", "Software Engineer 3", "SWE L5", "Engineer IC4", "Engineer E5",
                      "Frontend Engineer, Team XII", "Frontend Engineer, XI", "Frontend Engineer iii",
                      "Software Engineer IV", "Frontend Engineer XXIV"):
            self.assertEqual(run(title)[1], "ladder", title)
        self.assertEqual(run("Frontend Engineer, Vision")[1], "match")

    def test_cut_at_first_comma_or_spaced_separator(self):
        for title in ("Frontend Engineer, Payments", "Frontend Engineer - Payments",
                      "Frontend Engineer – Payments", "Frontend Engineer — Payments",
                      "Frontend Engineer | Payments"):
            self.assertEqual(run(title), ("Frontend Engineer", "match", "frontend-engineer"), title)

    def test_hyphen_inside_a_word_is_not_a_separator(self):
        self.assertEqual(run("Full-Stack Engineer"), ("Full-Stack Engineer", "match", "fullstack-engineer"))

    def test_cuts_then_drops_parentheticals(self):
        for title in ("Frontend Engineer (Remote, US)", "Frontend Engineer (Remote)",
                      "Software Engineer (Remote, EU) Payments", "Frontend Engineer (US - Remote) Platform",
                      "Frontend Engineer (a (b) c)"):
            self.assertEqual(run(title)[1], "match", title)

    def test_leftover_slash_amp_colon_at_keeps_base(self):
        for title in ("Frontend/Backend Engineer", "Frontend & Mobile Engineer",
                      "Engineer: Frontend", "Engineer @ Acme"):
            self.assertEqual(run(title), (None, "separator", None), title)

    def test_strips_one_leading_senior_variant(self):
        for title in ("Senior Frontend Engineer", "Sr. Frontend Engineer", "Sr Frontend Engineer", "Sr.Frontend Engineer"):
            self.assertEqual(run(title)[2], "frontend-engineer", title)
        self.assertEqual(run("Senior Senior Frontend Engineer")[1], "no_slug")

    def test_whole_remainder_must_equal_slug(self):
        self.assertEqual(run("Frontend Engineer Platform"), (None, "no_slug", None))
        self.assertEqual(run("Data Engineer"), (None, "no_slug", None))

    def test_case_and_punctuation_ignored_but_posting_spelling_printed(self):
        self.assertEqual(run("FRONTEND engineer"), ("FRONTEND engineer", "match", "frontend-engineer"))
        self.assertEqual(run("Fullstack Engineer")[0], "Fullstack Engineer")

    def test_senior_prefix_only_when_posting_and_experience_have_it(self):
        self.assertEqual(run("Senior Software Engineer")[0], "Senior Software Engineer")
        self.assertEqual(run("Senior Software Engineer", roles=["Software Engineer"])[0], "Software Engineer")
        self.assertEqual(run("Software Engineer")[0], "Software Engineer")

    def test_no_marker_keeps_base(self):
        self.assertEqual(run("Frontend Engineer", marker=False), (None, "no_marker", None))

    def test_empty_positions_keep_base(self):
        self.assertEqual(run("Frontend Engineer", positions=[]), (None, "no_slug", None))

    def test_stem_slugify_collapses_runs_and_strips_edges(self):
        self.assertEqual(slugify("  Jane  O'Doe "), "Jane_O_Doe")
        self.assertEqual(stem("José Silva", "Senior Full-Stack Engineer (Remote)"),
                         "José_Silva_Senior_Full_Stack_Engineer_Remote_Resume")

    def test_cli_decide_and_bad_input(self):
        payload = json.dumps({"posting_title": "Frontend Engineer", "positions": POSITIONS,
                              "experience_positions": [], "has_marker": True})
        out = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO(payload)), redirect_stdout(out):
            self.assertEqual(main(["headline.py", "decide"]), 0)
        self.assertEqual(json.loads(out.getvalue())["headline"], "Frontend Engineer")
        out = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO("{}")), redirect_stdout(out):
            self.assertEqual(main(["headline.py", "decide"]), 2)
        self.assertIn("error", json.loads(out.getvalue()))
        for bad in ({"positions": "frontend-engineer"}, {"has_marker": "false"},
                    {"experience_positions": [1]}, {"posting_title": 7}):
            data = dict({"posting_title": "Frontend Engineer", "positions": POSITIONS,
                         "experience_positions": [], "has_marker": True}, **bad)
            out = io.StringIO()
            with mock.patch("sys.stdin", io.StringIO(json.dumps(data))), redirect_stdout(out):
                self.assertEqual(main(["headline.py", "decide"]), 2, bad)
            self.assertIn("error", json.loads(out.getvalue()))


if __name__ == "__main__":
    unittest.main()
