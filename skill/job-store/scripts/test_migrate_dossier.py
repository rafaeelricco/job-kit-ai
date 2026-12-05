import os
import tempfile
import unittest

from migrate_dossier import migrate_payload, migrate_text
from validate_dossier import validate

MARKER = "<!-- scout never writes below this line -->"

LEGACY = """---
company: "Acme"
title: "Senior Engineer"
url: "https://example.com/jobs/1"
status: applied
first_seen: 2026-08-18
last_seen: 2026-08-20
score: 10
bucket: direct
channel: ats
---

# Acme — Senior Engineer

## Verdict

score **10** · direct · live

## Posting facts

| key                  | value                         |
| -------------------- | ----------------------------- |
| status               | live                          |
| salary               | $120k \\| USD                  |
| eligibility          | confirmed                     |
| eligibility_evidence | Remote, "anywhere" in LATAM   |
| match_score          | 82                            |
| match_decision       | strong_match                  |
| match_confidence     | 0.9                           |

## The role

**Snapshot** — Build things.

## Provenance

source linkedin-remote · channel ats · author — · date 2026-08-18

{marker}

- 2026-08-18 · found by scout — job-scout
- 2026-08-19 · equivalent of scout/jobs/2026-08-19-acme--senior-engineer.md — job-scout
- 2026-08-20 · applied via ats — job-apply
""".format(marker=MARKER)


class MigrateTests(unittest.TestCase):
    def test_lifts_gates_and_flags_incomplete(self) -> None:
        text, errors = migrate_text(LEGACY)
        self.assertEqual(errors, [])
        assert text is not None
        head = text.split("\n---\n", 1)[0]
        self.assertNotIn("score: 10", head)
        self.assertNotIn("bucket:", head)
        for line in (
            "source: linkedin-remote",
            "eligibility: confirmed",
            'eligibility_evidence: "Remote, \\"anywhere\\" in LATAM"',
            'salary: "$120k | USD"',
            "incomplete: true",
        ):
            self.assertIn(line, head)
        for key in ("match_score", "match_decision", "match_confidence", "apply_url"):
            self.assertNotIn(key, head)
        self.assertEqual(validate(text), [])

    def test_body_untouched_and_redundant_scout_events_dropped(self) -> None:
        text, _ = migrate_text(LEGACY)
        assert text is not None
        above_old, below_old = LEGACY.split("\n---\n", 1)[1].split(MARKER)
        above_new, below_new = text.split("\n---\n", 1)[1].split(MARKER)
        self.assertEqual(above_new, above_old)
        self.assertEqual(below_new, "\n\n- 2026-08-20 · applied via ats — job-apply\n")

    def test_log_with_only_dropped_events_ends_at_marker(self) -> None:
        legacy = LEGACY.replace("- 2026-08-20 · applied via ats — job-apply\n", "")
        text, _ = migrate_text(legacy)
        assert text is not None
        self.assertTrue(text.endswith(MARKER + "\n"))
        self.assertEqual(validate(text), [])

    def test_idempotent(self) -> None:
        text, _ = migrate_text(LEGACY)
        assert text is not None
        self.assertEqual(migrate_text(text), (None, []))

    def test_stub_without_provenance_gets_operator_source(self) -> None:
        stub = LEGACY.split("## Verdict")[0] + MARKER + "\n\n- 2026-09-11 · applied via ats — job-apply\n"
        text, errors = migrate_text(stub)
        self.assertEqual(errors, [])
        assert text is not None
        self.assertIn("source: operator", text)
        self.assertIn("salary: —", text)

    def test_write_is_opt_in_and_releases_lock(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "a.md")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(LEGACY)
            code, dry = migrate_payload({"paths": [path]})
            self.assertEqual((code, dry["dossiers"][0]["action"]), (0, "would_migrate"))
            with open(path, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), LEGACY)
            code, done = migrate_payload({"paths": [path], "write": True})
            self.assertEqual(done["dossiers"][0]["action"], "migrated")
            self.assertEqual(sorted(os.listdir(tmp)), ["a.md"])
            code, again = migrate_payload({"paths": [path], "write": True})
            self.assertEqual(again["dossiers"][0]["action"], "current")

    def test_bad_payloads(self) -> None:
        for payload in ([], {"paths": ["rel.md"]}, {"paths": [], "write": "yes"}, {"paths": [], "x": 1}):
            code, result = migrate_payload(payload)
            self.assertEqual((code, list(result)), (1, ["migrate_error"]), payload)


if __name__ == "__main__":
    unittest.main()
