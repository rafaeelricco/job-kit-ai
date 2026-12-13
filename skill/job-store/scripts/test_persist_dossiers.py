import json
import os
import subprocess
import sys
import tempfile
import unittest
from typing import List

import application_history
import persist_dossiers
from persist_dossiers import (
    LOCK_RETRIES, MARKER, evidence_ok, format_posting, head_lines, lock_name, neutralize, persist_payload,
    quoted, slug,
)
from validate_dossier import validate

TODAY = "2026-12-06"
URL = "https://example.com/jobs/123"
OTHER_URL = "https://example.com/jobs/456"
POSTING = """Acme Corp builds synthetic fixtures.

## What you will do

- Ship features.

Remote, anywhere in Canada.
"""

EXISTING = """---
company: "Acme Corp"
title: "Software Engineer"
url: "https://example.com/jobs/123"
status: applied
first_seen: 2026-11-01
last_seen: 2026-11-02
channel: ats
source: example-boards
eligibility: unknown
eligibility_evidence: —
salary: —
---

# Acme Corp — Software Engineer

## Posting

Old body.

<!-- scout never writes below this line -->

- 2026-11-03 · applied via ats — job-apply

> an application record
"""
TAIL = EXISTING[EXISTING.index(MARKER):]
UNSUBMITTED = EXISTING.replace("status: applied", "status: new").replace(TAIL, MARKER + "\n")
STUB = """---
company: "Acme Corp"
title: "Software Engineer"
url: "https://example.com/jobs/123"
status: applied
first_seen: 2026-11-01
last_seen: 2026-11-01
channel: ats
source: operator
incomplete: true
---

# Acme Corp — Software Engineer

<!-- scout never writes below this line -->

- 2026-11-01 · applied via ats — job-apply
"""


def live(**changes: object) -> dict:
    row = {
        "url": URL, "company": "Acme Corp", "title": "Software Engineer", "status": "live", "level": "medium",
        "posting": POSTING, "eligibility": "confirmed", "eligibility_evidence": "Remote, anywhere in Canada.",
        "salary": "—", "source": "example-boards", "channel": "ats",
    }
    row.update(changes)
    return row


def dead(**changes: object) -> dict:
    row = {"url": URL, "status": "dead", "status_reason": "This job is no longer available"}
    row.update(changes)
    return row


class StoreCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = os.path.realpath(self.tmp.name)
        self.jobs = os.path.join(self.root, "scout", "jobs")
        self.sleeps: List[float] = []

    def run_rows(self, rows: List[dict], today: str = TODAY, **top: object) -> dict:
        payload = dict({"root": self.root, "rows": rows}, **top)
        code, result = persist_payload(payload, today, sleep=self.sleeps.append)
        self.assertEqual(code, 0, result)
        return result

    def one(self, row: dict, **top: object) -> dict:
        return self.run_rows([row], **top)["rows"][0]

    def put(self, name: str, text: str) -> None:
        os.makedirs(self.jobs, exist_ok=True)
        with open(os.path.join(self.jobs, name), "w", encoding="utf-8", newline="") as handle:
            handle.write(text)

    def text(self, name: str) -> str:
        with open(os.path.join(self.jobs, name), encoding="utf-8", newline="") as handle:
            return handle.read()

    def names(self) -> List[str]:
        return sorted(os.listdir(self.jobs)) if os.path.isdir(self.jobs) else []


class FormatTests(unittest.TestCase):
    def test_slug_and_quoting(self):
        self.assertEqual(slug("  Acme & Sons, Inc. "), "acme-sons-inc")
        self.assertEqual(quoted('Say "hi"\\now\n twice'), '"Say \\"hi\\"\\\\now twice"')
        self.assertEqual(quoted("—"), "—")

    def test_each_untrusted_line_form_is_neutralized(self):
        cases = {
            "# H1": "### H1", "## H2": "### H2", " ## indented": " ### indented", "##": "###",
            "---": "***", " --- ": "***", MARKER: "\\" + MARKER, " " + MARKER + " ": "\\" + MARKER,
            "### kept": "### kept", "- item": "- item", "a --- b": "a --- b", "#hashtag": "#hashtag",
        }
        for line, expected in cases.items():
            with self.subTest(line=line):
                self.assertEqual(neutralize(line), expected)
        body = format_posting("Intro\n   ##   Deep\n\t---\n" + MARKER + "  \n")
        self.assertEqual(body, "Intro\n ### Deep\n***\n\\" + MARKER)

    def test_whitespace_collapses_and_exotic_breaks_split(self):
        self.assertEqual(format_posting("\n\na  b\t c   \n\n\n\nd\u2028## e\n"), "a b c\n\nd\n### e")

    def test_head_lines(self):
        places = [{"label": " Toronto,  Canada ", "country": "CA"}, {"label": "Remote - Brazil"}]
        self.assertEqual(head_lines(places, "Remote"), ["Location: Toronto, Canada; Remote - Brazil", "Workplace: Remote"])
        self.assertEqual(head_lines([], "—"), [])
        self.assertEqual(head_lines(None, None), [])

    def test_evidence_must_be_verbatim(self):
        body = "Location: Toronto, Canada; Remote - Brazil\n\nRemote,\nanywhere in Canada."
        self.assertTrue(evidence_ok("—", body))
        self.assertTrue(evidence_ok("Remote, anywhere  in Canada.", body))
        self.assertTrue(evidence_ok("Location: Toronto, Canada; Remote - Brazil", body))
        self.assertFalse(evidence_ok("Location: Toronto, Canada, Remote - Brazil", body))
        self.assertFalse(evidence_ok("", body))


class WriteTests(StoreCase):
    def test_each_admitted_level_creates_and_updates_without_storing_level(self):
        for level in ("perfect_fit", "strong", "medium"):
            with self.subTest(level=level):
                row = live(level=level, url=URL + "/" + level)
                result = self.one(row)
                self.assertEqual(result["outcome"], "created")
                name = os.path.basename(result["path"])
                self.assertNotIn("\nlevel:", self.text(name))
                row["title"] = "New title"
                self.assertEqual(self.one(row)["outcome"], "updated")
                self.assertIn('title: "New title"', self.text(name))
                self.assertNotIn("\nlevel:", self.text(name))

    def test_rejected_levels_skip_create_refresh_reopen_and_url_changes(self):
        closed = EXISTING + "- 2026-11-20 · posting dead: http 404 — job-scout\n"
        for level in ("low", "insufficient_info"):
            with self.subTest(level=level):
                self.put("a.md", EXISTING)
                for row, refresh in ((live(url=OTHER_URL, level=level), False),
                                     (live(level=level), False), (live(level=level), True)):
                    self.assertEqual(self.one(row, refresh=refresh)["outcome"], "skipped")
                    self.assertEqual(self.names(), ["a.md"])
                    self.assertEqual(self.text("a.md"), EXISTING)
                self.put("a.md", closed)
                folded = live(url=OTHER_URL, folded_from=URL, level=level)
                self.assertEqual(self.one(folded, refresh=True)["outcome"], "skipped")
                self.assertEqual(self.text("a.md"), closed)
                self.assertEqual(self.names(), ["a.md"])

    def test_rejected_scores_need_no_body_and_do_not_block_admitted_rows(self):
        rows = [{"url": URL + "/" + level, "status": "live", "eligibility": "unknown", "level": level}
                for level in ("low", "insufficient_info")]
        result = self.run_rows([rows[0], live(), rows[1]])
        self.assertEqual([row["outcome"] for row in result["rows"]], ["skipped", "created", "skipped"])
        self.assertEqual(len(self.names()), 1)
        self.assertIn('url: "' + URL + '"', self.text(self.names()[0]))

    def test_new_dossier(self):
        result = self.one(live(places=[{"label": "Canada"}], workplace_type="Remote", salary="CAD 100k – 120k"))
        name = "2026-12-06-acme-corp--software-engineer.md"
        self.assertEqual(result, {"url": URL, "outcome": "created", "path": "scout/jobs/" + name, "equivalent_of": []})
        self.assertEqual(self.names(), [name])
        self.assertEqual(self.text(name), """---
company: "Acme Corp"
title: "Software Engineer"
url: "https://example.com/jobs/123"
status: new
first_seen: 2026-12-06
last_seen: 2026-12-06
channel: ats
source: example-boards
eligibility: confirmed
eligibility_evidence: "Remote, anywhere in Canada."
salary: "CAD 100k – 120k"
---

# Acme Corp — Software Engineer

## Posting

Location: Canada
Workplace: Remote

Acme Corp builds synthetic fixtures.

### What you will do

- Ship features.

Remote, anywhere in Canada.

<!-- scout never writes below this line -->
""")
        self.assertEqual(validate(self.text(name)), [])

    def test_url_is_normalized_and_posting_file_is_read(self):
        path = os.path.join(self.root, "0001.txt")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(POSTING)
        row = live(url="HTTPS://Example.com/jobs/123/?utm_source=x", posting_file=path)
        del row["posting"]
        result = self.one(row)
        self.assertEqual((result["url"], result["outcome"]), (URL, "created"))
        self.assertIn('url: "{0}"'.format(URL), self.text(self.names()[0]))
        self.assertIn("Ship features.", self.text(self.names()[0]))

    def test_same_url_refound_rewrites_in_place(self):
        self.put("2026-11-01-old-name.md", EXISTING)
        result = self.one(live(title="Software Engineer II"))
        self.assertEqual(result["outcome"], "updated")
        self.assertEqual(result["path"], "scout/jobs/2026-11-01-old-name.md")
        self.assertFalse(result["reopened"])
        self.assertEqual(self.names(), ["2026-11-01-old-name.md"])
        text = self.text("2026-11-01-old-name.md")
        for line in ("status: applied", "first_seen: 2026-11-01", "last_seen: 2026-12-06",
                     'title: "Software Engineer II"', "eligibility: confirmed", "Ship features."):
            self.assertIn(line, text)
        self.assertNotIn("Old body.", text)
        self.assertTrue(text.endswith(TAIL))

    def test_filename_collision_with_other_url_takes_suffix(self):
        base = "2026-12-06-acme-corp--software-engineer"
        self.assertEqual(self.one(live())["path"], "scout/jobs/" + base + ".md")
        second = self.one(live(url=OTHER_URL))
        self.assertEqual(second["path"], "scout/jobs/" + base + "-2.md")
        self.assertEqual(second["equivalent_of"], ["scout/jobs/" + base + ".md"])
        third = self.one(live(url="https://example.com/jobs/789"))
        self.assertEqual(third["path"], "scout/jobs/" + base + "-3.md")
        self.assertEqual(self.names(), [base + "-2.md", base + "-3.md", base + ".md"])

    def test_equivalent_ignores_other_titles(self):
        self.one(live())
        self.assertEqual(self.one(live(url=OTHER_URL, title="Data Engineer"))["equivalent_of"], [])

    def test_dead_row_appends_one_closure(self):
        self.put("a.md", EXISTING)
        self.assertEqual(self.one(dead()), {"url": URL, "outcome": "closed", "path": "scout/jobs/a.md"})
        closure = "- 2026-12-06 · posting dead: This job is no longer available — job-search\n"
        self.assertEqual(self.text("a.md"), EXISTING.replace(
            "— job-apply\n", "— job-apply\n" + closure))
        self.assertEqual(self.one(dead()), {"url": URL, "outcome": "skipped", "reason": "already closed"})
        self.assertEqual(self.text("a.md").count("posting dead"), 1)

    def test_dead_row_with_blank_cells_and_no_log(self):
        self.put("a.md", EXISTING[:EXISTING.index(MARKER)] + MARKER + "\n")
        self.assertEqual(self.one(dead(status_reason="—"))["outcome"], "closed")
        self.assertTrue(self.text("a.md").endswith(MARKER + "\n\n- 2026-12-06 · posting dead: not printed — job-search\n"))
        self.assertEqual(self.one(dead(url=OTHER_URL)), {"url": OTHER_URL, "outcome": "skipped", "reason": "no dossier"})

    def test_live_after_dead_reopens(self):
        closed = EXISTING.replace("— job-apply\n", "— job-apply\n- 2026-11-20 · posting dead: http 404 — job-prep\n")
        self.put("a.md", closed)
        result = self.one(live())
        self.assertEqual((result["outcome"], result["reopened"]), ("updated", True))
        self.assertIn("- 2026-11-20 · posting dead: http 404 — job-prep\n- 2026-12-06 · posting live again — job-search\n\n> an application record\n", self.text("a.md"))

    def test_unkept_live_row_reopens_without_rewriting(self):
        self.put("a.md", EXISTING + "- 2026-11-20 · posting dead: http 404 — job-scout\n")
        result = self.one({"url": URL, "status": "live", "eligibility": "unknown"})
        self.assertEqual(result, {"url": URL, "outcome": "touched", "path": "scout/jobs/a.md", "reopened": True})
        text = self.text("a.md")
        self.assertIn("Old body.", text)
        self.assertIn("last_seen: 2026-12-06", text)
        self.assertTrue(text.endswith("— job-scout\n- 2026-12-06 · posting live again — job-search\n"))

    def test_search_reopen_prevents_duplicate_across_rename(self):
        for writer in ("job-scout", "job-search"):
            with self.subTest(writer=writer):
                history = ("- 2026-11-20 · posting dead: gone — job-scout\n"
                           "- 2026-11-21 · posting live again — " + writer + "\n")
                self.put("a.md", EXISTING + history)
                self.assertFalse(self.one(live())["reopened"])
                self.assertTrue(self.text("a.md").endswith(history))

    def test_incompatible_rewrites_existing_and_creates_nothing(self):
        row = live(eligibility="incompatible")
        del row["level"]
        self.assertEqual(self.one(row), {"url": URL, "outcome": "skipped", "reason": "incompatible, no dossier"})
        self.assertEqual(self.names(), [])
        self.put("a.md", EXISTING)
        self.assertEqual(self.one(row)["outcome"], "updated")
        self.assertIn("eligibility: incompatible", self.text("a.md"))
        self.assertIn("status: applied", self.text("a.md"))

    def test_incomplete_stub_is_filled_and_flag_dropped(self):
        self.put("a.md", STUB)
        self.assertEqual(self.one(dead())["outcome"], "closed")
        self.assertIn("incomplete: true", self.text("a.md"))
        self.put("a.md", STUB)
        self.assertEqual(self.one(live())["outcome"], "updated")
        text = self.text("a.md")
        self.assertNotIn("incomplete", text)
        self.assertIn("## Posting", text)
        self.assertIn("status: applied\nfirst_seen: 2026-11-01\n", text)
        self.assertTrue(text.endswith(STUB[STUB.index(MARKER):]))

    def test_refresh_touch_bumps_last_seen_only(self):
        self.put("a.md", EXISTING)
        row = {"url": URL, "status": "live", "eligibility": "unknown"}
        self.assertEqual(self.one(row), {"url": URL, "outcome": "skipped", "reason": "not in persist set"})
        self.assertEqual(self.text("a.md"), EXISTING)
        result = self.one(row, refresh=True)
        self.assertEqual(result, {"url": URL, "outcome": "touched", "path": "scout/jobs/a.md", "reopened": False})
        self.assertEqual(self.text("a.md"), EXISTING.replace("last_seen: 2026-11-02", "last_seen: 2026-12-06"))

    def test_unkept_row_without_dossier_needs_no_body(self):
        result = self.one({"url": URL, "status": "live", "eligibility": "unknown"})
        self.assertEqual(result, {"url": URL, "outcome": "skipped", "reason": "not in persist set"})

    def test_fold_keeps_confirmed_application_and_delivery_under_original_url(self):
        self.put("a.md", EXISTING)
        application_history.run(dict(root=self.root, action="record", url=URL, applied="2026-11-03",
                                     upload="file", cv_version="v3", cv_sha256="a" * 64))
        result = self.one(live(url=OTHER_URL, folded_from=URL))
        self.assertEqual(result["outcome"], "stopped")
        self.assertIn("confirmed application", result["reason"])
        self.assertEqual(self.names(), ["a.md"])
        self.assertEqual(self.text("a.md"), EXISTING)
        sync = application_history.run(dict(root=self.root, action="sync"))
        self.assertEqual((sync["count"], sync["written"], sync["gaps"]), (1, False, []))
        recorded, = application_history.run(dict(root=self.root, action="lookup", url=URL))["matches"]
        self.assertEqual(recorded["cv_sha256"], "a" * 64)

    def test_fold_preserves_confirmed_log_even_after_status_changes(self):
        prior = EXISTING.replace("status: applied", "status: rejected").replace("via ats", "via ats · was dropped")
        self.put("a.md", prior)
        row = {"url": OTHER_URL, "folded_from": URL, "status": "live", "eligibility": "unknown"}
        for refresh in (False, True):
            with self.subTest(refresh=refresh):
                self.assertEqual(self.one(row, refresh=refresh)["outcome"], "stopped")
                self.assertEqual(self.text("a.md"), prior)

    def test_folded_url_moves_the_dossier_without_a_confirmed_log(self):
        log = "- 2026-11-03 · applied via ats — job-apply"
        tail = MARKER + "\n\n> " + log + "\n- 2026-11-04 · submit unconfirmed: ambiguous result — job-apply\n"
        self.put("a.md", UNSUBMITTED.replace("Old body.", log).replace(MARKER + "\n", tail))
        result = self.one(live(url=OTHER_URL, folded_from=URL))
        self.assertEqual((result["outcome"], result["path"]), ("updated", "scout/jobs/a.md"))
        self.assertNotIn("fold_pair", result)
        text = self.text("a.md")
        self.assertIn('url: "{0}"'.format(OTHER_URL), text)
        self.assertIn("status: new\nfirst_seen: 2026-11-01\n", text)
        self.assertTrue(text.endswith(tail))
        self.assertEqual(self.names(), ["a.md"])

    def test_folded_url_with_both_dossiers_names_the_pair(self):
        self.put("a.md", EXISTING)
        self.put("b.md", EXISTING.replace(URL, OTHER_URL))
        result = self.one(live(url=OTHER_URL, folded_from=URL))
        self.assertEqual((result["outcome"], result["path"]), ("updated", "scout/jobs/b.md"))
        self.assertEqual(result["fold_pair"], "scout/jobs/a.md")
        self.assertEqual(result["equivalent_of"], [])
        self.assertEqual(self.text("a.md"), EXISTING)

    def test_fold_onto_the_same_normalized_url_is_no_fold(self):
        result = self.one(live(folded_from=URL + "/?utm_source=x"))
        self.assertEqual(result["outcome"], "created")
        self.assertEqual(self.sleeps, [])

    def test_folded_refresh_row_out_of_the_set_moves_the_url_and_keeps_the_body(self):
        self.put("a.md", UNSUBMITTED)
        result = self.one({"url": OTHER_URL, "folded_from": URL, "status": "live", "eligibility": "unknown"}, refresh=True)
        self.assertEqual((result["outcome"], result["path"]), ("touched", "scout/jobs/a.md"))
        moved = UNSUBMITTED.replace(URL, OTHER_URL).replace("last_seen: 2026-11-02", "last_seen: 2026-12-06")
        self.assertEqual(self.text("a.md"), moved)
        self.assertEqual(validate(self.text("a.md")), [])

    def test_folded_unkept_row_that_reopens_moves_the_url(self):
        closed = UNSUBMITTED + "- 2026-11-04 · posting dead: gone — job-scout\n"
        self.put("a.md", closed)
        result = self.one({"url": OTHER_URL, "folded_from": URL, "status": "live", "eligibility": "unknown"})
        self.assertEqual((result["outcome"], result["reopened"]), ("touched", True))
        self.assertIn('url: "{0}"'.format(OTHER_URL), self.text("a.md"))
        self.assertNotIn(URL, self.text("a.md"))

    def test_folded_unkept_row_in_an_ordinary_search_moves_only_the_url(self):
        self.put("a.md", UNSUBMITTED)
        result = self.one({"url": OTHER_URL, "folded_from": URL, "status": "live", "eligibility": "unknown"})
        self.assertEqual(result, {"url": OTHER_URL, "outcome": "touched", "path": "scout/jobs/a.md", "reopened": False})
        self.assertEqual(self.text("a.md"), UNSUBMITTED.replace(URL, OTHER_URL))
        self.assertEqual(validate(self.text("a.md")), [])

    def test_folded_unkept_row_with_both_dossiers_in_an_ordinary_search_is_skipped(self):
        self.put("a.md", EXISTING)
        self.put("b.md", EXISTING.replace(URL, OTHER_URL))
        result = self.one({"url": OTHER_URL, "folded_from": URL, "status": "live", "eligibility": "unknown"})
        self.assertEqual(result, {"url": OTHER_URL, "outcome": "skipped", "reason": "not in persist set"})
        self.assertEqual(self.text("a.md"), EXISTING)

    def test_folded_unkept_row_with_both_dossiers_touches_only_the_landed_one(self):
        self.put("a.md", EXISTING)
        self.put("b.md", EXISTING.replace(URL, OTHER_URL))
        result = self.one({"url": OTHER_URL, "folded_from": URL, "status": "live", "eligibility": "unknown"}, refresh=True)
        self.assertEqual((result["outcome"], result["path"]), ("touched", "scout/jobs/b.md"))
        self.assertEqual(self.text("a.md"), EXISTING)
        self.assertIn('url: "{0}"'.format(OTHER_URL), self.text("b.md"))

    def test_posting_file_path_with_nul_stops_only_that_row(self):
        bad = live(posting_file="/tmp/x\x00y")
        del bad["posting"]
        result = self.run_rows([bad, live(url=OTHER_URL, title="Data Engineer")])
        self.assertEqual(result["rows"][0]["outcome"], "stopped")
        self.assertTrue(result["rows"][0]["reason"].startswith("posting_file: unreadable"))
        self.assertEqual(result["rows"][1]["outcome"], "created")
        self.assertEqual([name for name in os.listdir(self.jobs) if name.endswith(".lock")], [])

    def test_held_lock_stops_the_row(self):
        lock = os.path.join(self.jobs, lock_name(URL))
        os.makedirs(lock)
        with open(os.path.join(lock, "owner"), "w", encoding="utf-8") as handle:
            handle.write("someone-else")
        result = self.run_rows([live(), live(url=OTHER_URL, title="Data Engineer")])
        self.assertEqual(result["rows"][0], {"url": URL, "outcome": "stopped", "reason": "lock held: scout/jobs/" + lock_name(URL)})
        self.assertEqual(result["rows"][1]["outcome"], "created")
        self.assertEqual(len(self.sleeps), LOCK_RETRIES)
        with open(os.path.join(lock, "owner"), encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "someone-else")
        self.assertEqual(self.names(), ["2026-12-06-acme-corp--data-engineer.md", lock_name(URL)])

    def test_stale_lock_is_reclaimed_once(self):
        lock = os.path.join(self.jobs, lock_name(URL))
        os.makedirs(lock)
        old = os.path.getmtime(lock) - persist_dossiers.LOCK_FRESH_SECONDS - 60
        os.utime(lock, (old, old))
        self.assertEqual(self.one(live())["outcome"], "created")
        self.assertEqual(self.sleeps, [])
        self.assertEqual(self.names(), ["2026-12-06-acme-corp--software-engineer.md"])

    def test_validation_failure_leaves_nothing_behind(self):
        result = self.one(live(posting=POSTING + "\nWe hire through… Show more\n"))
        self.assertEqual(result["outcome"], "stopped")
        self.assertIn("validation: posting: ends clipped", result["reason"])
        self.assertEqual(self.names(), [])
        self.put("a.md", EXISTING)
        self.assertEqual(self.one(live(posting=POSTING + "\nShow more\n"))["outcome"], "stopped")
        self.assertEqual(self.text("a.md"), EXISTING)
        self.assertEqual(self.names(), ["a.md"])

    def test_non_verbatim_evidence_stops_only_that_row(self):
        composed = live(eligibility_evidence="Remote, anywhere in Canada, Brazil")
        result = self.run_rows([composed, live(url=OTHER_URL, eligibility_evidence="—")])
        self.assertEqual(result["rows"][0], {"url": URL, "outcome": "stopped", "reason": "eligibility_evidence: not verbatim in the posting"})
        self.assertEqual(result["rows"][1]["outcome"], "created")
        self.assertIn("eligibility_evidence: —\n", self.text(self.names()[0]))
        self.assertEqual(len(self.names()), 1)

    def test_row_level_field_errors_stop_only_that_row(self):
        cases = (
            (live(channel="—"), "channel: not in ats|direct_email|dm_request|founder"),
            (live(source="two words"), "source: not one pack id"),
            (live(company=" "), "company: missing"),
            (live(posting=" \n"), "posting: missing"),
            (live(eligibility="maybe"), "eligibility: not in confirmed|incompatible|unknown"),
            (live(posting_file="relative.txt", posting=None), "posting_file: not an absolute path"),
        )
        for row, reason in cases:
            row = {key: value for key, value in row.items() if value is not None}
            with self.subTest(reason=reason):
                self.assertEqual(self.one(row), {"url": URL, "outcome": "stopped", "reason": reason})
        missing = {key: value for key, value in live(posting_file="/no/such/posting.txt").items() if key != "posting"}
        self.assertTrue(self.one(missing)["reason"].startswith("posting_file: unreadable: "))
        self.assertEqual(self.names(), [])

    def test_twin_dossiers_stop(self):
        self.put("a.md", EXISTING)
        self.put("b.md", EXISTING.replace(URL, URL + "/?utm_source=x"))
        result = self.one(live())
        self.assertEqual(result["reason"], "multiple dossiers for this url: scout/jobs/a.md, scout/jobs/b.md")
        self.assertEqual(self.text("a.md"), EXISTING)

    def test_unreadable_url_in_store_stops(self):
        self.put("a.md", EXISTING.replace('url: "https://example.com/jobs/123"\n', ""))
        result = self.one(live(url=OTHER_URL))
        self.assertEqual(result, {"url": OTHER_URL, "outcome": "stopped", "reason": "scout/jobs/a.md: url will not read or normalize"})
        self.assertEqual(self.names(), ["a.md"])

    def test_unparseable_file_is_a_gap_and_blocks_nothing(self):
        self.put("notes.md", "not a dossier\n")
        self.put("b.md", EXISTING.replace(URL, OTHER_URL).replace("status: applied", "status: applied\nstatus: new"))
        result = self.run_rows([live()])
        self.assertEqual(result["rows"][0]["outcome"], "created")
        self.assertEqual(result["rows"][0]["equivalent_of"], ["scout/jobs/b.md"])
        self.assertEqual(result["gaps"], [
            {"path": "scout/jobs/b.md", "reason": "frontmatter: duplicate key status"},
            {"path": "scout/jobs/notes.md", "reason": "frontmatter: no --- on line 1"},
        ])

    def test_existing_dossier_without_one_marker_stops(self):
        broken = EXISTING.replace(MARKER, MARKER + " ")
        self.put("a.md", broken)
        for row in (live(), dead()):
            result = self.one(row)
            self.assertEqual(result, {"url": URL, "outcome": "stopped", "reason": "scout/jobs/a.md: marker: expected once, found 0"})
        self.assertEqual(self.text("a.md"), broken)

    def test_existing_dossier_with_bom_and_crlf_keeps_its_tail(self):
        self.put("a.md", "\ufeff" + EXISTING.replace("\n", "\r\n"))
        self.assertEqual(self.one(live())["outcome"], "updated")
        self.assertTrue(self.text("a.md").endswith(TAIL.replace("\n", "\r\n")))


class PayloadTests(StoreCase):
    def test_root_must_contain_scout_jobs(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        os.symlink(outside.name, os.path.join(self.root, "scout"))
        code, result = persist_payload({"root": self.root, "rows": [live()]}, TODAY)
        self.assertEqual((code, result), (1, {"persist_error": "scout/jobs resolves outside Profile root"}))
        self.assertEqual(os.listdir(outside.name), [])

    def test_fold_cannot_overwrite_a_rejected_match_in_the_same_batch(self):
        self.put("a.md", EXISTING)
        folded = live(url=OTHER_URL, folded_from=URL + "/?utm_source=x")
        for level in ("low", "insufficient_info"):
            rejected = live(level=level)
            for rows in ([rejected, folded], [folded, rejected]):
                with self.subTest(level=level, first=rows[0]["url"]):
                    result = persist_payload({"root": self.root, "rows": rows}, TODAY)
                    self.assertEqual(result, (1, {"persist_error": "more than one row for: " + URL}))
                    self.assertEqual(self.names(), ["a.md"])
                    self.assertEqual(self.text("a.md"), EXISTING)

    def test_bad_shapes(self):
        cases = (
            ([], "stdin must be an object"),
            ({"root": "relative", "rows": []}, "root must be an absolute path to an existing directory"),
            ({"root": self.root, "rows": {}}, "rows must be an array"),
            ({"root": self.root, "rows": [], "today": TODAY}, "unsupported input keys: today"),
            ({"root": self.root, "rows": [], "refresh": "yes"}, "refresh must be true or false"),
            ({"root": self.root, "rows": [1]}, "rows[0]: must be an object"),
            ({"root": self.root, "rows": [live(score=9)]}, "rows[0]: unsupported keys: score"),
            ({"root": self.root, "rows": [live(status="uncertain")]}, "rows[0]: status must be live or dead"),
            ({"root": self.root, "rows": [live(kept=True)]}, "rows[0]: unsupported keys: kept"),
            ({"root": self.root, "rows": [live(), live(url=OTHER_URL, level="high")]}, "rows[1]: invalid match level"),
            ({"root": self.root, "rows": [live(level=None)]}, "rows[0]: invalid match level"),
            ({"root": self.root, "rows": [dead(level="low")]}, "rows[0]: dead or incompatible rows cannot have a match level"),
            ({"root": self.root, "rows": [live(eligibility="incompatible")]}, "rows[0]: dead or incompatible rows cannot have a match level"),
            ({"root": self.root, "rows": [live(salary=5)]}, "rows[0]: salary must be a string"),
            ({"root": self.root, "rows": [live(posting_file="/x")]}, "rows[0]: give posting or posting_file, not both"),
            ({"root": self.root, "rows": [live(places=["Canada"])]},
             "rows[0]: places must be an array of objects with a string label"),
            ({"root": self.root, "rows": [live(), live(url=URL + "#apply")]}, "more than one row for: " + URL),
        )
        for payload, message in cases:
            with self.subTest(message=message):
                self.assertEqual(persist_payload(payload, TODAY), (1, {"persist_error": message}))
        code, result = persist_payload({"root": self.root, "rows": [live(url="ftp://example.com/x")]}, TODAY)
        self.assertEqual(code, 1)
        self.assertTrue(str(result["persist_error"]).startswith("rows[0]: url: not an http(s) url"))
        self.assertEqual(self.names(), [])

    def test_cli_round_trip(self):
        script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "persist_dossiers.py")
        payload = json.dumps({"root": self.root, "rows": [live()]})
        for outcome in ("created", "updated"):
            done = subprocess.run([sys.executable, script], input=payload, capture_output=True, text=True, cwd=self.root)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(json.loads(done.stdout)["rows"][0]["outcome"], outcome)
        self.assertEqual(len(self.names()), 1)
        self.assertEqual(validate(self.text(self.names()[0])), [])
        bad = subprocess.run([sys.executable, script], input="{", capture_output=True, text=True, cwd=self.root)
        self.assertEqual(bad.returncode, 1)
        self.assertIn("invalid JSON", json.loads(bad.stdout)["persist_error"])


if __name__ == "__main__":
    unittest.main()
