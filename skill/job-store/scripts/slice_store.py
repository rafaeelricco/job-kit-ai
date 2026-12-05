"""Read scout/jobs/ per flow-read.md and emit job-match candidate postings.

stdin: ``{"root": abs Profile root, "select": "new" | "all" | "<file>.md",
"exclude": [frontmatter status]}``. Output contains ``count``, ``filter``,
``excerpts``, and ``gaps``. A bad payload prints ``{"slice_error": "..."}``
with exit 1.
"""

import json
import os
import re
import sys
from typing import Any, Dict, List, Optional, Tuple

from validate_dossier import frontmatter

MARKER = "<!-- scout never writes below this line -->"
UNKNOWN = "—"
REQUIRED = ("company", "title", "url", "status", "first_seen")
STATUSES = ("new", "applied", "rejected", "interview", "offer", "dropped")
# Gate conclusions scout stores in frontmatter; every other fact is derived
# from the `## Posting` text by job-match's extract worker.
GATE_KEYS = ("eligibility", "eligibility_evidence")
JOB_FACT_KEYS = (
    "seniority",
    "work_model",
    "location",
    "years_experience",
    "work_auth",
    "hiring_route",
)
POSTING = "## Posting"
LOG_LINE = re.compile(r"^- \d{4}-\d{2}-\d{2} · (.+) — (\S+)$")
CLOSERS = ("job-scout", "job-prep", "job-apply", "job-application")


def posting(lines: List[str]) -> Tuple[Optional[str], bool]:
    """(text, legacy) for the scout-owned body above the ownership marker.

    A current dossier yields its `## Posting` text verbatim. A dossier written
    before `## Posting` existed (legacy summary or job-apply stub) yields its
    whole H1-to-marker body and ``legacy=True``, so the matcher still reads
    text only and knows it is not the full posting.
    """
    end = lines.index(MARKER) if MARKER in lines else len(lines)
    scout = lines[:end]
    if POSTING in scout:
        text = "\n".join(scout[scout.index(POSTING) + 1:]).strip()
        return text or None, False
    h1 = next((i for i, line in enumerate(scout) if line.startswith("# ")), None)
    text = "\n".join(scout[h1 + 1:]).strip() if h1 is not None else ""
    return text or None, True


def dead_by_log(lines: List[str]) -> bool:
    if MARKER not in lines:
        return False
    for line in reversed(lines[lines.index(MARKER) + 1:]):
        match = LOG_LINE.match(line)
        if match is None:
            continue
        event, writer = match.group(1), match.group(2)
        if event.startswith("posting dead:") and writer in CLOSERS:
            return True
        if event == "posting live again" and writer == "job-scout":
            return False
    return False


def read_dossier(path: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Return (dossier, None) or (None, gap reason)."""
    try:
        with open(path, encoding="utf-8-sig") as handle:
            lines = handle.read().splitlines()
    except (OSError, UnicodeDecodeError) as error:
        return None, "unreadable: {0}".format(error)
    fields, errors = frontmatter(lines)
    if errors:
        return None, errors[0]
    missing = [key for key in REQUIRED if key not in fields]
    if missing:
        return None, "missing {0}".format(", ".join(missing))
    return {"lines": lines, "fields": fields}, None


def select_rows(
    root: str, select: str, exclude: List[str]
) -> Tuple[List[Dict[str, Any]], List[Dict[str, str]]]:
    jobs = os.path.join(root, "scout", "jobs")
    rows: List[Dict[str, Any]] = []
    gaps: List[Dict[str, str]] = []
    if select.endswith(".md"):
        names = [select]
    elif os.path.isdir(jobs):
        names = sorted(
            n for n in os.listdir(jobs)
            if n.endswith(".md") and os.path.isfile(os.path.join(jobs, n))
        )
    else:
        names = []
    for name in names:
        path = os.path.join(jobs, name)
        if select.endswith(".md") and not os.path.isfile(path):
            continue
        dossier, reason = read_dossier(path)
        if dossier is None:
            gaps.append({"path": path, "reason": reason or "unparseable"})
            continue
        status = dossier["fields"]["status"]
        if not select.endswith(".md"):
            if dead_by_log(dossier["lines"]) or status in exclude:
                continue
            if select == "new" and status != "new":
                continue
            if select == "all" and status == "dropped":
                continue
        text, legacy = posting(dossier["lines"])
        dossier["posting"] = text
        dossier["incomplete"] = legacy or dossier["fields"].get("incomplete") == "true"
        dossier["file"] = name
        rows.append(dossier)
    return rows, gaps


def gate(fields: Dict[str, str], key: str) -> str:
    return fields.get(key, "unknown" if key == "eligibility" else UNKNOWN)


def filter_row(dossier: Dict[str, Any]) -> Dict[str, str]:
    fields = dossier["fields"]
    row = {"file": dossier["file"], "company": fields["company"], "title": fields["title"]}
    for key in GATE_KEYS:
        row[key] = gate(fields, key)
    return row


def job_profile(fields: Dict[str, str]) -> Dict[str, Any]:
    """Identity and gate keys only; the extract worker derives the rest from `posting`."""
    profile: Dict[str, Any] = {
        "url": fields["url"],
        "company": fields["company"],
        "title": fields["title"],
        "scout_score": None,  # scout no longer stores a rank score
    }
    for key in GATE_KEYS:
        value = gate(fields, key)
        profile[key] = None if value == UNKNOWN else value
    for key in JOB_FACT_KEYS:
        profile[key] = None
    profile["required_skills"] = []
    profile["preferred_skills"] = []
    profile["languages_required"] = []
    profile["languages_preferred"] = []
    profile["domain"] = None
    return profile


def excerpt(dossier: Dict[str, Any]) -> Dict[str, Any]:
    fields = dossier["fields"]
    return {
        "file": dossier["file"],
        "url": fields["url"],
        "company": fields["company"],
        "title": fields["title"],
        "status": fields["status"],
        "first_seen": fields["first_seen"],
        "posting": dossier["posting"],
        "incomplete": dossier["incomplete"],
        "job": job_profile(fields),
    }


def string_list(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(v, str) for v in value)


def slice_payload(payload: object) -> Tuple[int, Dict[str, object]]:
    def fail(message: str) -> Tuple[int, Dict[str, object]]:
        return 1, {"slice_error": message}

    if not isinstance(payload, dict):
        return fail("stdin must be an object")
    root = payload.get("root")
    if not isinstance(root, str) or not os.path.isabs(root):
        return fail("root must be an absolute path")
    select = payload.get("select")
    if not isinstance(select, str) or not (
        select in ("new", "all")
        or (select.endswith(".md") and select == os.path.basename(select))
    ):
        return fail('select must be "new", "all", or a dossier filename ending in .md')
    exclude = payload.get("exclude", [])
    if not string_list(exclude) or any(s not in STATUSES for s in exclude):
        return fail("exclude must be an array of frontmatter statuses")
    if select.endswith(".md") and exclude:
        return fail("exclude does not apply to a dossier filename")
    unsupported = sorted(str(key) for key in payload if key not in ("root", "select", "exclude"))
    if unsupported:
        return fail("unsupported input keys: {0}".format(", ".join(unsupported)))

    rows, gaps = select_rows(root, select, list(exclude))
    if select.endswith(".md") and not rows and not gaps:
        return fail("no such dossier: {0}".format(select))
    return 0, {
        "count": len(rows),
        "filter": [filter_row(row) for row in rows],
        "excerpts": [excerpt(row) for row in rows],
        "gaps": gaps,
    }


def main() -> int:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        code, result = 1, {"slice_error": "invalid JSON: {0}".format(error)}
    else:
        code, result = slice_payload(payload)
    output = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    sys.stdout.buffer.write(output.encode("utf-8"))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
