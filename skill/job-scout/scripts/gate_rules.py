#!/usr/bin/env python3
"""The fixed gate drops of `job-scout/references/flows/flow-gate.md`.

Judgment drops (location, work model, authorization) stay with the model; this
decides only what the same input always decides the same way.

stdin:  {"rows": [{"url", "company", "seniority", "jd_date"}, ...],
         "date_posted": <window>, "seniority": [ladder levels], "exclude_companies": [...],
         "now": "2026-10-22T12:00:00Z"}
stdout: {"rows": [{"url", "drop": null | "excluded" | "seniority" | "date"}, ...]} in input order,
        first match in that order,
or {"gate_error": "..."} with exit 1.
"""

import json
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone
from typing import Optional

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "job-store", "scripts"))
from roles import LADDER, level_allowed  # noqa: E402

WINDOWS = {"24_hours": 1, "week": 7, "month": 31, "all_time": None, "": None}


def window(date_posted: object) -> Optional[int]:
    """Days in the `date_posted` window; None is no bound.

    A legacy bool map reads as its one true key; `all_time`, empty, `false`,
    null, or a map with no true key → no bound. Anything else raises ValueError.
    """
    if date_posted is None or date_posted is False:
        return None
    if isinstance(date_posted, dict):
        date_posted = next((k for k, v in date_posted.items() if v is True), "")
    if not isinstance(date_posted, str) or date_posted not in WINDOWS:
        raise ValueError("date_posted must be one of 24_hours, week, month, all_time or empty")
    return WINDOWS[date_posted]


def parse_now(value: object) -> datetime:
    """The run's ISO-8601 timestamp, the same forms `collect.py` takes (`Z`, an offset, fractional seconds), in UTC."""
    try:
        parsed = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("now must be an ISO-8601 timestamp")
    return parsed.astimezone(timezone.utc) if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def slug(text: str) -> str:
    """Dossier filename slug (schema-dossier "Filename"): lowercased, non-alphanumeric runs → `-`, trimmed."""
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def drop(row: dict, days: Optional[int], seniority: list, excluded: set, today: date) -> Optional[str]:
    company = row.get("company")
    if isinstance(company, str) and slug(company) and slug(company) in excluded:
        return "excluded"
    cell = row.get("seniority")
    # A `—`/null cell or an off-ladder word (lead, head) is not a drop.
    if isinstance(cell, str) and cell.strip() not in ("", "—") and not level_allowed(cell, seniority):
        return "seniority"
    day = row.get("jd_date")
    if days is not None and isinstance(day, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        if date.fromisoformat(day) < today - timedelta(days=days):
            return "date"
    return None  # a blank date is not a drop


def run(payload: object) -> dict:
    if not isinstance(payload, dict) or not isinstance(payload.get("rows"), list):
        raise ValueError("stdin must be an object with a rows array")
    days = window(payload.get("date_posted"))
    seniority = payload.get("seniority") or []
    if not isinstance(seniority, list) or not all(s in LADDER for s in seniority):
        raise ValueError("seniority must be an array of: " + ", ".join(LADDER))
    excludes = payload.get("exclude_companies") or []
    if not isinstance(excludes, list) or not all(isinstance(e, str) for e in excludes):
        raise ValueError("exclude_companies must be an array of strings")
    now = parse_now(payload.get("now"))
    excluded = {slug(e) for e in excludes if slug(e)}
    rows = []
    for row in payload["rows"]:
        if not isinstance(row, dict):
            raise ValueError("every row must be an object")
        rows.append({"url": row.get("url"), "drop": drop(row, days, seniority, excluded, now.date())})
    return {"rows": rows}


def main() -> int:
    try:
        out = run(json.loads(sys.stdin.read()))
    except (ValueError, json.JSONDecodeError) as error:
        print(json.dumps({"gate_error": str(error)}))
        return 1
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
