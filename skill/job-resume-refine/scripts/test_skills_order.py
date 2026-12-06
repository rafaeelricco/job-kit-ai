"""One test per Skills rule moved out of contract-refine.md."""
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest import mock

import skills_order
from skills_order import order


class SkillsOrderTests(unittest.TestCase):
    def test_cap_is_twenty(self):
        self.assertEqual(len(order([], [], [], ["s{}".format(i) for i in range(30)])), 20)

    def test_required_then_preferred_then_primary_then_file_order(self):
        tokens = order([{"term": "Go", "fact": "Go"}], [{"term": "Docker", "fact": "Docker"}],
                       ["Python"], ["Rust", "Docker", "Python", "Go", "SQL"])
        self.assertEqual(tokens, ["Go", "Docker", "Python", "Rust", "SQL"])

    def test_posting_spelling_wins_for_same_fact(self):
        tokens = order([{"term": "JS", "fact": "JavaScript"}], [], [], ["JavaScript", "CSS"])
        self.assertEqual(tokens, ["JS", "CSS"])

    def test_unsupported_never_printed(self):
        self.assertEqual(order([{"term": "Kafka", "fact": None}], [], [], ["SQL"]), ["SQL"])

    def test_cli_and_bad_input(self):
        out = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO(json.dumps({"skills": ["SQL"]}))), redirect_stdout(out):
            self.assertEqual(skills_order.main(), 0)
        self.assertEqual(json.loads(out.getvalue()), {"tokens": ["SQL"]})
        out = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO("not json")), redirect_stdout(out):
            self.assertEqual(skills_order.main(), 2)


if __name__ == "__main__":
    unittest.main()
