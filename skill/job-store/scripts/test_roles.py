import unittest

from roles import constraints_error, display, is_slug, level_allowed, levels, phrase, role_match

SLUGS = ["fullstack-engineer", "frontend-engineer", "software-engineer", "ai-engineer"]


class RolesTest(unittest.TestCase):
    def test_spellings_match_one_slug(self):
        for title in ("Senior Full-Stack Engineer", "Full Stack Engineer", "fullstack engineer (remote)"):
            self.assertEqual(role_match(title, SLUGS), "fullstack-engineer")
        self.assertEqual(role_match("Sr. Front End Engineer II", SLUGS), "frontend-engineer")
        self.assertEqual(role_match("Lead AI Engineer", SLUGS), "ai-engineer")

    def test_whole_words_only(self):
        self.assertIsNone(role_match("Software Engineering Manager", SLUGS))
        self.assertIsNone(role_match("Email Engineer", ["ai-engineer"]))
        self.assertIsNone(role_match("Senior Backend Engineer", SLUGS))

    def test_free_text_role(self):
        self.assertEqual(role_match("Senior Full-Stack Engineer", ["Full Stack Engineer"]), "Full Stack Engineer")
        self.assertIsNone(role_match("Software Engineering Manager", ["Software Engineer"]))

    def test_file_order_wins(self):
        self.assertEqual(role_match("Senior AI Engineer", ["ai-engineer", "software-engineer"]), "ai-engineer")

    def test_levels(self):
        self.assertEqual(levels("Sr. Software Engineer"), {"senior"})
        self.assertEqual(levels("Frontend Engineer II"), {"mid"})
        self.assertEqual(levels("Mid-Level Engineer"), {"mid"})
        self.assertEqual(levels("Lead AI Engineer"), set())
        self.assertEqual(levels("Engineer III"), set())
        self.assertEqual(levels("Mid-Market Account Executive"), set())
        self.assertEqual(levels("Account Executive, Mid-size"), set())
        self.assertEqual(levels("Associate Director, Engineering"), set())
        self.assertEqual(levels("Associate Product Manager"), {"junior"})
        self.assertEqual(levels("Mid Engineer"), {"mid"})

    def test_level_allowed(self):
        self.assertTrue(level_allowed("Staff Engineer", []))
        self.assertTrue(level_allowed("Product Engineer", ["senior"]))
        self.assertFalse(level_allowed("Frontend Engineer II", ["senior"]))
        self.assertTrue(level_allowed("Senior/Staff Engineer", ["senior"]))
        self.assertTrue(level_allowed("Mid-Market Account Executive", ["senior"]))

    def test_slug_rules(self):
        self.assertTrue(is_slug("forward-deployed-engineer"))
        for bad in ("Fullstack Engineer", "senior-software-engineer", "front--end", "-ai", ""):
            self.assertFalse(is_slug(bad))
        self.assertEqual(phrase("fullstack-engineer"), "fullstack engineer")
        self.assertEqual(display("ai-engineer"), "AI Engineer")

    def test_constraints_error(self):
        self.assertIsNone(constraints_error(["ai-engineer"], []))
        self.assertIsNone(constraints_error(["ai-engineer"], ["mid", "senior"]))
        self.assertIn("role slugs", constraints_error(["AI Engineer"], []))
        self.assertIn("seniority", constraints_error(["ai-engineer"], ["lead"]))
        self.assertIn("seniority", constraints_error(["ai-engineer"], "senior"))


if __name__ == "__main__":
    unittest.main()
