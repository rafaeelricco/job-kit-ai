import json
import os
import subprocess
import sys
import tempfile
import unittest
from typing import Dict, List, Optional
from unittest.mock import patch

import slice_store
from slice_store import slice_payload

MARKER = "<!-- scout never writes below this line -->"
SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "slice_store.py")


POSTING = (
    "Build the platform our customers run on.\n\n"
    "### Requirements\n\n"
    "- 5+ years with TypeScript and React.\n"
    "- Remote, anywhere in Portugal."
)


def dossier(
    name: str,
    status: str = "new",
    log: Optional[List[str]] = None,
    gates: Optional[Dict[str, str]] = None,
    body: Optional[str] = POSTING,
) -> str:
    """A current dossier: frontmatter gates plus `## Posting`; ``body=None`` is a stub."""
    front = "".join("{0}: {1}\n".format(k, v) for k, v in (gates or {}).items())
    text = (
        "---\n"
        'company: "{n}"\n'
        'title: "Engineer {n}"\n'
        'url: "https://example.com/jobs/{n}"\n'
        "status: {s}\n"
        "first_seen: 2026-09-01\n"
        "last_seen: 2026-09-01\n"
        "channel: ats\n"
        "source: x\n"
        "{f}"
        "{inc}"
        "---\n\n"
        "# {n} — Engineer\n\n"
    ).format(n=name, s=status, f=front, inc="incomplete: true\n" if body is None else "")
    if body is not None:
        text += "## Posting\n\n" + body + "\n\n"
    text += MARKER + "\n\n"
    text += "\n".join(log or ["- 2026-09-01 · found by scout — job-scout"]) + "\n"
    return text


LEGACY = """---
company: "L"
title: "Engineer L"
url: "https://example.com/jobs/L"
status: new
first_seen: 2026-09-01
last_seen: 2026-09-01
score: 8
bucket: direct
channel: ats
---

# L — Engineer

## Verdict

score **8** · direct · live

## The role

**Snapshot** — Build things.

{marker}

- 2026-09-01 · found by scout — job-scout
""".format(marker=MARKER)


class SliceStore(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = os.path.realpath(self._tmp.name)
        self.jobs = os.path.join(self.root, "scout", "jobs")
        os.makedirs(self.jobs)

    def write(self, name: str, text: str) -> None:
        with open(os.path.join(self.jobs, name), "w", encoding="utf-8") as handle:
            handle.write(text)

    def run_slice(self, **payload: object) -> Dict[str, object]:
        payload["root"] = self.root
        code, result = slice_payload(payload)
        self.assertEqual(code, 0, result)
        return result

    def files(self, result: Dict[str, object]) -> List[str]:
        return [row["file"] for row in result["filter"]]  # type: ignore

    def seed(self) -> None:
        self.write("a-new.md", dossier("A"))
        self.write("b-applied.md", dossier("B", status="applied"))
        self.write("c-dropped.md", dossier("C", status="dropped"))
        self.write(
            "d-dead.md",
            dossier("D", log=["- 2026-09-02 · posting dead: gone — job-scout"]),
        )

    def test_new_selects_only_live_new(self) -> None:
        self.seed()
        result = self.run_slice(select="new")
        self.assertEqual(self.files(result), ["a-new.md"])
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["gaps"], [])

    def test_all_drops_dropped_and_dead(self) -> None:
        self.seed()
        result = self.run_slice(select="all")
        self.assertEqual(self.files(result), ["a-new.md", "b-applied.md"])

    def test_file_selection_ignores_status_and_dead(self) -> None:
        self.seed()
        for name in ("c-dropped.md", "d-dead.md"):
            result = self.run_slice(select=name)
            self.assertEqual(self.files(result), [name])

    def test_unknown_file_is_error(self) -> None:
        code, result = slice_payload({"root": self.root, "select": "nope.md"})
        self.assertEqual(code, 1)
        self.assertIn("slice_error", result)

    def test_live_again_revives(self) -> None:
        self.write(
            "e.md",
            dossier(
                "E",
                log=[
                    "- 2026-09-02 · posting dead: gone — job-scout",
                    "- 2026-09-03 · posting live again — job-scout",
                    "- 2026-09-04 · applied via ats — job-apply",
                ],
            ),
        )
        self.assertEqual(self.files(self.run_slice(select="new")), ["e.md"])

    def test_closure_after_reopen_kills(self) -> None:
        self.write(
            "f.md",
            dossier(
                "F",
                log=[
                    "- 2026-09-03 · posting live again — job-scout",
                    "- 2026-09-04 · posting dead: gone — job-prep",
                ],
            ),
        )
        self.assertEqual(self.files(self.run_slice(select="new")), [])

    def test_operator_reopen_is_not_posting_state(self) -> None:
        self.write(
            "g.md",
            dossier(
                "G",
                log=[
                    "- 2026-09-02 · posting dead: gone — job-scout",
                    "- 2026-09-03 · posting live again — operator",
                ],
            ),
        )
        self.assertEqual(self.files(self.run_slice(select="new")), [])

    def test_exclude(self) -> None:
        self.seed()
        result = self.run_slice(select="all", exclude=["applied"])
        self.assertEqual(self.files(result), ["a-new.md"])
        result = self.run_slice(select="new", exclude=["new"])
        self.assertEqual(self.files(result), [])

    def test_excerpt_carries_full_posting(self) -> None:
        self.write("a.md", dossier("A"))
        with patch("slice_store.read_dossier", wraps=slice_store.read_dossier) as read_dossier:
            result = self.run_slice(select="new")

        read_dossier.assert_called_once()
        self.assertEqual((result["count"], result["gaps"]), (1, []))
        one = result["excerpts"][0]  # type: ignore
        self.assertEqual(one["posting"], POSTING)
        self.assertFalse(one["incomplete"])
        self.assertEqual(
            (one["file"], one["url"], one["status"]),
            ("a.md", "https://example.com/jobs/A", "new"),
        )
        self.assertNotIn("score", one)
        self.assertNotIn("facts", one)
        self.assertNotIn("role", one)

    def test_excerpt_carries_first_seen(self) -> None:
        self.write("a.md", dossier("A"))
        one = self.run_slice(select="new")["excerpts"][0]  # type: ignore
        self.assertEqual(one["first_seen"], "2026-09-01")

    def test_dossier_without_first_seen_is_a_gap(self) -> None:
        self.write("a.md", dossier("A").replace("first_seen: 2026-09-01\n", ""))
        result = self.run_slice(select="new")
        self.assertEqual(result["count"], 0)
        self.assertEqual(result["gaps"][0]["reason"], "missing first_seen")  # type: ignore

    def test_posting_stops_at_marker(self) -> None:
        log = ["- 2026-09-01 · found by scout — job-scout", "- 2026-09-02 · applied via ats — job-apply"]
        self.write("a.md", dossier("A", log=log))
        posting = self.run_slice(select="all")["excerpts"][0]["posting"]  # type: ignore
        self.assertNotIn("applied via", posting)
        self.assertNotIn(MARKER, posting)

    def test_legacy_dossier_is_incomplete_text(self) -> None:
        self.write("l.md", LEGACY)
        one = self.run_slice(select="new")["excerpts"][0]  # type: ignore
        self.assertTrue(one["incomplete"])
        self.assertIn("**Snapshot** — Build things.", one["posting"])
        self.assertTrue(one["posting"].startswith("## Verdict"))

    def test_stub_is_incomplete(self) -> None:
        self.write("s.md", dossier("S", body=None))
        one = self.run_slice(select="new")["excerpts"][0]  # type: ignore
        self.assertEqual((one["posting"], one["incomplete"]), (None, True))

    def test_filter_reads_frontmatter_gates(self) -> None:
        self.write("a.md", dossier("A"))
        gates = {"eligibility": "confirmed", "eligibility_evidence": '"Remote, anywhere in the UK"'}
        self.write("p.md", dossier("P", gates=gates))
        rows = self.run_slice(select="new")["filter"]  # type: ignore
        self.assertEqual(
            rows,
            [
                {"file": "a.md", "company": "A", "title": "Engineer A",
                 "eligibility": "unknown", "eligibility_evidence": "—"},
                {"file": "p.md", "company": "P", "title": "Engineer P",
                 "eligibility": "confirmed", "eligibility_evidence": "Remote, anywhere in the UK"},
            ],
        )

    def test_job_profile_leaves_facts_to_worker(self) -> None:
        self.write("r.md", dossier("R", gates={"eligibility": "confirmed", "salary": '"$120,000"'}))
        job = self.run_slice(select="new")["excerpts"][0]["job"]  # type: ignore
        self.assertEqual(
            job,
            {
                "url": "https://example.com/jobs/R",
                "company": "R",
                "title": "Engineer R",
                "scout_score": None,
                "eligibility": "confirmed",
                "eligibility_evidence": None,
                "seniority": None,
                "work_model": None,
                "location": None,
                "years_experience": None,
                "work_auth": None,
                "hiring_route": None,
                "required_skills": [],
                "preferred_skills": [],
                "languages_required": [],
                "languages_preferred": [],
                "domain": None,
            },
        )

    def test_unparseable_goes_to_gaps(self) -> None:
        self.write("a-new.md", dossier("A"))
        self.write("junk.md", "not a dossier\n")
        os.makedirs(os.path.join(self.jobs, "x.md.lock"))
        result = self.run_slice(select="new")
        self.assertEqual(self.files(result), ["a-new.md"])
        self.assertEqual([g["path"] for g in result["gaps"]], [os.path.join(self.jobs, "junk.md")])  # type: ignore
        self.assertTrue(result["gaps"][0]["reason"])  # type: ignore

    def test_missing_store_is_empty(self) -> None:
        code, result = slice_payload({"root": os.path.join(self.root, "elsewhere"), "select": "new"})
        self.assertEqual((code, result["count"]), (0, 0))

    def test_bad_payloads(self) -> None:
        bad: List[object] = [
            [],
            {"select": "new"},
            {"root": "relative", "select": "new"},
            {"root": self.root},
            {"root": self.root, "select": "../x.md"},
            {"root": self.root, "select": "sideways"},
            {"root": self.root, "select": "new", "exclude": ["dead"]},
            {"root": self.root, "select": "new", "skip": "a.md"},
            {"root": self.root, "select": "new", "out": "rel"},
            {"root": self.root, "select": "new", "batch": 0},
            {"root": self.root, "select": "new", "legacy": True},
        ]
        for payload in bad:
            code, result = slice_payload(payload)
            self.assertEqual(code, 1, payload)
            self.assertEqual(list(result), ["slice_error"], payload)
        self.assertEqual(
            slice_payload({"select": "new"}),
            (1, {"slice_error": "root must be an absolute path"}),
        )

    def test_cli(self) -> None:
        self.write("a-new.md", dossier("A"))
        proc = subprocess.run(
            [sys.executable, SCRIPT],
            input=json.dumps({"root": self.root, "select": "new"}).encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=os.path.dirname(SCRIPT),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        cli_result = json.loads(proc.stdout)
        self.assertEqual(cli_result["count"], 1)
        self.assertEqual(len(cli_result["filter"]), 1)
        self.assertEqual(len(cli_result["excerpts"]), 1)
        proc = subprocess.run(
            [sys.executable, SCRIPT], input=b"{", stdout=subprocess.PIPE, stderr=subprocess.PIPE
        )
        self.assertEqual(proc.returncode, 1)
        self.assertIn("slice_error", json.loads(proc.stdout))


if __name__ == "__main__":
    unittest.main()
