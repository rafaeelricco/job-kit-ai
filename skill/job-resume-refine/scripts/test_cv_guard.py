import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import cv_guard as guard


class GuardTests(unittest.TestCase):
    def test_duration_scope(self):
        years = {"career": 5, "full_time_engineering": 4}
        result = guard.run({"action": "summary", "years": years,
                            "summary": "Frontend engineer with more than five years building software products, "
                                       "starting in design and moving into engineering. I built a UI library.",
                            "requirements": [{"minimum": 5, "scope": s}
                                             for s in ("career", "full_time_engineering", "skill:Python")]})
        self.assertEqual(result["tenure"], ["supported", "confirmed_unmet", "unresolved"])
        guard.check_summary("I’ve spent more than five years building software products. I shipped a mobile app.", 5)
        guard.check_summary("Built a React interface.", None)
        guard.check_summary("Built the checkout at Mo.", None)
        guard.check_summary("5+ years building software products, starting in QA and moving into design.", 5)
        for wording in ("5+ years of experience building React and React Native applications.",
                        "Five years building software products in TypeScript.", "6+ years building software products.",
                        "5+ years building software products. Four years of React.", "Python since 2020.",
                        "5yrs in design.", "Five-year React specialist.", "5 years of full-time experience.",
                        "Full-time Python engineer with five years of professional experience.",
                        "React developer with five years building software products.",
                        "5 years building software products, starting in QA and moving into React for 6 months."):
            with self.subTest(wording=wording), self.assertRaises(ValueError):
                guard.check_summary(wording, 5)

    def test_pdf_belongs_to_target_and_version(self):
        url = "https://example.org/jobs/1"
        digest = hashlib.sha256(b"document").hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = root / "A_Resume.pdf"
            pdf.write_bytes(b"document")
            report = root / "match-report.md"
            body = ("verdict: **PASS**\ncv: v3 · headline base\nguidance: inline\n"
                    f"target_sha256: {guard.target_id(url)}\n"
                    f"extraction: PASS · sha256 {digest} · report extraction-report.json")
            report.write_text(body, encoding="utf-8")
            data = {"verdict": "PASS", "pdf_sha256": digest,
                    "modes": {mode: {"verdict": "PASS"} for mode in ("layout", "default")}}
            extraction = root / "extraction-report.json"
            extraction.write_text(json.dumps(data))
            self.assertEqual(guard.verify(tmp, url)["sha256"], digest)
            self.assertRaises(ValueError, guard.verify, tmp, url + "2")
            report.write_text(body.replace("inline", "fallback · worker unavailable"), encoding="utf-8")
            self.assertEqual(guard.verify(tmp, url)["guidance"], "fallback")
            for changed in (body.replace("v3", "v2"), body.replace("**PASS**", "**FAIL**"),
                            body.replace("inline", "fallback"), body.replace("inline", "unknown")):
                report.write_text(changed, encoding="utf-8")
                self.assertRaises(ValueError, guard.verify, tmp, url)
            report.write_text(body, encoding="utf-8")
            pdf.write_bytes(b"changed")
            self.assertRaises(ValueError, guard.verify, tmp, url)
            pdf.write_bytes(b"document")
            data["modes"]["layout"]["verdict"] = "FAIL"
            extraction.write_text(json.dumps(data))
            self.assertRaises(ValueError, guard.verify, tmp, url)
