"""Move legacy dossiers onto the `## Posting` frontmatter shape, body untouched.

A dossier written before `## Posting` existed carries frontmatter `score` /
`bucket` and keeps its gate conclusions in a `## Posting facts` table and its
source in `## Provenance`. This script rewrites only the frontmatter: it drops
`score` and `bucket`, lifts `source` and the gate keys (schema-dossier "Gate
keys") out of the body, and sets `incomplete: true` so the old summary still
validates until `/job-scout refresh` re-reads the live posting and replaces the
body with `## Posting`. Below the marker it deletes only the two scout log
events the schema no longer writes (`found by scout`, `equivalent of …`); every
other log line and application record stays byte-identical. A dossier already
in the current shape is left alone.

stdin: ``{"paths": ["<file>", ...], "write": false}``.
stdout: ``{"dossiers": [{"path", "action", "errors"}]}`` in the same order, where
``action`` is ``current`` | ``migrated`` | ``would_migrate`` | ``locked`` |
``invalid``; or ``{"migrate_error": "..."}`` with exit 1. Writes only when
``write`` is true, under the URL lock from contract-persistence.md.
"""

import hashlib
import json
import os
import re
import sys
import uuid
from typing import Dict, List, Optional, Tuple

from normalize_url import normalize
from validate_dossier import MARKER, POSTING, frontmatter, validate

UNKNOWN = "—"
DROPPED = ("score", "bucket")
CELL_SPLIT = re.compile(r"(?<!\\)\|")
SOURCE = re.compile(r"^source (\S+)")
QUOTED_GATES = ("eligibility_evidence", "salary")
BARE_GATES = ("eligibility",)
# Log events the current schema no longer writes; they repeat `first_seen` and
# the slug-sibling check in flow-queue.md clause 5.
DROPPED_LOG = re.compile(r"^- \d{4}-\d{2}-\d{2} · (?:found by scout|equivalent of scout/jobs/\S+) — job-scout$")
ORDER = (
    "company", "title", "url", "status", "first_seen", "last_seen", "channel", "source",
    "eligibility", "eligibility_evidence", "salary", "incomplete",
)
QUOTED = ("company", "title", "url") + QUOTED_GATES


def section(lines: List[str], heading: str) -> List[str]:
    if heading not in lines:
        return []
    rest = lines[lines.index(heading) + 1:]
    for index, line in enumerate(rest):
        if line.startswith("## ") or line == MARKER:
            return rest[:index]
    return rest


def facts_table(lines: List[str]) -> Dict[str, str]:
    facts: Dict[str, str] = {}
    for line in section(lines, "## Posting facts"):
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [c.strip().replace("\\|", "|") for c in CELL_SPLIT.split(stripped)[1:-1]]
        if len(cells) != 2 or set(cells[0]) <= set("-: ") or cells[0] == "key":
            continue
        facts[cells[0]] = cells[1]
    return facts


def provenance_source(lines: List[str]) -> Optional[str]:
    for line in section(lines, "## Provenance"):
        match = SOURCE.match(line.strip())
        if match and match.group(1) != UNKNOWN:
            return match.group(1)
    return None


def quote(value: str) -> str:
    collapsed = " ".join(value.split())
    if collapsed == UNKNOWN:
        return UNKNOWN
    return '"{0}"'.format(collapsed.replace("\\", "\\\\").replace('"', '\\"'))


def is_current(lines: List[str], fields: Dict[str, str]) -> bool:
    end = lines.index(MARKER) if MARKER in lines else len(lines)
    if any(DROPPED_LOG.match(line) for line in lines[end:]):
        return False
    return not any(k in fields for k in DROPPED) and "source" in fields and (
        POSTING in lines[:end] or fields.get("incomplete") == "true"
    )


def drop_log_events(body: List[str]) -> List[str]:
    """Remove dropped scout events below the marker, with a blank line they leave doubled."""
    if MARKER not in body:
        return body
    cut = body.index(MARKER) + 1
    tail = [line for line in body[cut:] if not DROPPED_LOG.match(line)]
    while len(tail) > 1 and tail[0] == "" and tail[1] == "":
        tail.pop(0)
    if all(not line.strip() for line in tail):
        tail = []
    return body[:cut] + tail


def migrate_text(text: str) -> Tuple[Optional[str], List[str]]:
    """(new text or None when already current, errors)."""
    lines = text.splitlines()
    fields, errors = frontmatter(lines)
    if errors:
        return None, errors
    if is_current(lines, fields):
        return None, []
    facts = facts_table(lines)
    out: Dict[str, str] = {k: fields[k] for k in ORDER if k in fields and k != "incomplete"}
    out.setdefault("source", provenance_source(lines) or "operator")
    for key in BARE_GATES + QUOTED_GATES:
        value = facts.get(key)
        if key not in out and value is not None and value != UNKNOWN:
            out[key] = value
    out.setdefault("salary", facts.get("salary", UNKNOWN))
    end = lines.index("---", 1)
    if POSTING not in lines[end + 1:]:
        out["incomplete"] = "true"
    rendered = []
    for key in ORDER:
        if key not in out:
            continue
        value = out[key]
        rendered.append("{0}: {1}".format(key, quote(value) if key in QUOTED else value))
    body = drop_log_events(lines[end + 1:])
    result = "\n".join(["---"] + rendered + ["---"] + body) + "\n"
    problems = validate(result)
    # A legacy gate value outside the new closed vocabularies is dropped, not invented.
    for key in BARE_GATES:
        if any(p.startswith(key + ":") for p in problems):
            result = "\n".join(line for line in result.split("\n") if not line.startswith(key + ": "))
    return result, validate(result)


def lock_path(jobs: str, url: str) -> str:
    digest = hashlib.sha256(normalize(url).encode("utf-8")).hexdigest()[:32]
    return os.path.join(jobs, "url-{0}.lock".format(digest))


def write_locked(path: str, url: str, text: str) -> bool:
    jobs = os.path.dirname(path)
    lock = lock_path(jobs, url)
    try:
        os.mkdir(lock)
    except FileExistsError:
        return False
    try:
        owner = uuid.uuid4().hex
        with open(os.path.join(lock, "owner"), "w", encoding="utf-8") as handle:
            handle.write(owner)
        place = os.path.join(lock, "place-{0}.md".format(owner))
        with open(place, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(place, path)
        return True
    finally:
        for name in os.listdir(lock):
            os.unlink(os.path.join(lock, name))
        os.rmdir(lock)


def migrate_path(path: str, write: bool) -> Dict[str, object]:
    try:
        with open(path, encoding="utf-8-sig") as handle:
            text = handle.read()
    except (OSError, UnicodeDecodeError) as error:
        return {"path": path, "action": "invalid", "errors": ["unreadable: {0}".format(error)]}
    result, errors = migrate_text(text)
    if errors:
        return {"path": path, "action": "invalid", "errors": errors}
    if result is None:
        return {"path": path, "action": "current", "errors": []}
    if not write:
        return {"path": path, "action": "would_migrate", "errors": []}
    url = frontmatter(result.splitlines())[0]["url"]
    if not write_locked(path, url, result):
        return {"path": path, "action": "locked", "errors": []}
    return {"path": path, "action": "migrated", "errors": []}


def migrate_payload(payload: object) -> Tuple[int, Dict[str, object]]:
    if not isinstance(payload, dict):
        return 1, {"migrate_error": "stdin must be an object"}
    paths = payload.get("paths")
    write = payload.get("write", False)
    if not isinstance(paths, list) or not all(isinstance(p, str) and os.path.isabs(p) for p in paths):
        return 1, {"migrate_error": "paths must be an array of absolute paths"}
    if not isinstance(write, bool):
        return 1, {"migrate_error": "write must be a boolean"}
    unsupported = sorted(str(k) for k in payload if k not in ("paths", "write"))
    if unsupported:
        return 1, {"migrate_error": "unsupported input keys: {0}".format(", ".join(unsupported))}
    return 0, {"dossiers": [migrate_path(p, write) for p in paths]}


def main() -> int:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        code, result = 1, {"migrate_error": "invalid JSON: {0}".format(error)}
    else:
        code, result = migrate_payload(payload)
    sys.stdout.buffer.write((json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
