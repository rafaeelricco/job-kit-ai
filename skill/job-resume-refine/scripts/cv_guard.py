#!/usr/bin/env python3
"""Check v3 duration claims, target identity and final artifact integrity.

stdin JSON actions (see flow-refine.md): target, summary or verify.
Pass the canonical posting URL, or the entire pasted ad, as target.
"""
import hashlib
import json
import re
import sys
from pathlib import Path


def target_id(target):
    if not isinstance(target, str) or not target.strip():
        raise ValueError("missing target")
    return hashlib.sha256(target.strip().encode("utf-8")).hexdigest()


# Only a career-wide clause can carry a year count. Reject ambiguous qualifiers
# rather than guessing how many of those years involved a particular technology.
DURATION = re.compile(
    r"\b(?:years?|yrs?|months?|mos|decades?)\b|\d\s*\+?\s*(?:yrs?|years?|months?|mos?)\b|\bsince\s+\d{4}", re.I
)
WORDS = "zero one two three four five six seven eight nine ten eleven twelve".split()
CAREER = re.compile(
    r"(?:(?:(?:front[ -]?end|back[ -]?end|full[ -]?stack|software|product|web|mobile) )?"
    r"(?:engineer|developer) with |"
    r"i(?:['’]ve| have) spent |i have |)"
    r"(?:more than |over )?(\d+|" + "|".join(WORDS) + r")\+? years "
    r"(?:building software products|of professional experience|of career experience)"
    r"(?:, starting in [\w -]+ and moving into [\w -]+)?[.!]",
    re.I,
)


def check_summary(summary, years):
    if not isinstance(summary, str):
        raise ValueError("expected visible summary text")
    text = " ".join(summary.split())
    if not DURATION.search(text):
        return
    match = CAREER.match(text)
    if not match or len(DURATION.findall(text)) != 1:
        raise ValueError("ambiguous duration; use a separate career sentence or omit tenure")
    token = match[1].lower()
    claimed = int(token) if token.isdigit() else WORDS.index(token)
    if type(years) is not int or not 0 < claimed <= years:
        raise ValueError("career duration exceeds verified years")


def tenure_status(required, scope, facts):
    """Compare a minimum only with an explicit, equally scoped count."""
    if type(required) is not int or required < 0 or not isinstance(scope, str) or not scope.strip():
        raise ValueError("invalid tenure requirement")
    if not isinstance(facts, dict):
        raise ValueError("expected scoped tenure facts")
    value = facts.get(scope)
    if value is None:
        return "unresolved"
    if type(value) is not int or value < 0:
        raise ValueError("expected confirmed whole years or null")
    return "supported" if value >= required else "confirmed_unmet"


def verify(directory, target):
    root = Path(directory)
    pdf, = root.glob("*_Resume.pdf")
    if pdf.is_symlink() or not pdf.is_file():
        raise ValueError("expected a local PDF file")
    report = (root / "match-report.md").read_text(encoding="utf-8")
    extraction = json.loads((root / "extraction-report.json").read_text(encoding="utf-8"))
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    fields = {}
    for line in report.splitlines():
        if line.startswith("## "):
            break
        key, sep, value = line.partition(": ")
        if sep and key in ("verdict", "target_sha256", "cv", "extraction", "guidance"):
            if key in fields:
                raise ValueError("duplicate report field")
            fields[key] = value
    if (fields.get("verdict") != "**PASS**" or fields.get("target_sha256") != target_id(target)
            or not re.fullmatch(r"consumed|inline|fallback · \S.*", fields.get("guidance", ""))
            or not fields.get("cv", "").startswith("v3 · headline ")
            or fields.get("extraction") != f"PASS · sha256 {digest} · report extraction-report.json"
            or extraction["verdict"] != "PASS" or extraction["pdf_sha256"] != digest
            or any(extraction["modes"][m]["verdict"] != "PASS" for m in ("default", "layout"))):
        raise ValueError("mismatched target, CV version, verdict or PDF hash")
    return {"pdf": str(pdf), "sha256": digest, "guidance": fields["guidance"].split(" · ", 1)[0]}


def run(data):
    if data["action"] == "target":
        digest = target_id(data["target"])
        return {"target_sha256": digest, "adhoc_slug": "adhoc-" + digest}
    if data["action"] == "summary":
        facts = data["years"]
        check_summary(data["summary"], facts.get("career"))
        return {"tenure": [tenure_status(r["minimum"], r["scope"], facts)
                           for r in data.get("requirements", [])]}
    if data["action"] == "verify":
        return verify(data["directory"], data["target"])
    raise ValueError("unknown action")


if __name__ == "__main__":
    try:
        print(json.dumps(run(json.load(sys.stdin))))
    except (AttributeError, ValueError, TypeError, OSError, KeyError) as error:
        print(json.dumps({"error": str(error)}))
        sys.exit(2)
