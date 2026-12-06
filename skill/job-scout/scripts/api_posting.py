#!/usr/bin/env python3
"""Posting body, date and work model from one board-API job object.

The API leg of `job-scout/references/flows/flow-extract.md`. HTML becomes
ordered text that keeps headings, list items, links and section order.

stdin:  {"ats": "ashby" | "greenhouse" | "lever", "job": <raw api_evidence.job>}
stdout: {"posting": str | null, "jd_date": "YYYY-MM-DD" | "—",
         "work_model": "Remote" | "Hybrid" | "Onsite" | "—",
         "places": [{"label": str, "country": str}, ...]}
        `places`: every location the API prints for the job, in API order.
        `country` is that same location's structured address country when the
        address names a locality or region (a point place), else "".
        `posting` null: the description fields are absent or empty, so the
        caller opens the posting page.
or {"api_posting_error": "..."} with exit 1.
"""

import html
import json
import re
import sys
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import List, Optional

UNKNOWN = "—"
ATS = ("ashby", "greenhouse", "lever")
# The one timestamp per ATS that dates a posting; never Greenhouse `updated_at`.
DATE_FIELD = {"ashby": "publishedAt", "greenhouse": "first_published", "lever": "createdAt"}
# Greenhouse has no standard workplace field: these metadata names carry it.
GREENHOUSE_LABELS = ("workplace type", "work model", "position open to remote")
BLOCKS = {"p", "div", "section", "article", "ul", "ol", "table", "tr", "blockquote", "br"}


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: List[str] = []
        self.href: Optional[str] = None

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if re.fullmatch(r"h[1-6]", tag):
            self.out.append("\n\n### ")
        elif tag == "li":
            self.out.append("\n- ")
        elif tag in BLOCKS:
            self.out.append("\n")
        elif tag == "a":
            self.href = dict(attrs).get("href")

    def handle_endtag(self, tag: str) -> None:
        if re.fullmatch(r"h[1-6]", tag) or tag in BLOCKS:
            self.out.append("\n")
        elif tag == "a" and self.href:
            self.out.append(" ({0})".format(self.href))
            self.href = None

    def handle_data(self, data: str) -> None:
        self.out.append(re.sub(r"\s+", " ", data))


def to_text(markup: str) -> str:
    parser = _Text()
    parser.feed(markup)
    parser.close()
    lines = [line.strip() for line in "".join(parser.out).split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def posting(ats: str, job: dict) -> Optional[str]:
    if ats == "ashby":
        body = _text(job.get("descriptionPlain")) or to_text(_text(job.get("descriptionHtml")))
    elif ats == "greenhouse":
        body = to_text(html.unescape(_text(job.get("content"))))
    else:
        # Lever: `descriptionPlain` can hold only the opening paragraph, so the HTML goes first.
        parts = [to_text(_text(job.get("description"))) or _text(job.get("descriptionPlain"))]
        for entry in job.get("lists") or []:
            if isinstance(entry, dict):
                heading = _text(entry.get("text"))
                content = to_text(_text(entry.get("content")))
                parts.append("\n".join(p for p in ("### " + heading if heading else "", content) if p))
        parts.append(to_text(_text(job.get("additional"))) or _text(job.get("additionalPlain")))
        body = "\n\n".join(p for p in parts if p)
    return body or None


def jd_date(ats: str, job: dict) -> str:
    value = job.get(DATE_FIELD[ats])
    if isinstance(value, bool):
        return UNKNOWN
    if isinstance(value, (int, float)):  # Lever epoch milliseconds
        return datetime.fromtimestamp(value / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
    if isinstance(value, str) and re.match(r"\d{4}-\d{2}-\d{2}", value.strip()):
        return value.strip()[:10]
    return UNKNOWN


def _model(value: object) -> str:
    if value is True:
        return "Remote"
    word = re.sub(r"[^a-z]", "", value.lower()) if isinstance(value, str) else ""
    if word in ("remote", "true"):
        return "Remote"
    if word == "hybrid":
        return "Hybrid"
    if word in ("onsite", "office", "inoffice"):
        return "Onsite"
    return UNKNOWN


def work_model(ats: str, job: dict) -> str:
    if ats == "greenhouse":
        for entry in job.get("metadata") or []:
            if isinstance(entry, dict) and _text(entry.get("name")).lower() in GREENHOUSE_LABELS:
                return _model(entry.get("value"))
        return UNKNOWN
    if job.get("workplaceType") is not None:
        return _model(job["workplaceType"])  # Lever `unspecified` → —
    # Ashby: `isRemote` counts only when `workplaceType` is absent, and false never means onsite.
    if ats == "ashby" and job.get("isRemote") is True:
        return "Remote"
    return UNKNOWN


def _ashby_place(entry: dict) -> dict:
    address = entry.get("address") if isinstance(entry.get("address"), dict) else {}
    postal = address.get("postalAddress") if isinstance(address.get("postalAddress"), dict) else {}
    # A country with no locality or region is as likely the employer's as the place's.
    point = _text(postal.get("addressLocality")) or _text(postal.get("addressRegion"))
    return {"label": _text(entry.get("location")), "country": _text(postal.get("addressCountry")) if point else ""}


def places(ats: str, job: dict) -> List[dict]:
    if ats == "ashby":
        entries = [job] + [e for e in job.get("secondaryLocations") or [] if isinstance(e, dict)]
        found = [_ashby_place(entry) for entry in entries]
    elif ats == "greenhouse":
        location = job.get("location") if isinstance(job.get("location"), dict) else {}
        found = [{"label": _text(location.get("name")), "country": ""}]
    else:
        categories = job.get("categories") if isinstance(job.get("categories"), dict) else {}
        every = categories.get("allLocations")
        names = every if isinstance(every, list) and every else [categories.get("location")]
        found = [{"label": _text(name), "country": ""} for name in names]
    return [place for place in found if place["label"]]


def run(payload: object) -> dict:
    if not isinstance(payload, dict) or payload.get("ats") not in ATS or not isinstance(payload.get("job"), dict):
        raise ValueError("stdin must be {\"ats\": ashby|greenhouse|lever, \"job\": {...}}")
    ats, job = payload["ats"], payload["job"]
    return {"posting": posting(ats, job), "jd_date": jd_date(ats, job), "work_model": work_model(ats, job),
            "places": places(ats, job)}


def main() -> int:
    try:
        out = run(json.loads(sys.stdin.read()))
    except (ValueError, json.JSONDecodeError) as error:
        print(json.dumps({"api_posting_error": str(error)}))
        return 1
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
