"""Durable confirmed applications. JSON stdin/stdout per contract-history.md."""

import hashlib
import json
import os
import re
import sys
import time
from datetime import date
from pathlib import Path

from normalize_url import normalize
from persist_dossiers import APPLIED, Stop, acquire, owned, release, slug
from roles import constraints_error, role_match
from validate_dossier import CHANNEL, ELIGIBILITY, MARKER, STATUS, frontmatter, validate
from validate_extract import real_day

HISTORY = "application-history.json"
INBOX = re.compile(r"- (\d{4}-\d\d-\d\d) · (\w+) via email · account:\S+ · thread:\S+"
                   r"(?: · applied:(\S+))? — job-inbox")
OUTCOMES = ("human_invite", "assessment", "booked", "completed", "rejected", "offer")
CHOICES = {
    "cv_version": ("v3", "base", "platform", "unknown"),
    "guidance": ("consumed", "inline", "fallback", "none", "unknown"),
    "upload": ("file", "platform", "none", "unknown"),
    "outreach": ("yes", "no", "unknown"),
    "referral": ("yes", "no", "unknown"),
    "arm": ("base", "v3", "none"),
}
DEFAULTS = {key: options[-1] for key, options in CHOICES.items()}
DEFAULTS.update(cv_sha256=None, fallback="unknown", experiment=None, role_family="unknown")
ACTIONS = {
    "sync": {"archive"},
    "lookup": {"url", "company", "title", "experiment"},
    "select": {"url", "company", "title", "positions", "channel", "eligibility", "accepts_file",
               "job_board", "cv_experiment_cold_job_boards", "outreach", "referral",
               "adapt_per_vacancy", "cv_experiment"},
    "record": {"url", "applied", "company", "title", *DEFAULTS},
    "outcome": {"url", "applied", "date", "outcome"},
    "report": {"as_of"},
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def text(value):
    require(isinstance(value, str) and value.strip() and value.isprintable(), "expected nonempty single-line text")
    return value


def day(value):
    require(isinstance(value, str) and real_day(value), "expected YYYY-MM-DD")
    return value


def employer(company):
    name = " ".join(re.findall(r"[^\W_]+", company.casefold()))
    return name if name != "unknown" else ""


def assignment(company, experiment):
    if experiment is None:
        return "none"
    require(employer(company), "experiment needs an employer")
    digest = hashlib.sha256((text(experiment) + "\n" + employer(company)).encode()).digest()
    return ("base", "v3")[digest[0] % 2]


def validate_row(row):
    require(isinstance(row, dict) and set(row) == {
        "url", "applied", "company", "title", "source", "eligibility", "channel", "events", *DEFAULTS
    }, "bad history fields")
    row["url"] = normalize(text(row["url"]))
    day(row["applied"])
    for key in ("company", "title", "source", "fallback", "role_family"):
        text(row[key])
    require(row["eligibility"] in ELIGIBILITY and row["channel"] in CHANNEL, "invalid gate or channel")
    for key, options in CHOICES.items():
        require(row[key] in options, "invalid " + key)
    require(row["arm"] == assignment(row["company"], row["experiment"]), "experiment arm mismatch")
    if row["upload"] == "file":
        legacy = row["cv_version"] == "unknown" and row["arm"] == "none"
        require((legacy or row["cv_version"] in ("v3", "base"))
                and re.fullmatch(r"[0-9a-f]{64}", text(row["cv_sha256"])),
                "file needs delivered version and SHA-256")
    else:
        expected = "platform" if row["upload"] == "platform" else "unknown"
        require(row["cv_version"] == expected and row["cv_sha256"] is None, "unverified file attribution")
    require(isinstance(row["events"], dict), "bad history events")
    for event, when in row["events"].items():
        require(event in (*OUTCOMES, "legacy_interview") and day(when) >= row["applied"], "bad history event")
    return row["url"], row["applied"]


def read_history(path):
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(data, dict) and set(data) == {"schema_version", "applications"}
            and type(data["schema_version"]) is int and data["schema_version"] == 1
            and isinstance(data["applications"], list), "invalid history")
    rows = {}
    for row in data["applications"]:
        key = validate_row(row)
        require(key not in rows, "duplicate history key")
        rows[key] = row
    return rows


def add_event(row, event, when):
    require(event in (*OUTCOMES, "legacy_interview") and day(when) >= row["applied"], "invalid outcome or date")
    events = row["events"]
    events[event] = min(when, events.get(event, when))


def dossier(path, archive=False):
    require(not path.is_symlink() and path.is_file() and path.resolve() == path, "expected regular dossier")
    content = path.read_text(encoding="utf-8-sig")
    lines = content.splitlines()
    fields, errors = frontmatter(lines)
    if archive:
        # Before the posting-body migration, dossiers had score/bucket
        # instead of source. Never parse a quoted application or posting.
        require(not errors and lines.count(MARKER) == 1 and lines.index(MARKER) > lines.index("---", 1)
                and {"url", "status", "company", "title", "channel"} <= fields.keys()
                and fields["status"] in STATUS and fields["channel"] in CHANNEL,
                "invalid archive identity or marker")
        fields.setdefault("source", "unknown")
    else:
        require(not validate(content), "invalid dossier")
    for key in ("company", "title", "url"):
        fields[key] = re.sub(r'\\(["\\])', r'\1', fields[key])
    url = normalize(fields["url"])
    rows = {}
    events = []
    for line in lines[lines.index(MARKER) + 1:]:
        if archive and re.fullmatch(r"- [0-9-]{10} · applied via linkedin-easy-apply — job-apply", line):
            line = line.replace("linkedin-easy-apply", "ats")
        applied = APPLIED.fullmatch(line)
        inbox = INBOX.fullmatch(line)
        if applied:
            when, channel = applied.groups()
            row = dict(DEFAULTS, url=url, applied=when, company=fields["company"], title=fields["title"],
                       source=fields["source"], channel=channel, eligibility=fields.get("eligibility", "unknown"),
                       events={})
            rows[validate_row(row)] = row
        elif inbox:
            when, event, matched = inbox.groups()
            if event in (*OUTCOMES, "interview"):
                events.append((url, day(when), "legacy_interview" if event == "interview" else event, matched))
    require(rows or fields["status"] not in ("applied", "interview", "offer", "rejected"), "missing applied log")
    return rows, events


def scout(root):
    require(Path(text(root)).is_absolute() and Path(root).is_dir(), "expected absolute profile root")
    directory = Path(root).resolve() / "scout"
    for path in (directory, directory / "jobs", directory / HISTORY):
        require(not path.is_symlink() and path.resolve() == path, "symlink in history path")
    return directory


def scan(directory, rows, gaps, pending, archive=False):
    jobs = directory / "jobs"
    seen = set()
    folders = (jobs, jobs / ".trash")
    for folder in folders:
        if not folder.exists():
            continue
        require(folder.is_dir() and not folder.is_symlink(), "invalid job directory")
        for path in sorted(folder.iterdir()):
            if path.suffix != ".md":
                continue
            try:
                submitted, events = dossier(path, archive)
            except (ValueError, OSError) as error:
                gaps.append({"file": path.name, "reason": str(error)})
                continue
            for key, row in submitted.items():
                require(archive or folder != jobs or key not in seen, "duplicate dossier application")
                if folder == jobs:
                    seen.add(key)
                rows.setdefault(key, row)
            pending.extend((path.name, *event) for event in events)
    return seen


def bind_events(rows, pending, gaps):
    # Look across the entire history, including attempts in other dossiers.
    by_url = {}
    previous = {(key[0], event, when) for key, row in rows.items() for event, when in row["events"].items()}
    for key in rows:
        by_url.setdefault(key[0], []).append(key)
    for filename, url, when, event, matched in pending:
        if matched is not None:
            key = (url, matched)
            if key not in rows or matched > when:
                gaps.append({"file": filename, "reason": f"{event} on {when}: invalid submission date"})
                continue
        else:
            candidates = [key for key in by_url.get(url, []) if key[1] <= when]
            # Keep an existing legacy binding when a later sync imports
            # another attempt. Never guess which attempt a message concerns.
            if (url, event, when) in previous:
                continue
            if len(candidates) != 1:
                gaps.append({"file": filename, "reason": f"{event} on {when}: no unique submission"})
                continue
            key, = candidates
        add_event(rows[key], event, when)


def lookup(rows, args, gaps=()):
    url = normalize(text(args.get("url")))
    company, title = text(args.get("company", "—")), text(args.get("title", "—"))
    name = employer(company)
    first = not any(employer(r["company"]) == name for r in rows) if name else None
    pair = slug(company), slug(title)
    matches = [r for r in rows if r["url"] == url]
    return {
        "matches": matches,
        "siblings": [r for r in rows if r["url"] != url and all(pair)
                     and (slug(r["company"]), slug(r["title"])) == pair],
        "first_employer": first,
        "arm": assignment(company, args.get("experiment")) if first and not (matches or gaps) else "none",
    }


def select(rows, args, gaps):
    """Dry selection for a new plan. Keep profile defaults out of screening answers."""
    prior = lookup(rows, args, gaps)
    positions = args.get("positions", [])
    require(not constraints_error(positions, []), "invalid positions")
    family = role_match(args.get("title", ""), positions) or "unknown"
    for field in ("adapt_per_vacancy", "job_board", "accepts_file", "cv_experiment_cold_job_boards"):
        require(field not in args or type(args[field]) is bool, "invalid " + field)
    seed = args.get("cv_experiment")
    enabled = args.get("adapt_per_vacancy", True) and bool(seed)
    if enabled:
        text(seed)
    cold = (enabled and args.get("job_board") and args.get("channel") == "ats"
            and args.get("cv_experiment_cold_job_boards"))
    flags = {name: args.get(name, "no" if cold else "unknown") for name in ("referral", "outreach")}
    for name, value in flags.items():
        require(value in CHOICES[name], "invalid " + name)
    checks = (
        (not enabled, "disabled"),
        (gaps, "history_gap"),
        (prior["matches"], "prior_submission"),
        (prior["first_employer"] is None, "unknown_employer"),
        (not prior["first_employer"], "repeat_employer"),
        (args.get("eligibility") != "confirmed", "eligibility"),
        (not args.get("accepts_file"), "file_unconfirmed"),
        (family == "unknown", "role_family"),
        (flags["referral"] != "no", "referral"),
        (flags["outreach"] != "no", "outreach"),
    )
    reason = next((label for failed, label in checks if failed), None)
    arm = "none" if reason else assignment(args["company"], seed)
    return dict(flags, role_family=family, arm=arm, reason=reason)


def counts(rows, days):
    totals = {event: 0 for event in (*OUTCOMES, "legacy_interview")}
    unresolved = 0
    for row in rows:
        applied = date.fromisoformat(row["applied"])
        events = {event for event, when in row["events"].items()
                  if (date.fromisoformat(when) - applied).days <= days}
        for event in events:
            totals[event] += 1
        if "legacy_interview" in events and "human_invite" not in events:
            unresolved += 1
    n, invites = len(rows), totals["human_invite"]
    rate = invites / n if n and not unresolved else None
    interval = None
    if rate is not None:
        # Wilson score limits stay meaningful even when no invite has arrived.
        z = 1.959963984540054
        center = invites + z**2 / 2
        margin = z * (invites * (1 - rate) + z**2 / 4) ** 0.5
        interval = [0.0 if not invites else (center - margin) / (n + z**2),
                    1.0 if invites == n else (center + margin) / (n + z**2)]
    return {"n": n, **totals, "unresolved_legacy": unresolved,
            "human_invite_rate": rate, "human_invite_wilson95": interval}


def exclusion(row, first):
    if first.get(employer(row["company"])) is not row:
        return "repeat_or_unknown_employer"
    if row["eligibility"] != "confirmed":
        return "eligibility"
    for field in ("referral", "outreach"):
        if row[field] != "no":
            return field + "_" + row[field]
    if row["role_family"] == "unknown":
        return "role_family"
    return None


def report(rows, as_of):
    rows = [r for r in rows if r["applied"] <= as_of]
    first = {}
    # An assigned plan wins a same-day tie with an unassigned repeat.
    # For two prepared assignments retain the first observed submission.
    for row in sorted(rows, key=lambda r: (r["applied"], r["experiment"] is None)):
        name = employer(row["company"])
        if name:
            first.setdefault(name, row)
    progress = {}
    for row in rows:
        if row["experiment"] is None:
            continue
        key = (row["experiment"], row["arm"])
        item = progress.setdefault(key, dict(experiment=key[0], arm=key[1], assigned=0,
                                             excluded={}, included=0, delivered_as_assigned=0,
                                             mature_28=0, mature_42=0))
        item["assigned"] += 1
        reason = exclusion(row, first)
        if reason:
            item["excluded"][reason] = item["excluded"].get(reason, 0) + 1
            continue
        item["included"] += 1
        item["delivered_as_assigned"] += int(row["cv_version"] == row["arm"])
        for days in (28, 42):
            item[f"mature_{days}"] += int((date.fromisoformat(as_of) - date.fromisoformat(row["applied"])).days >= days)
    windows = {}
    for days in (28, 42):
        mature = [r for r in rows if (date.fromisoformat(as_of) - date.fromisoformat(r["applied"])).days >= days]
        eligible = [r for r in mature if r["eligibility"] == "confirmed" and first.get(employer(r["company"])) is r]
        groups = {}
        delivered = {}
        for row in eligible:
            if not exclusion(row, first):
                group = row["source"], row["channel"], row["role_family"]
                delivered.setdefault((*group, row["cv_version"]), []).append(row)
                if row["experiment"]:
                    groups.setdefault((row["experiment"], *group, row["arm"]), []).append(row)
        windows[str(days)] = {
            "immature": len(rows) - len(mature), "all": counts(mature, days),
            "first_eligible": counts(eligible, days),
            "by_cv": {cv: counts([r for r in mature if r["cv_version"] == cv], days) for cv in CHOICES["cv_version"]},
            "cohorts": [
                dict(source=source, channel=channel, role_family=role, cv_version=cv, **counts(cohort, days))
                for (source, channel, role, cv), cohort in sorted(delivered.items())
            ],
            "experiments": [
                dict(experiment=exp, source=source, channel=channel, role_family=role, arm=arm,
                     delivered_as_assigned=sum(r["cv_version"] == arm for r in cohort), **counts(cohort, days))
                for (exp, source, channel, role, arm), cohort in sorted(groups.items())
            ],
        }
    return {"as_of": as_of, "windows": windows, "experiment_progress": list(progress.values()),
            "outcome_coverage": "unverified"}


def run(args):
    require(isinstance(args, dict), "expected object")
    action = text(args.get("action"))
    require(action in ACTIONS and set(args) <= ACTIONS[action] | {"action", "root", "dry_run"}, "bad action or keys")
    dry = args.get("dry_run", False)
    require(type(dry) is bool, "expected boolean dry_run")
    directory = scout(args.get("root"))
    path = directory / HISTORY
    write = not dry and action in ("record", "outcome", "sync")
    if write:
        directory.mkdir(exist_ok=True)
        lock, token = acquire(str(directory), HISTORY, time.sleep, time.time)
    try:
        rows = read_history(path)
        gaps = []
        pending = []
        seen = scan(directory, rows, gaps, pending)
        if "archive" in args:
            archive = scout(args["archive"])
            require(archive != directory and (archive / "jobs").is_dir(), "expected separate archive with scout/jobs")
            scan(archive, rows, gaps, pending, archive=True)
        bind_events(rows, pending, gaps)
        result = {"gaps": gaps}
        if action in ("record", "outcome"):
            key = normalize(text(args.get("url"))), day(args.get("applied"))
            require(key in rows, "no confirmed application")
            row = rows[key]
            if action == "record":
                require(key in seen, "no matching applied log")
                updates = {k: args[k] for k in (*DEFAULTS, "company", "title") if k in args}
                if any(row[k] != v for k, v in DEFAULTS.items()):
                    require(all(row[k] == v for k, v in updates.items()), "conflicting delivered record")
                row.update(updates)
                validate_row(row)
            else:
                require(args.get("outcome") in OUTCOMES, "invalid outcome")
                add_event(row, args["outcome"], args.get("date"))
            result["application"] = row
        # Stable order preserves previously recorded submissions within each day.
        ordered = sorted(rows.values(), key=lambda r: r["applied"])
        if action == "lookup":
            result.update(lookup(ordered, args, gaps))
        elif action == "select":
            result.update(select(ordered, args, gaps))
        elif action == "report":
            result.update(report(ordered, day(args.get("as_of", date.today().isoformat()))))
        else:
            result.update(count=len(rows), written=False)
            data = json.dumps({"schema_version": 1, "applications": ordered}, indent=2, sort_keys=True) + "\n"
            if write and rows and (not path.exists() or path.read_text(encoding="utf-8") != data):
                stage = Path(lock) / token
                stage.write_text(data, encoding="utf-8")
                require(owned(lock, token), "history lock lost")
                os.replace(stage, path)
                result["written"] = True
        return result
    finally:
        if write:
            release(lock, token)


if __name__ == "__main__":
    try:
        print(json.dumps(run(json.load(sys.stdin))))
    except (ValueError, OSError, Stop) as error:
        print(json.dumps({"history_error": str(error)}))
        sys.exit(1)
