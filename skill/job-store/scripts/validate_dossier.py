"""Validate a rendered dossier before commit.

Shape only: the eight frontmatter keys the reader requires plus the optional
gate keys, closed vocabularies for `status`, `channel`, and `eligibility`, ISO
days for `first_seen` and `last_seen`, an http(s) `url`, the ownership
marker on exactly one line, and a complete `## Posting` body above it unless
the dossier is flagged `incomplete: true`.

stdin: ``{"paths": ["<file>", ...]}``.
stdout: ``{"dossiers": [{"path": ..., "errors": [...]}]}`` in the same order, or
``{"validate_error": "..."}`` with exit 1.
"""

import json
import re
import sys
from typing import Dict, List, Tuple

from validate_extract import HTTP_URL, real_day

KEYS: Tuple[str, ...] = ("company", "title", "url", "status", "first_seen", "last_seen", "channel", "source")
OPTIONAL: Tuple[str, ...] = ("eligibility", "eligibility_evidence", "salary", "incomplete")
STATUS: Tuple[str, ...] = ("new", "applied", "rejected", "interview", "offer", "dropped")
CHANNEL: Tuple[str, ...] = ("ats", "direct_email", "dm_request", "founder")
ELIGIBILITY: Tuple[str, ...] = ("confirmed", "incompatible", "unknown")
MARKER = "<!-- scout never writes below this line -->"
POSTING = "## Posting"
LEGACY: Tuple[str, ...] = ("## Verdict", "## Posting facts", "## The role", "## Provenance", "## From the posting")
# A page expander left in the text: "… Show more" at the end, or the expander alone on
# the last line. A bare trailing ellipsis is ordinary prose and passes.
CLIPPED = re.compile(r"(?:(?:…|\.\.\.)\s*|^\s*)(?:read|show|see) more\s*$", re.IGNORECASE)


def frontmatter(lines: List[str]) -> Tuple[Dict[str, str], List[str]]:
    if not lines or lines[0] != "---":
        return {}, ["frontmatter: no --- on line 1"]
    if "---" not in lines[1:]:
        return {}, ["frontmatter: unterminated"]
    fields: Dict[str, str] = {}
    errors: List[str] = []
    for line in lines[1:lines.index("---", 1)]:
        if not line.strip():
            continue
        key, sep, value = line.partition(": ")  # first ": " only, as the reader
        if not sep:
            errors.append("frontmatter: not `key: value`: {0}".format(line))
            continue
        quoted = len(value) >= 2 and value[0] == value[-1] == '"'
        if key in fields:
            errors.append("frontmatter: duplicate key {0}".format(key))
        fields[key] = value[1:-1] if quoted else value
    return fields, errors


def validate(text: str) -> List[str]:
    lines = text.splitlines()
    fields, errors = frontmatter(lines)
    errors += ["missing {0}".format(key) for key in KEYS if key not in fields]
    errors += ["unknown key {0}".format(key) for key in fields if key not in KEYS + OPTIONAL]
    checks = (
        ("status", fields.get("status") in STATUS, "not in " + "|".join(STATUS)),
        ("channel", fields.get("channel") in CHANNEL, "not in " + "|".join(CHANNEL)),
        ("first_seen", real_day(fields.get("first_seen", "")), "not YYYY-MM-DD"),
        ("last_seen", real_day(fields.get("last_seen", "")), "not YYYY-MM-DD"),
        ("url", bool(HTTP_URL.match(fields.get("url", ""))), "not an http(s) url"),
        ("source", bool(fields.get("source", "").strip()), "empty"),
        ("eligibility", fields.get("eligibility") in ELIGIBILITY, "not in " + "|".join(ELIGIBILITY)),
        ("incomplete", fields.get("incomplete") == "true", "only true"),
    )
    errors += ["{0}: {1}".format(key, why) for key, ok, why in checks if key in fields and not ok]
    found = lines.count(MARKER)
    if found != 1:
        errors.append("marker: expected once, found {0}".format(found))
    elif lines[0] == "---" and "---" in lines[1:]:
        scout = lines[lines.index("---", 1) + 1:lines.index(MARKER)]
        errors += posting_errors(scout, fields.get("incomplete") == "true")
    return errors


def posting_errors(scout: List[str], incomplete: bool) -> List[str]:
    """Scout-owned body: a complete `## Posting`, or a dossier flagged incomplete.

    An incomplete dossier (a job-apply stub, or a legacy summary whose posting
    closed before backfill) may carry any prior body.
    """
    if incomplete:
        return []
    errors = ["legacy section {0}".format(h) for h in LEGACY if h in scout]
    if POSTING not in scout:
        return errors + ["posting: no {0} section".format(POSTING)]
    body = scout[scout.index(POSTING) + 1:]
    errors += ["posting: second-level heading in body: {0}".format(l) for l in body if l.startswith("## ")]
    text = [l for l in body if l.strip()]
    if not text:
        errors.append("posting: empty")
    elif CLIPPED.search(text[-1]):
        errors.append("posting: ends clipped: {0}".format(text[-1].strip()[-40:]))
    return errors


def check_path(path: str) -> List[str]:
    try:
        with open(path, encoding="utf-8") as handle:
            return validate(handle.read())
    except (OSError, UnicodeDecodeError) as error:
        return ["unreadable: {0}".format(error)]


def validate_payload(payload: object) -> Tuple[int, Dict[str, object]]:
    paths = payload.get("paths") if isinstance(payload, dict) else None
    if not isinstance(paths, list) or not all(isinstance(p, str) for p in paths):
        return 1, {"validate_error": "stdin must be an object with a paths array of strings"}
    return 0, {"dossiers": [{"path": p, "errors": check_path(p)} for p in paths]}


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        code, result = 1, {"validate_error": "invalid JSON: {0}".format(error)}
    else:
        code, result = validate_payload(payload)
    json.dump(result, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
