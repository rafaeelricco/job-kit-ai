"""Write job-search's dossiers: every fixed step of the dossier schema and the persistence lock.

The law is ``references/schemas/schema-dossier.md`` (filename, quoting, posting
body, re-run rules) and ``references/contracts/contract-persistence.md`` (steps
1-7). This script is job-search's only writer of ``scout/jobs/``.

stdin: ``{"root": <abs Profile root>, "refresh": bool (default false), "rows": [...]}``.
One row per ``live`` or ``dead`` row that reached gate:

    url            the posting URL; normalized here
    status         "live" | "dead"
    status_reason  dead rows: the printed reason; "—" or absent reads "not printed"
    level          final match level on scored live rows only, never stored
    eligibility    live rows: "confirmed" | "incompatible" | "unknown"
    folded_from    optional: the URL this row carried before extract folded it

A row this script writes a body for (admitted, or incompatible with a dossier) also
needs ``company``, ``title``, ``channel``, ``source``, ``eligibility_evidence``,
``salary``, and exactly one of ``posting`` (text) or ``posting_file`` (absolute
path), plus optional ``places`` (``[{"label": ...}]``) and ``workplace_type`` as
the board API printed them.

stdout: ``{"rows": [{"url", "outcome", ...}], "gaps": [{"path", "reason"}]}`` in
input order. ``outcome`` is ``created`` | ``updated`` | ``touched`` (``last_seen``
bumped, body kept) | ``closed`` | ``skipped`` | ``stopped``. A written row carries
``path``; ``skipped`` and ``stopped`` carry ``reason``; ``reopened: true`` marks a
reopen log line; ``equivalent_of`` lists other dossiers with the same company and
title slug; ``fold_pair`` names the pre-fold URL's dossier when both exist. A
``stopped`` row left nothing behind and the other rows still ran.
A bad payload prints ``{"persist_error": "..."}`` with exit 1 and writes nothing.
"""

import datetime
import hashlib
import json
import os
import re
import shutil
import sys
import time
import uuid
from collections import Counter
from typing import Callable, Dict, List, Optional, Tuple

from normalize_url import normalize
from validate_dossier import CHANNEL, ELIGIBILITY, MARKER, POSTING, STATUS, frontmatter, validate

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "job-match", "scripts"))
from models import ADMITTED, LEVELS

UNKNOWN = "—"
JOBS = ("scout", "jobs")
LOCK_FRESH_SECONDS = 15 * 60
LOCK_RETRIES = 5
LOCK_WAIT_SECONDS = 2.0
LOG_LINE = re.compile(r"^- \d{4}-\d{2}-\d{2} · (.+) — (\S+)$")
APPLIED = re.compile(r"- (\d{4}-\d\d-\d\d) · applied via (\w+)(?: · was (?:" + "|".join(STATUS) + r"))? — job-apply")
SEARCH_WRITERS = ("job-search", "job-scout")
CLOSERS = SEARCH_WRITERS + ("job-prep", "job-apply")
HEADING = re.compile(r"^( ?)#{1,2}(?=\s|$)")
ROOT_KEYS = ("root", "refresh", "rows")
TEXT_KEYS = (
    "url", "company", "title", "status", "status_reason", "posting", "posting_file", "workplace_type",
    "eligibility", "eligibility_evidence", "salary", "source", "channel", "folded_from",
)
ROW_KEYS = TEXT_KEYS + ("level", "places")

Sleep = Callable[[float], None]
Clock = Callable[[], float]


class Stop(Exception):
    """One row's transaction ends; nothing of it stays on disk."""


def slug(text: str) -> str:
    """Filename slug: lowercased, runs of non-alphanumerics to one `-`, trimmed."""
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def one_line(text: str) -> str:
    return " ".join(text.split())


def quoted(value: str) -> str:
    """A posting-derived frontmatter value: one line, double-quoted; an unprinted value stays bare."""
    line = one_line(value)
    if line == UNKNOWN:
        return UNKNOWN
    return '"' + line.replace("\\", "\\\\").replace('"', '\\"') + '"'


def neutralize(line: str) -> str:
    """One posting line that can no longer open a section, end the frontmatter, or forge the marker."""
    if HEADING.match(line):
        return HEADING.sub(r"\1###", line)
    if line.strip() == MARKER:
        return "\\" + MARKER
    if line.strip() == "---":
        return "***"
    return line


def format_posting(text: str) -> str:
    """The posting as printed: space runs and blank-line runs collapsed, every line neutralized."""
    lines = [neutralize(re.sub(r"[ \t]+", " ", raw).rstrip()) for raw in text.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip("\n")


def head_lines(places: object, workplace_type: object) -> List[str]:
    """`Location:` / `Workplace:` lines for the structured fields a board API printed."""
    labels = [one_line(place["label"]) for place in places] if isinstance(places, list) else []
    lines = ["Location: " + "; ".join(label for label in labels if label)] if any(labels) else []
    workplace = one_line(workplace_type) if isinstance(workplace_type, str) else ""
    if workplace and workplace != UNKNOWN:
        lines.append("Workplace: " + workplace)
    return lines


def evidence_ok(evidence: str, body: str) -> bool:
    """`eligibility_evidence` is `—` or quoted verbatim from the body, whitespace aside."""
    line = one_line(evidence)
    return line == UNKNOWN or (bool(line) and line in one_line(body))


def inside(path: str, root: str) -> bool:
    return os.path.commonpath([path, root]) == root


def jobs_dir(root: str) -> str:
    """Step 1: `scout/jobs` under the canonical Profile root, created only once that holds."""
    canonical = os.path.realpath(root)
    jobs = os.path.join(canonical, *JOBS)
    ancestor = jobs
    while not os.path.lexists(ancestor):
        ancestor = os.path.dirname(ancestor)
    if not inside(os.path.realpath(ancestor), canonical):
        raise ValueError("scout/jobs resolves outside Profile root")
    os.makedirs(jobs, exist_ok=True)
    if not os.path.isdir(jobs) or not inside(os.path.realpath(jobs), canonical):
        raise ValueError("scout/jobs resolves outside Profile root")
    return jobs


def lock_name(url: str) -> str:
    return "url-{0}.lock".format(hashlib.sha256(url.encode("utf-8")).hexdigest()[:32])


def acquire(jobs: str, url: str, sleep: Sleep, clock: Clock) -> Tuple[str, str]:
    """Steps 2-3: the URL's lock directory and this run's owner token."""
    lock = os.path.join(jobs, lock_name(url))
    token = uuid.uuid4().hex
    waits = 0
    reclaimed = False
    while True:
        try:
            os.mkdir(lock)
            break
        except FileExistsError:
            try:
                stale = clock() - os.path.getmtime(lock) > LOCK_FRESH_SECONDS
            except FileNotFoundError:
                stale = False
            if stale and not reclaimed:
                reclaimed = True
                shutil.rmtree(lock, ignore_errors=True)
                continue
            if waits == LOCK_RETRIES:
                raise Stop("lock held: scout/jobs/{0}".format(os.path.basename(lock)))
            waits += 1
            sleep(LOCK_WAIT_SECONDS)
    with open(os.path.join(lock, "owner"), "w", encoding="utf-8") as handle:
        handle.write(token)
    return lock, token


def owned(lock: str, token: str) -> bool:
    try:
        with open(os.path.join(lock, "owner"), encoding="utf-8") as handle:
            return handle.read() == token
    except OSError:
        return False


def release(lock: str, token: str) -> None:
    """Step 7: only the owner removes the lock, with any place file still inside."""
    if owned(lock, token):
        shutil.rmtree(lock, ignore_errors=True)


def read_text(path: str) -> str:
    with open(path, encoding="utf-8-sig", newline="") as handle:
        return handle.read()


def scan(jobs: str) -> Tuple[List[dict], List[dict]]:
    """Step 4: every dossier with its normalized URL, plus the files that do not parse.

    A file with frontmatter whose `url` will not read or normalize raises Stop: it
    could be any URL's twin. A file with no frontmatter is not a dossier.
    """
    entries: List[dict] = []
    gaps: List[dict] = []
    for name in sorted(os.listdir(jobs)):
        path = os.path.join(jobs, name)
        if not name.endswith(".md") or not os.path.isfile(path):
            continue
        shown = "scout/jobs/" + name
        try:
            lines = read_text(path).splitlines()
        except (OSError, UnicodeDecodeError) as error:
            raise Stop("{0}: url will not read: {1}".format(shown, error))
        fields, errors = frontmatter(lines)
        if not fields and errors:
            gaps.append({"path": shown, "reason": errors[0]})
            continue
        try:
            url = normalize(fields.get("url", ""))
        except ValueError:
            raise Stop("{0}: url will not read or normalize".format(shown))
        if errors:
            gaps.append({"path": shown, "reason": errors[0]})
        entries.append({"name": name, "url": url, "fields": fields})
    return entries, gaps


def owner_of(entries: List[dict], url: Optional[str]) -> Optional[dict]:
    """The one dossier holding this URL; twins stop the row."""
    found = [entry for entry in entries if entry["url"] == url]
    if len(found) > 1:
        raise Stop("multiple dossiers for this url: " + ", ".join("scout/jobs/" + e["name"] for e in found))
    return found[0] if found else None


def split(jobs: str, name: str) -> Tuple[List[str], List[str]]:
    """An existing dossier as (lines above the marker, marker line and everything below), bytes kept."""
    lines = read_text(os.path.join(jobs, name)).splitlines(keepends=True)
    marks = [index for index, line in enumerate(lines) if line.rstrip("\r\n") == MARKER]
    if len(marks) != 1:
        raise Stop("scout/jobs/{0}: marker: expected once, found {1}".format(name, len(marks)))
    return lines[:marks[0]], lines[marks[0]:]


def latest_closed(tail: List[str]) -> bool:
    """Whether the latest posting-state log line is a closure (flow-read.md)."""
    for line in reversed(tail):
        match = LOG_LINE.match(line.rstrip("\r\n"))
        if match is None:
            continue
        event, writer = match.group(1), match.group(2)
        if event.startswith("posting dead:") and writer in CLOSERS:
            return True
        if event == "posting live again" and writer in SEARCH_WRITERS:
            return False
    return False


def ended(line: str) -> str:
    return line if line.endswith("\n") else line + "\n"


def append_log(tail: List[str], line: str) -> List[str]:
    """`line` after the last log line below the marker, else right under it; nothing reordered."""
    logged = [index for index, item in enumerate(tail) if LOG_LINE.match(item.rstrip("\r\n"))]
    if logged:
        last = logged[-1]
        return tail[:last] + [ended(tail[last]), line + "\n"] + tail[last + 1:]
    rest = tail[1:]
    while rest and not rest[0].strip():
        rest = rest[1:]
    return [ended(tail[0]), "\n", line + "\n"] + (["\n"] + rest if rest else [])


def text_field(row: dict, key: str) -> str:
    value = row.get(key)
    if not isinstance(value, str) or not one_line(value):
        raise Stop("{0}: missing".format(key))
    return value


def posting_text(row: dict) -> str:
    """The row's complete posting, inline or from the collector's file."""
    path = row.get("posting_file")
    if path is None:
        return text_field(row, "posting")
    if not os.path.isabs(path):
        raise Stop("posting_file: not an absolute path")
    try:
        return read_text(path)
    except (OSError, ValueError) as error:  # ValueError: an undecodable file, or a NUL in the path
        raise Stop("posting_file: unreadable: {0}".format(error))


def scout_region(row: dict, status: str, first_seen: str, today: str) -> str:
    """Frontmatter, H1, and `## Posting`: everything scout owns above the marker."""
    posting = format_posting(posting_text(row))
    if not posting.strip():
        raise Stop("posting: empty")
    head = head_lines(row.get("places"), row.get("workplace_type"))
    body = "\n".join(head + [""] + [posting]) if head else posting
    evidence = text_field(row, "eligibility_evidence")
    if not evidence_ok(evidence, body):
        raise Stop("eligibility_evidence: not verbatim in the posting")
    channel, source = text_field(row, "channel"), text_field(row, "source")
    if channel not in CHANNEL:
        raise Stop("channel: not in " + "|".join(CHANNEL))
    if not re.fullmatch(r"\S+", source):
        raise Stop("source: not one pack id")
    company, title = one_line(text_field(row, "company")), one_line(text_field(row, "title"))
    lines = [
        "---",
        "company: " + quoted(company),
        "title: " + quoted(title),
        "url: " + quoted(row["url"]),
        "status: " + status,
        "first_seen: " + first_seen,
        "last_seen: " + today,
        "channel: " + channel,
        "source: " + source,
        "eligibility: " + row["eligibility"],
        "eligibility_evidence: " + quoted(evidence),
        "salary: " + quoted(text_field(row, "salary")),
        "---",
        "",
        "# {0} — {1}".format(company, title),
        "",
        POSTING,
        "",
        body,
        "",
    ]
    return "\n".join(lines) + "\n"


def restamped(head: List[str], values: Dict[str, str]) -> List[str]:
    """The stored lines above the marker with only the named frontmatter keys given new values."""
    fences = [index for index, line in enumerate(head) if line.rstrip("\r\n") == "---"]
    end = fences[1] if len(fences) > 1 else 0

    def stamp(line: str) -> str:
        key = line.split(": ", 1)[0]
        return "{0}: {1}\n".format(key, values[key]) if key in values and line.startswith(key + ": ") else line

    return [stamp(line) if index < end else line for index, line in enumerate(head)]


def commit(lock: str, token: str, text: str, jobs: str, final: Optional[str], base: str) -> str:
    """Steps 5-6: stage in the lock, validate, then replace the dossier or link a new name."""
    place = os.path.join(lock, "place-{0}.md".format(token))
    with open(place, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)
    errors = validate(text)
    if errors:
        os.unlink(place)
        raise Stop("validation: " + "; ".join(errors))
    if not owned(lock, token):
        raise Stop("lock owner lost")
    if final is not None:
        os.replace(place, os.path.join(jobs, final))
        return final
    suffix = 1
    while True:
        name = "{0}{1}.md".format(base, "" if suffix == 1 else "-{0}".format(suffix))
        try:
            os.link(place, os.path.join(jobs, name))
        except FileExistsError:
            suffix += 1
            continue
        os.unlink(place)
        return name


def equivalents(entries: List[dict], row: dict, own: Tuple[Optional[str], ...]) -> List[str]:
    """Other readable dossiers with a different URL and the same company and title slug."""
    key = (slug(one_line(row["company"])), slug(one_line(row["title"])))
    return [
        "scout/jobs/" + entry["name"] for entry in entries
        if entry["url"] not in own
        and (slug(entry["fields"].get("company", "")), slug(entry["fields"].get("title", ""))) == key
    ]


def skipped(reason: str) -> dict:
    return {"outcome": "skipped", "reason": reason}


def act(jobs: str, row: dict, refresh: bool, today: str, entries: List[dict], lock: str, token: str) -> dict:
    """The re-run rule this row meets, applied under its lock."""
    mine = owner_of(entries, row["url"])
    prior = owner_of(entries, row.get("folded_from"))
    found = mine or prior
    if row["status"] == "dead":
        if found is None:
            return skipped("no dossier")
        head, tail = split(jobs, found["name"])
        if latest_closed(tail):
            return skipped("already closed")
        reason = one_line(row.get("status_reason") or "")
        line = "- {0} · posting dead: {1} — job-search".format(today, reason if reason not in ("", UNKNOWN) else "not printed")
        name = commit(lock, token, "".join(head + append_log(tail, line)), jobs, found["name"], "")
        return {"outcome": "closed", "path": "scout/jobs/" + name}
    if row.get("eligibility") not in ELIGIBILITY:
        raise Stop("eligibility: not in " + "|".join(ELIGIBILITY))
    incompatible = row["eligibility"] == "incompatible"
    kept = "level" in row  # persist_row already skipped scores outside ADMITTED
    if found is None:
        if incompatible:
            return skipped("incompatible, no dossier")
        if not kept:
            return skipped("not in persist set")
        base = "{0}-{1}--{2}".format(today, slug(one_line(text_field(row, "company"))), slug(one_line(text_field(row, "title"))))
        text = scout_region(row, "new", today, today) + MARKER + "\n"
        name = commit(lock, token, text, jobs, None, base)
        return {"outcome": "created", "path": "scout/jobs/" + name,
                "equivalent_of": equivalents(entries, row, (row["url"],))}
    head, tail = split(jobs, found["name"])
    # History keys a submission by the dossier's normalized URL and application date.
    if mine is None and any(APPLIED.fullmatch(line.rstrip("\r\n")) for line in tail):
        raise Stop("scout/jobs/{0}: URL fold would move a confirmed application".format(found["name"]))
    reopened = latest_closed(tail)
    if reopened:
        tail = append_log(tail, "- {0} · posting live again — job-search".format(today))
    if kept or incompatible:
        fields = found["fields"]
        text = scout_region(row, fields.get("status", ""), fields.get("first_seen", ""), today) + "".join(tail)
        name = commit(lock, token, text, jobs, found["name"], "")
        result = {"outcome": "updated", "path": "scout/jobs/" + name, "reopened": reopened,
                  "equivalent_of": equivalents(entries, row, (row["url"], row.get("folded_from")))}
        if mine and prior:
            result["fold_pair"] = "scout/jobs/" + prior["name"]
        return result
    values = {"last_seen": today} if refresh or reopened else {}
    if mine is None:  # found through `folded_from`: the dossier moves to the landed URL, body kept
        values["url"] = quoted(row["url"])
    if not values:
        return skipped("not in persist set")
    name = commit(lock, token, "".join(restamped(head, values) + tail), jobs, found["name"], "")
    return {"outcome": "touched", "path": "scout/jobs/" + name, "reopened": reopened}


def persist_row(jobs: str, row: dict, refresh: bool, today: str, sleep: Sleep, clock: Clock,
                gaps: Dict[str, str]) -> dict:
    """One row's whole transaction; any failure is that row's `stopped`, never a crash."""
    if "level" in row and row["level"] not in ADMITTED:
        return {"url": row["url"], **skipped("not in persist set")}
    held: List[Tuple[str, str]] = []
    try:
        for url in sorted({row["url"], row.get("folded_from") or row["url"]}, key=lock_name):
            held.append(acquire(jobs, url, sleep, clock))
        if not all(owned(lock, token) for lock, token in held):
            raise Stop("lock owner lost")
        entries, found_gaps = scan(jobs)
        gaps.update((gap["path"], gap["reason"]) for gap in found_gaps)
        lock, token = next(pair for pair in held if os.path.basename(pair[0]) == lock_name(row["url"]))
        result = act(jobs, row, refresh, today, entries, lock, token)
    except Stop as stop:
        result = {"outcome": "stopped", "reason": str(stop)}
    except (OSError, UnicodeError) as error:
        result = {"outcome": "stopped", "reason": "filesystem: {0}".format(error)}
    finally:
        for lock, token in held:
            release(lock, token)
    return dict({"url": row["url"]}, **result)


def checked_row(index: int, row: object) -> dict:
    """A row whose shape the decision can read, with its URLs normalized. Raises ValueError."""
    def bad(message: str) -> ValueError:
        return ValueError("rows[{0}]: {1}".format(index, message))

    if not isinstance(row, dict):
        raise bad("must be an object")
    unknown = sorted(str(key) for key in row if key not in ROW_KEYS)
    if unknown:
        raise bad("unsupported keys: " + ", ".join(unknown))
    for key in TEXT_KEYS:
        if key in row and not isinstance(row[key], str):
            raise bad("{0} must be a string".format(key))
    if row.get("status") not in ("live", "dead"):
        raise bad("status must be live or dead")
    if "level" in row:
        if row["level"] not in LEVELS:
            raise bad("invalid match level")
        if row["status"] != "live" or row.get("eligibility") == "incompatible":
            raise bad("dead or incompatible rows cannot have a match level")
    if "posting" in row and "posting_file" in row:
        raise bad("give posting or posting_file, not both")
    places = row.get("places", [])
    if not isinstance(places, list) or not all(
            isinstance(place, dict) and isinstance(place.get("label"), str) for place in places):
        raise bad("places must be an array of objects with a string label")
    out = dict(row)
    for key in ("url", "folded_from"):
        if key == "url" or key in row:
            try:
                out[key] = normalize(row.get(key, ""))
            except ValueError as error:
                raise bad("{0}: {1}".format(key, error))
    if out.get("folded_from") == out["url"]:
        del out["folded_from"]
    return out


def persist_payload(payload: object, today: str, sleep: Sleep = time.sleep,
                    clock: Clock = time.time) -> Tuple[int, Dict[str, object]]:
    try:
        if not isinstance(payload, dict):
            raise ValueError("stdin must be an object")
        unknown = sorted(str(key) for key in payload if key not in ROOT_KEYS)
        if unknown:
            raise ValueError("unsupported input keys: " + ", ".join(unknown))
        root, refresh, rows = payload.get("root"), payload.get("refresh", False), payload.get("rows")
        if not isinstance(root, str) or not os.path.isabs(root) or not os.path.isdir(root):
            raise ValueError("root must be an absolute path to an existing directory")
        if not isinstance(refresh, bool):
            raise ValueError("refresh must be true or false")
        if not isinstance(rows, list):
            raise ValueError("rows must be an array")
        checked = [checked_row(index, row) for index, row in enumerate(rows)]
        # A folded row can also write the dossier at its original URL.
        claims = Counter(row[key] for row in checked for key in ("url", "folded_from") if key in row)
        twice = sorted(url for url, count in claims.items() if count > 1)
        if twice:
            raise ValueError("more than one row for: " + ", ".join(twice))
        jobs = jobs_dir(root)
    except (ValueError, OSError) as error:
        return 1, {"persist_error": str(error)}
    gaps: Dict[str, str] = {}
    results = [persist_row(jobs, row, refresh, today, sleep, clock, gaps) for row in checked]
    return 0, {"rows": results, "gaps": [{"path": path, "reason": gaps[path]} for path in sorted(gaps)]}


def main() -> int:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        code, result = 1, {"persist_error": "invalid JSON: {0}".format(error)}
    else:
        code, result = persist_payload(payload, datetime.date.today().isoformat())
    sys.stdout.buffer.write((json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
