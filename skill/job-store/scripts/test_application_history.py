import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import application_history as history

URL = "https://jobs.lever.co/office/abc"
APPLIED = "2026-01-01"
LOG = "- 2026-01-01 · applied via ats — job-apply"


def event(day, name, applied=None):
    binding = f" · applied:{applied}" if applied else ""
    return f"- {day} · {name} via email · account:one · thread:thread{binding} — job-inbox"


class HistoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "profile"
        self.root.mkdir()
        self.path = self.root / "scout" / history.HISTORY

    def call(self, action, **fields):
        return history.run(dict(root=str(self.root), action=action, **fields))

    def job(self, name="job", url=URL, company="A Co", log=LOG, root=None):
        folder = (root or self.root) / "scout" / "jobs"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / (name + ".md")
        path.write_text(f"""---
company: "{company}"
title: "Engineer"
url: "{url}"
status: applied
first_seen: 2025-12-20
last_seen: 2026-01-01
channel: direct_email
source: boards
eligibility: confirmed
---

## Posting

- 2025-12-31 · applied via ats — job-apply
{history.MARKER}

> - 2026-01-02 · applied via ats — job-apply
{log}
""", encoding="utf-8")
        return path

    def test_cli_read_only_and_invalid_inputs(self):
        for url, code in [(URL, 0), ("file:///bad", 1)]:
            result = subprocess.run([sys.executable, history.__file__], text=True, capture_output=True,
                                    input=json.dumps(dict(root=str(self.root), action="lookup", url=url)))
            self.assertEqual(result.returncode, code, result.stderr)
            self.assertIn("history_error" if code else "matches", json.loads(result.stdout))
        self.call("sync", dry_run=True)
        self.call("report")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_unsynced_duplicate_survives_cleanup(self):
        job = self.job(url=URL + "/apply?utm_source=test")
        submitted = self.call("lookup", url=URL)["matches"]
        self.assertEqual(len(submitted), 1)
        self.assertEqual(submitted[0]["channel"], "ats")
        self.assertEqual(submitted[0]["cv_version"], "unknown")
        self.assertFalse(self.call("sync", dry_run=True)["written"])
        self.assertFalse(self.path.exists())
        self.assertTrue(self.call("sync")["written"])
        self.assertFalse(self.call("sync")["written"])
        job.unlink()
        self.assertEqual(self.call("lookup", url=URL)["matches"], submitted)
        sibling = self.call("lookup", url=URL + "2", company="A-Co", title="Engineer")
        self.assertEqual(sibling["siblings"], submitted)
        self.assertFalse(sibling["first_employer"])
        self.assertFalse(self.call("sync")["written"])
        self.assertNotIn("Posting", self.path.read_text())

    def test_archive_read_only_and_idempotent(self):
        other = self.root.parent / "archive"
        file = self.job(root=other)
        original = file.read_bytes()
        self.assertEqual(self.call("sync", archive=str(other), dry_run=True)["count"], 1)
        self.assertFalse(self.path.exists())
        self.assertTrue(self.call("sync", archive=str(other))["written"])
        self.job()
        self.assertFalse(self.call("sync", archive=str(other))["written"])
        self.assertEqual(file.read_bytes(), original)
        self.assertEqual(list((other / "scout").iterdir()), [other / "scout" / "jobs"])

    def test_bind_active_events_after_loading_archive_regardless_of_log_order(self):
        archive = self.root.parent / "archive"
        self.job(root=archive)
        matched = event("2026-01-10", "human_invite", APPLIED)
        ambiguous = event("2026-01-10", "human_invite").replace("thread:thread", "thread:other")
        for pending in ([matched, ambiguous], [ambiguous, matched]):
            self.job(log="\n".join([LOG.replace(APPLIED, "2026-01-03"), *pending]))
            preview = self.call("sync", archive=str(archive), dry_run=True)
            self.assertEqual(preview["count"], 2)
            self.assertEqual(len(preview["gaps"]), 1)
            self.assertIn("no unique submission", preview["gaps"][0]["reason"])
        self.job(log=LOG.replace(APPLIED, "2026-01-03") + "\n" + matched)
        self.assertFalse(self.call("sync", archive=str(archive))["gaps"])
        first, second = self.call("lookup", url=URL)["matches"]
        self.assertEqual(first["events"], {"human_invite": "2026-01-10"})
        self.assertEqual(second["events"], {})

    def test_recent_trash_preserves_confirmed_submission_without_live_dossier(self):
        path = self.job()
        trash = path.parent / ".trash"
        trash.mkdir()
        path.rename(trash / path.name)
        self.assertEqual(self.call("sync")["count"], 1)
        self.assertEqual(self.call("lookup", url=URL)["matches"][0]["applied"], APPLIED)
        with self.assertRaisesRegex(ValueError, "applied log"):
            self.call("record", url=URL, applied=APPLIED)

    def test_archived_legacy_posting_and_trash_are_imported_only_once(self):
        archive = self.root.parent / "archive"
        path = self.job(root=archive)
        legacy = path.read_text().replace("source: boards", "score: 8\nbucket: hot").replace("## Posting", "## Verdict")
        path.write_text(legacy)
        trash = path.parent / ".trash"
        trash.mkdir()
        (trash / "copy.md").write_text(legacy)
        (trash / "other.md").write_text(legacy.replace(URL, URL + "2"))
        result = self.call("sync", archive=str(archive))
        self.assertEqual(result["count"], 2)
        self.assertFalse(result["gaps"])
        self.assertEqual(self.call("lookup", url=URL)["matches"][0]["source"], "unknown")

    def test_no_status_or_pending_inference(self):
        self.job(log="- 2026-01-01 · submit unconfirmed: ambiguous result — job-apply")
        result = self.call("sync")
        self.assertTrue(result["gaps"])
        self.assertEqual(result["count"], 0)
        with self.assertRaisesRegex(ValueError, "confirmed"):
            self.call("record", url=URL, applied=APPLIED)
        self.assertFalse(self.path.exists())

    def test_separate_outcomes_and_maturity_boundaries(self):
        log = [LOG, event("2025-12-25", "human_invite"), event("2026-01-02", "interview"),
               event("2026-01-03", "assessment"), event("2026-01-30", "human_invite"),
               event("2026-01-29", "human_invite"), event("2026-01-30", "booked"),
               event("2026-02-12", "completed"), event("2026-02-13", "rejected")]
        self.job(log="\n".join(log))
        early = self.call("report", as_of="2026-01-28")["windows"]["28"]
        self.assertEqual(early["immature"], 1)
        self.assertIsNone(early["all"]["human_invite_rate"])
        self.assertIsNone(early["all"]["human_invite_wilson95"])
        mature = self.call("report", as_of="2026-02-12")["windows"]
        self.assertEqual(mature["28"]["all"]["human_invite_rate"], 1)
        low, high = mature["28"]["all"]["human_invite_wilson95"]
        self.assertAlmostEqual(low, 0.20655, places=5)
        self.assertEqual(high, 1)
        self.assertEqual(mature["28"]["all"]["booked"], 0)
        for name in ("assessment", "human_invite", "legacy_interview", "booked", "completed"):
            self.assertEqual(mature["42"]["all"][name], 1, name)
        self.assertEqual(mature["42"]["all"]["rejected"], 0)

    def test_legacy_interview_and_assessment_are_not_invitations(self):
        self.job(log="\n".join([LOG, event("2026-01-02", "interview"), event("2026-01-03", "assessment")]))
        counts = self.call("report", as_of="2026-01-29")["windows"]["28"]["all"]
        self.assertEqual(counts["assessment"], 1)
        self.assertEqual(counts["legacy_interview"], 1)
        self.assertEqual(counts["human_invite"], 0)
        self.assertEqual(counts["unresolved_legacy"], 1)
        self.assertIsNone(counts["human_invite_rate"])
        self.assertIsNone(counts["human_invite_wilson95"])

    def test_late_import_cannot_count_one_invitation_on_two_attempts(self):
        path = self.job(log=LOG + "\n" + event("2026-01-10", "human_invite"))
        self.call("sync")
        with path.open("a", encoding="utf-8") as stream:
            stream.write("- 2026-01-03 · applied via ats · was rejected — job-apply\n")
        self.call("sync")
        self.assertFalse(self.call("sync")["written"])
        first, second = self.call("lookup", url=URL)["matches"]
        self.assertEqual(first["events"], {"human_invite": "2026-01-10"})
        self.assertEqual(second["events"], {})
        self.assertEqual(self.call("report", as_of="2026-04-20")["windows"]["42"]["all"]["human_invite"], 1)

    def test_manual_outcome_needs_submission_and_keeps_earliest_date(self):
        job = self.job()
        self.call("sync")
        job.unlink()
        args = dict(url=URL, applied=APPLIED, outcome="completed")
        with self.assertRaises(ValueError):
            self.call("outcome", date="2025-12-31", **args)
        self.call("outcome", date="2026-01-10", **args)
        self.call("outcome", date="2026-01-05", **args)
        replay = self.call("outcome", date="2026-01-11", **args)
        self.assertFalse(replay["written"])
        self.assertEqual(replay["application"]["events"], {"completed": "2026-01-05"})

    def test_first_employer_split_preserves_assignment_across_fallback(self):
        args = dict(company="A CO", title="Engineer", experiment="pilot")
        lookup = self.call("lookup", url=URL, **args)
        self.assertTrue(lookup["first_employer"])
        arm = lookup["arm"]
        self.assertEqual(self.call("lookup", url=URL+"2", company="A-Co", experiment="pilot")["arm"], arm)
        self.job()
        self.job(name="two", url=URL + "2", company="A-Co", log=LOG.replace(APPLIED, "2026-01-03"))
        other = self.call("lookup", url=URL + "2", company="A-Co", experiment="pilot")
        self.assertFalse(other["first_employer"])
        self.assertEqual(other["arm"], "none")
        delivered = "base" if arm == "v3" else "v3"
        record = dict(experiment="pilot", arm=arm, role_family="engineering", upload="file",
                      cv_sha256="a" * 64, cv_version=delivered, guidance="fallback",
                      fallback="unavailable", referral="no", outreach="no")
        self.call("record", url=URL, applied=APPLIED, **record)
        self.call("record", url=URL + "2", applied="2026-01-03", **record)
        self.assertFalse(self.call("record", url=URL, applied=APPLIED, **record)["written"])
        result = self.call("report", as_of="2026-02-28")["windows"]["42"]
        self.assertEqual(result["first_eligible"]["n"], 1)
        self.assertEqual(result["by_cv"][delivered]["n"], 2)
        cohort, = result["experiments"]
        self.assertEqual((cohort["n"], cohort["delivered_as_assigned"], cohort["arm"]), (1, 0, arm))
        self.assertEqual((cohort["channel"], cohort["source"], cohort["role_family"]),
                         ("ats", "boards", "engineering"))
        with self.assertRaisesRegex(ValueError, "conflicting"):
            self.call("record", url=URL, applied=APPLIED, cv_sha256="b" * 64)

    def select(self, **changes):
        params = dict(company="A Co", url=URL, title="Senior Front-end Engineer",
                      channel="ats", eligibility="confirmed", positions=["frontend-engineer"],
                      job_board=True, accepts_file=True, cv_experiment="pilot",
                      cv_experiment_cold_job_boards=True)
        return self.call("select", **dict(params, **changes))

    def test_board_default_requires_opt_in_and_explicit_job_board(self):
        selected = self.select()
        self.assertEqual(selected, dict(gaps=[], arm=history.assignment("A Co", "pilot"), reason=None,
                                        referral="no", outreach="no", role_family="frontend-engineer"))
        self.assertEqual({self.select(company="Example " + str(i))["arm"] for i in range(25)}, {"base", "v3"})
        for change in (dict(cv_experiment_cold_job_boards=False), dict(job_board=False),
                       dict(channel="direct_email"), dict(cv_experiment=None), dict(adapt_per_vacancy=False)):
            with self.subTest(change=change):
                result = self.select(**change)
                self.assertEqual((result["arm"], result["outreach"], result["referral"]),
                                 ("none", "unknown", "unknown"))
        self.assertEqual(self.select(job_board=False, referral="no", outreach="no")["arm"], selected["arm"])
        self.assertFalse(self.path.exists())

    def test_assignment_stops_before_contamination(self):
        for change, reason in ((dict(eligibility="unknown"), "eligibility"),
                               (dict(title="Unlisted"), "role_family"),
                               (dict(company="—"), "unknown_employer"),
                               (dict(outreach="yes"), "outreach"),
                               (dict(referral="unknown"), "referral"),
                               (dict(accepts_file=False), "file_unconfirmed")):
            with self.subTest(change=change):
                result = self.select(**change)
                self.assertEqual((result["arm"], result["reason"]), ("none", reason))
        with self.assertRaises(ValueError):
            self.select(cv_experiment_cold_job_boards="false")
        self.job()
        self.assertEqual(self.select(company="Other")["reason"], "prior_submission")
        self.assertEqual(self.select(url=URL+"2")["reason"], "repeat_employer")
        self.job(name="invalid", url=URL+"3", log="")
        result = self.select(company="Other", url=URL+"4")
        self.assertTrue(result["gaps"])
        self.assertEqual((result["arm"], result["reason"]), ("none", "history_gap"))

    def test_first_assignment_survives_same_day_repeat_and_is_visible_before_maturity(self):
        choice = self.select(url=URL+"z")
        self.job(url=URL+"z")
        self.call("record", url=URL+"z", applied=APPLIED, experiment="pilot", arm=choice["arm"],
                  referral=choice["referral"], outreach=choice["outreach"], role_family=choice["role_family"],
                  upload="file", cv_version=choice["arm"], cv_sha256="a"*64)
        self.job(name="repeat", url=URL+"a")
        early = self.call("report", as_of=APPLIED)
        self.assertEqual(early["outcome_coverage"], "unverified")
        item, = early["experiment_progress"]
        self.assertEqual((item["assigned"], item["included"], item["delivered_as_assigned"]), (1, 1, 1))
        self.assertEqual((item["mature_28"], item["mature_42"]), (0, 0))
        self.assertFalse(early["windows"]["28"]["experiments"])
        late = self.call("report", as_of="2026-01-29")
        self.assertEqual(late["experiment_progress"][0]["mature_28"], 1)
        self.assertEqual(late["experiment_progress"][0]["mature_42"], 0)
        cohort, = late["windows"]["28"]["experiments"]
        self.assertEqual((cohort["n"], cohort["arm"]), (1, choice["arm"]))

    def test_two_prepared_assignments_keep_first_recorded_on_same_day(self):
        plans = [(URL + suffix, self.select(url=URL + suffix, title=title))
                 for suffix, title in (("z", "Junior Frontend Engineer"), ("a", "Senior Frontend Engineer"))]
        for index, (url, choice) in enumerate(plans):
            self.job(name=str(index), url=url)
            self.call("record", url=url, applied=APPLIED, experiment="pilot", arm=choice["arm"],
                      referral="no", outreach="no", role_family=choice["role_family"],
                      upload="file", cv_version=choice["arm"], cv_sha256="a" * 64)
        self.call("outcome", url=plans[0][0], applied=APPLIED, outcome="human_invite", date="2026-01-07")
        self.assertFalse(self.call("sync")["written"])
        report = self.call("report", as_of="2026-02-12")
        cohort, = report["windows"]["28"]["experiments"]
        self.assertEqual((cohort["n"], cohort["human_invite"]), (1, 1))
        self.assertEqual(report["experiment_progress"][0]["excluded"], {"repeat_or_unknown_employer": 1})

    def test_delivered_cohort_without_experiment_and_date_bound_events(self):
        log = [LOG, event("2026-01-02", "assessment"),
               "- 2026-01-03 · applied via ats · was rejected — job-apply",
               event("2026-01-10", "human_invite", applied="2026-01-03")]
        self.job(log="\n".join(log))
        self.call("record", url=URL, applied=APPLIED, role_family="backend", upload="file",
                  cv_sha256="d" * 64, cv_version="base", outreach="no", referral="no")
        report = self.call("report", as_of="2026-03-01")["windows"]["42"]
        self.assertEqual(report["all"]["human_invite"], 1)
        self.assertFalse(report["experiments"])
        cohort, = report["cohorts"]
        self.assertEqual((cohort["cv_version"], cohort["assessment"], cohort["human_invite"]), ("base", 1, 0))
        self.assertEqual(cohort["human_invite_rate"], 0)
        low, high = cohort["human_invite_wilson95"]
        self.assertEqual(low, 0)
        self.assertAlmostEqual(high, 0.79345, places=5)

    def test_invitation_for_first_attempt_survives_later_submission_on_same_url(self):
        arm = self.select()["arm"]
        self.job(log="\n".join([LOG, LOG.replace(APPLIED, "2026-01-03"),
                                event("2026-01-10", "human_invite", applied=APPLIED)]))
        saved = self.call("record", url=URL, applied=APPLIED, experiment="pilot", arm=arm,
                          role_family="frontend-engineer", outreach="no", referral="no",
                          upload="file", cv_version=arm, cv_sha256="a" * 64)
        self.assertEqual(saved["gaps"], [])
        self.assertFalse(self.call("sync")["written"])
        first, second = self.call("lookup", url=URL)["matches"]
        self.assertEqual(first["events"], {"human_invite": "2026-01-10"})
        self.assertEqual(second["events"], {})
        for window in self.call("report", as_of="2026-02-28")["windows"].values():
            self.assertEqual(window["all"]["human_invite"], 1)
            self.assertEqual(window["experiments"][0]["human_invite"], 1)

    def test_ambiguous_legacy_or_inconsistent_binding_keeps_both_attempts_without_credit(self):
        for when, applied in (("2026-01-10", None), ("2026-01-10", "2026-01-05"),
                              ("2026-01-02", "2026-01-03")):
            with self.subTest(applied=applied):
                self.job(log="\n".join([LOG, LOG.replace(APPLIED, "2026-01-03"),
                                        event(when, "human_invite", applied)]))
                result = self.call("lookup", url=URL)
                self.assertEqual(len(result["gaps"]), 1)
                self.assertEqual([r["events"] for r in result["matches"]], [{}, {}])

    def test_experiment_excludes_unconfirmed_and_referred(self):
        for i, (eligibility, referral) in enumerate([("unknown", "no"), ("confirmed", "yes"), ("confirmed", "unknown")]):
            company = "A " + str(i)
            url = URL + str(i)
            path = self.job(str(i), url, company)
            path.write_text(path.read_text(encoding="utf-8").replace("confirmed", eligibility), encoding="utf-8")
            self.call("record", url=url, applied=APPLIED, experiment="pilot", arm=history.assignment(company, "pilot"),
                      referral=referral, outreach="no", role_family="engineering")
        result = self.call("report", as_of="2026-02-28")
        self.assertFalse(result["windows"]["42"]["experiments"])
        self.assertEqual({key for row in result["experiment_progress"] for key in row["excluded"]},
                         {"eligibility", "referral_yes", "referral_unknown"})

    def test_verified_legacy_upload_retains_hash_without_experiment(self):
        self.job()
        fields = dict(url=URL, applied=APPLIED, upload="file", cv_version="unknown", cv_sha256="a" * 64)
        with self.assertRaises(ValueError):
            self.call("record", **fields, experiment="pilot", arm=history.assignment("A Co", "pilot"))
        self.call("record", **fields)
        row, = self.call("lookup", url=URL)["matches"]
        self.assertEqual((row["upload"], row["cv_version"], row["cv_sha256"]), ("file", "unknown", "a" * 64))
        self.assertEqual(row["arm"], "none")
        report = self.call("report", as_of="2026-02-12")
        self.assertFalse(report["experiment_progress"])
        self.assertEqual(report["windows"]["42"]["by_cv"]["unknown"]["n"], 1)

    def test_invalid_data_fails_closed(self):
        self.job()
        for args in [dict(upload="file", cv_version="v3", cv_sha256="abc"),
                     dict(upload="platform", cv_version="v3"), dict(dry_run="false"),
                     dict(upload="none", cv_sha256="a" * 64), dict(arm="base"),
                     dict(credentials="x"), dict(fallback="a\nb")]:
            with self.assertRaises(ValueError):
                self.call("record", url=URL, applied=APPLIED, **args)
            self.assertFalse(self.path.exists())
        self.path.write_text("corrupt")
        with self.assertRaises(ValueError):
            self.call("sync")
        self.assertEqual(self.path.read_text(), "corrupt")

    def test_symlink_and_commit_failure_leave_files_untouched(self):
        self.job()
        self.call("sync")
        before = self.path.read_bytes()
        with patch.object(history.os, "replace", side_effect=OSError("disk full")), self.assertRaises(OSError):
            self.call("record", url=URL, applied=APPLIED, cv_version="platform", upload="platform")
        self.assertEqual(before, self.path.read_bytes())
        self.assertFalse(list(self.path.parent.glob("*.lock")))
        outside = self.root.parent / "outside"
        self.path.rename(outside)
        try:
            self.path.symlink_to(outside)
        except OSError:
            self.skipTest("symlinks unavailable")
        with self.assertRaisesRegex(ValueError, "symlink"):
            self.call("sync")
        self.assertEqual(before, outside.read_bytes())
