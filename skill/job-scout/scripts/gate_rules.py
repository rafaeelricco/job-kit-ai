#!/usr/bin/env python3
"""The fixed gate drops and the eligibility verdict of `job-scout/references/flows/flow-gate.md`.

Work-model, `search_in`, and `exclude_hire_from` drops stay with the model. The model
also reads the JD for `include` / `exclude` labels and the `authorization` answer;
this script alone turns them into `eligibility` and a drop.

stdin:  {"rows": [{"url", "company", "seniority", "jd_date",
                   "work_model": "Remote" | "Hybrid" | "Onsite" | "—",
                   "places": [{"label", "country"}],  printed locations; `country` optional
                   "include": [label], "exclude": [label],  printed hire-from labels outside `places`
                   "authorization": "none" | "met" | "unmet" | "unknown"}, ...],
         "residence": <basics.yaml country>,
         "date_posted": <window>, "seniority": [ladder levels], "exclude_companies": [...],
         "now": "2026-10-22T12:00:00Z"}
stdout: {"rows": [{"url", "eligibility": "confirmed" | "incompatible" | "unknown",
                   "drop": null | "excluded" | "seniority" | "date" | "location" | "authorization",
                   "reason": str}, ...]} in input order, one per input row, `drop` first match
        in that order. `reason` explains the drop, else the eligibility.
        `drop` is "location" or "authorization" only when `eligibility` is "incompatible":
        printed text that does not resolve keeps the row "unknown", and "unknown" is never a drop.
or {"gate_error": "..."} with exit 1.
"""

import json
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone
from typing import Callable, List, Optional, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "job-store", "scripts"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "job-profile", "scripts"))
from geography import geography_payload  # noqa: E402
from roles import LADDER, level_allowed  # noqa: E402

Match = Callable[[str], Optional[bool]]

WORK_MODELS = ("Remote", "Hybrid", "Onsite", "—")
AUTHORIZATION = ("none", "met", "unmet", "unknown")
REMOTE = re.compile(r"(?i)\bremote\b")
ALTERNATIVES = re.compile(r"\s+or\s+|[/;|]")
CONJUNCTION = re.compile(r"\s+and\s+|\s*&\s*")
# A printed label that carves places out (`except US`) is an exclusion this script cannot read.
CARVE_OUT = re.compile(r"(?i)\b(except|excluding|excl|outside|not|non)\b")
EDGES = " ,-–—:"
WINDOWS = {"24_hours": 1, "week": 7, "month": 31, "all_time": None, "": None}


def window(date_posted: object) -> Optional[int]:
    """Days in the `date_posted` window; None is no bound.

    `all_time`, empty, or null → no bound. Anything else raises ValueError.
    """
    if date_posted is None:
        return None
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


def drop(row: dict, days: Optional[int], seniority: list, excluded: set, today: date) -> Tuple[Optional[str], str]:
    """(drop, reason) for the fixed rules; (None, "") when none fires."""
    company = row.get("company")
    if isinstance(company, str) and slug(company) and slug(company) in excluded:
        return "excluded", "company in exclude_companies"
    cell = row.get("seniority")
    # A `—`/null cell or an off-ladder word (lead, head) is not a drop.
    if isinstance(cell, str) and cell.strip() not in ("", "—") and not level_allowed(cell, seniority):
        return "seniority", "seniority {0} outside the kit levels".format(cell.strip())
    day = row.get("jd_date")
    if days is not None and isinstance(day, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        if date.fromisoformat(day) < today - timedelta(days=days):
            return "date", "jd_date {0} older than {1} days".format(day, days)
    return None, ""  # a blank date is not a drop


def matcher(residence: object) -> Match:
    """label → True | False | None (unresolved) for this residence, per `contract-geography.md`."""
    code, out = geography_payload({"country": residence})
    if code or out["country"] is None:
        raise ValueError("residence must be a country geography.py resolves")
    seen: dict = {}

    def match(label: str) -> Optional[bool]:
        if label not in seen:
            # A bare three-letter label is as likely a timezone or airport (EST, PHL) as a country code.
            if re.fullmatch(r"[A-Za-z]{3}", label.strip()) and label.strip().upper() != "USA":
                seen[label] = None
            else:
                seen[label] = geography_payload({"country": residence, "places": [label]})[1]["matches"][0]
        return seen[label]

    return match


def _pieces(segment: str, match: Match) -> List[str]:
    """`Europe and US` → both; a name that resolves whole (`Trinidad and Tobago`) stays whole."""
    if match(segment) is not None:
        return [segment]
    return [piece.strip() for piece in CONJUNCTION.split(segment) if piece.strip()]


def _city_country(segments: List[str], match: Match) -> bool:
    """`City, Country` / `City, State, Country`: only the last part resolves, and no earlier word does."""
    last = segments[-1]
    if len(segments) > 3 or match(last) is None:
        return False
    if len(last) == 2 and last.upper() != "US":  # `Wilmington, DE` is a state, whatever the residence code
        return False
    words = [word for segment in segments[:-1] for word in re.split(r"[\s-]+", segment) if word]
    return all(match(segment) is None for segment in segments[:-1]) and all(match(word) is None for word in words)


def labels(printed: str, match: Match) -> List[str]:
    """One printed location → the place labels it names.

    `Remote - Spain` / `Remote in Spain` → [Spain]; `Anywhere in France, Belgium` → [France, Belgium];
    `Europe or US` → [Europe, US]; `Toronto, Canada` → [Canada]; `London or Remote` → [London, Remote].
    A part that is only `Remote` stays a label, so it stays unresolved. A comma group is the
    country of a `City, Country` form only when nothing before the last part resolves;
    otherwise every part is a label, and an unresolved one keeps the row unknown.
    """
    out: List[str] = []
    for part in ALTERNATIVES.split(re.sub(r"[()]", " , ", printed)):
        if not part.strip(EDGES):
            continue
        text = re.sub(r"(?i)^(anywhere\s+)?in\s+", "", REMOTE.sub("", part).strip(EDGES))
        segments = [segment.strip(EDGES) for segment in text.split(",") if segment.strip(EDGES)]
        if not segments:
            out.append("Remote")
        elif len(segments) > 1 and _city_country(segments, match):
            out.append(segments[-1])
        else:
            out += [piece for segment in segments for piece in _pieces(segment, match)]
    return out


def _place(place: dict, match: Match) -> List[Tuple[str, Optional[bool]]]:
    printed = place["label"]
    found = [(label, match(label)) for label in labels(printed, match)]
    country = place.get("country")
    # A lone city the map does not know takes the same location's ATS country. Never a
    # `Remote` label or a list of alternatives: that address may be the employer's office.
    single = not REMOTE.search(printed) and not ALTERNATIVES.search(printed) and not CONJUNCTION.search(printed)
    if country and single and found and all(verdict is None for _, verdict in found):
        return [("{0} ({1})".format(printed.strip(), country), match(country))]
    return found


def eligibility(row: dict, match: Match) -> Tuple[str, Optional[str], str]:
    """(`eligibility`, drop, reason) per `job-profile/references/contracts/contract-geography.md`."""
    included: List[Tuple[str, Optional[bool]]] = []
    # A printed location is a hire-from place only for a remote or unstated work model;
    # an onsite or hybrid office address is not evidence about residence.
    if row.get("work_model") in (None, "Remote", "—"):
        for place in row.get("places") or []:
            included += _place(place, match)
    included += [(label, match(label)) for printed in row.get("include") or [] for label in labels(printed, match)]
    excluded = [(label, match(label)) for printed in row.get("exclude") or [] for label in labels(printed, match)]
    excluded += [(label, None) for label, _ in included if CARVE_OUT.search(label)]
    included = [(label, verdict) for label, verdict in included if not CARVE_OUT.search(label)]
    authorization = row.get("authorization") or "none"

    def names(pairs: list, verdict: Optional[bool]) -> str:
        return ", ".join(dict.fromkeys(label for label, found in pairs if found is verdict))

    if names(excluded, True):
        return "incompatible", "location", "excludes " + names(excluded, True)
    if authorization == "unmet":
        return "incompatible", "authorization", "explicit authorization requirement unmet"
    if names(included, True):
        if names(excluded, None):
            return "unknown", None, "unresolved exclusion: " + names(excluded, None)
        if authorization == "unknown":
            return "unknown", None, "authorization unresolved"
        return "confirmed", None, "hires in " + names(included, True)
    if included and not names(included, None):
        return "incompatible", "location", "hires in " + names(included, False)
    if names(included, None):
        return "unknown", None, "unresolved: " + names(included, None)
    if authorization == "unknown":
        return "unknown", None, "authorization unresolved"
    return "unknown", None, "no hiring location printed"


def _strings(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def check(row: object) -> dict:
    if not isinstance(row, dict):
        raise ValueError("every row must be an object")
    if row.get("work_model") is not None and row["work_model"] not in WORK_MODELS:
        raise ValueError("work_model must be one of: " + ", ".join(WORK_MODELS))
    places = row.get("places") or []
    if not isinstance(places, list) or not all(
            isinstance(place, dict) and isinstance(place.get("label"), str)
            and isinstance(place.get("country") or "", str) for place in places):
        raise ValueError("places must be an array of {label, country} with string values")
    if not _strings(row.get("include") or []) or not _strings(row.get("exclude") or []):
        raise ValueError("include and exclude must be arrays of strings")
    if (row.get("authorization") or "none") not in AUTHORIZATION:
        raise ValueError("authorization must be one of: " + ", ".join(AUTHORIZATION))
    return row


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
    match = matcher(payload.get("residence"))
    excluded = {slug(e) for e in excludes if slug(e)}
    rows = []
    for row in payload["rows"]:
        verdict, eligibility_drop, eligibility_reason = eligibility(check(row), match)
        fixed, fixed_reason = drop(row, days, seniority, excluded, now.date())
        rows.append({"url": row.get("url"), "eligibility": verdict, "drop": fixed or eligibility_drop,
                     "reason": fixed_reason if fixed else eligibility_reason})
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
