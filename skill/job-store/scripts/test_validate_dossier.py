import os
import tempfile
import unittest
from typing import Callable, List, Tuple

from validate_dossier import validate, validate_payload

MARKER = "<!-- scout never writes below this line -->"

# A job-apply stub shaped like the real Cosuno dossier: no scout run, so no
# `## Posting` body yet; it is flagged incomplete and carries only the
# heading, the marker, and the append-only log below it.
CLEAN = """---
company: "Cosuno"
title: "Senior Full Stack Developer (TypeScript)"
url: "https://jobs.ashbyhq.com/cosuno/424ba681-0989-4961-82ad-10286e4aae71"
status: applied
first_seen: 2026-09-11
last_seen: 2026-09-11
channel: ats
source: operator
incomplete: true
---

# Cosuno — Senior Full Stack Developer (TypeScript)

<!-- scout never writes below this line -->

- 2026-09-11 · dossier opened by application, no scout run — job-apply
- 2026-09-11 · applied via ats — job-apply
"""

POSTING = """## Posting

Cosuno builds the procurement platform construction companies use to tender and award work.

### What you'll do

- Ship features across our TypeScript, React, and Node.js stack.
- Own services end to end, from design review to production monitoring.

### Requirements

- 5+ years building web products with TypeScript.
- Remote within the EU; we hire through our German entity.

"""

# A scout-written dossier: frontmatter gates plus the full posting.
FULL = (
    CLEAN.replace("incomplete: true\n", "eligibility: confirmed\n"
                  'eligibility_evidence: "Remote within the EU; we hire through our German entity."\n'
                  "salary: —\n")
    .replace("source: operator", "source: ashby-boards")
    .replace(MARKER, POSTING + MARKER)
)


def identity(text: str) -> str:
    return text


def swap(old: str, new: str) -> Callable[[str], str]:
    """Replace the one occurrence of ``old`` in the fixture with ``new``."""

    def transform(text: str) -> str:
        assert text.count(old) == 1, "fixture drifted: {0!r} not found once".format(old)
        return text.replace(old, new, 1)

    return transform


def range_frontmatter(text: str) -> str:
    """2026-09-11 Range defect: the date keys folded into a `source` line."""
    block = "first_seen: 2026-09-11\nlast_seen: 2026-09-11\n"
    assert block in text
    return text.replace(block, "", 1)


def legacy_verdict(text: str) -> str:
    """A pre-#206 body with a scout `## Verdict` section above the marker."""
    verdict = "## Verdict\n\nStrong direct-hire match on required skills.\n\n"
    assert MARKER in text
    return text.replace(MARKER, verdict + MARKER, 1)


def complete(text: str) -> str:
    """Drop the incomplete flag, as scout does once it fills `## Posting`."""
    return swap("incomplete: true\n", "")(text)


def drop_marker(text: str) -> str:
    assert text.count(MARKER + "\n\n") == 1
    return text.replace(MARKER + "\n\n", "", 1)


def double_marker(text: str) -> str:
    assert text.count(MARKER) == 1
    return text.replace(MARKER, MARKER + "\n" + MARKER, 1)


def double_status(text: str) -> str:
    assert text.count("status: applied") == 1
    return text.replace("status: applied", "status: applied\nstatus: new", 1)


def no_opening_fence(text: str) -> str:
    assert text.startswith("---\n")
    return text[len("---\n"):]


# (transform on CLEAN, expected errors). The first is the 2026-09-11 Range defect.
CASES: Tuple[Tuple[Callable[[str], str], List[str]], ...] = (
    (range_frontmatter, ["missing first_seen", "missing last_seen"]),
    (identity, []),
    (legacy_verdict, []),
    (lambda text: legacy_verdict(complete(text)), ["legacy section ## Verdict", "posting: no ## Posting section"]),
    (complete, ["posting: no ## Posting section"]),
    (swap("status: applied", "status: open"), ["status: not in new|applied|rejected|interview|offer|dropped"]),
    (swap("channel: ats", "channel: —"), ["channel: not in ats|direct_email|dm_request|founder"]),
    (swap("first_seen: 2026-09-11", "first_seen: 2026-02-30"), ["first_seen: not YYYY-MM-DD"]),
    (swap("incomplete: true", "incomplete: yes"), ["incomplete: only true", "posting: no ## Posting section"]),
    (swap("incomplete: true", "score: 8\nbucket: direct"), ["unknown key score", "unknown key bucket", "posting: no ## Posting section"]),
    (swap('url: "https://', 'url: "ftp://'), ["url: not an http(s) url"]),
    (drop_marker, ["marker: expected once, found 0"]),
    (double_marker, ["marker: expected once, found 2"]),
    (double_status, ["frontmatter: duplicate key status"]),
    (
        no_opening_fence,
        [
            "frontmatter: no --- on line 1",
            "missing company",
            "missing title",
            "missing url",
            "missing status",
            "missing first_seen",
            "missing last_seen",
            "missing channel",
            "missing source",
        ],
    ),
)

# (transform on FULL, expected errors).
FULL_CASES: Tuple[Tuple[Callable[[str], str], List[str]], ...] = (
    (identity, []),
    (swap("eligibility: confirmed", "eligibility: maybe"), ["eligibility: not in confirmed|incompatible|unknown"]),
    (swap("salary: —", "salary: —\nmatch_score: 78\napply_url: —"),
     ["unknown key match_score", "unknown key apply_url"]),
    (swap("### Requirements", "## Requirements"), ["posting: second-level heading in body: ## Requirements"]),
    (swap("we hire through our German entity.\n\n<!--", "we hire through… Show more\n\n<!--"),
     ["posting: ends clipped: ithin the EU; we hire through… Show more"]),
    (swap("we hire through our German entity.\n\n<!--", "we hire through our German entity.\n\nShow more\n\n<!--"),
     ["posting: ends clipped: Show more"]),
    (swap("we hire through our German entity.\n\n<!--", "we hire through our German entity.\nWe can't wait to meet you...\n\n<!--"), []),
    (swap("we hire through our German entity.\n\n<!--", "we hire through our German entity.\nQuestions? Click to see more\n\n<!--"), []),
    (lambda text: text.replace(POSTING, "## Posting\n\nAcme | Backend Engineer | REMOTE | Go. Email jobs@acme.example\n\n"), []),
    (lambda text: text.replace(POSTING, "## Posting\n\n"), ["posting: empty"]),
    (lambda text: text.replace(POSTING, "## The role\n\n**Snapshot** — x\n\n" + POSTING),
     ["legacy section ## The role"]),
)


class ValidateTests(unittest.TestCase):
    def test_golden_table(self):
        for transform, expected in CASES:
            with self.subTest(transform=getattr(transform, "__name__", repr(transform))):
                self.assertEqual(validate(transform(CLEAN)), expected)

    def test_full_posting_table(self):
        for index, (transform, expected) in enumerate(FULL_CASES):
            with self.subTest(case=index):
                self.assertEqual(validate(transform(FULL)), expected)


class PayloadTests(unittest.TestCase):
    def test_bad_shape(self):
        for payload in ({"paths": "x"}, [1]):
            with self.subTest(payload=payload):
                code, result = validate_payload(payload)
                self.assertEqual(code, 1)
                self.assertIn("paths array", str(result["validate_error"]))

    def test_missing_path_is_one_error(self):
        code, result = validate_payload({"paths": ["/no/such/file-does-not-exist.md"]})
        self.assertEqual(code, 0)
        errors = result["dossiers"][0]["errors"]
        self.assertEqual(len(errors), 1)
        self.assertTrue(errors[0].startswith("unreadable: "))

    def test_order_follows_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            clean_path = os.path.join(tmp, "clean.md")
            broken_path = os.path.join(tmp, "broken.md")
            with open(clean_path, "w", encoding="utf-8") as handle:
                handle.write(CLEAN)
            with open(broken_path, "w", encoding="utf-8") as handle:
                handle.write(swap("status: applied", "status: open")(CLEAN))

            code, result = validate_payload({"paths": [broken_path, clean_path]})

            self.assertEqual(code, 0)
            self.assertEqual([d["path"] for d in result["dossiers"]], [broken_path, clean_path])
            self.assertEqual(
                result["dossiers"][0]["errors"],
                ["status: not in new|applied|rejected|interview|offer|dropped"],
            )
            self.assertEqual(result["dossiers"][1]["errors"], [])


if __name__ == "__main__":
    unittest.main()
