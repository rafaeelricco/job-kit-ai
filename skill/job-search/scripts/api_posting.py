#!/usr/bin/env python3
"""Posting body and structured facts from one board-API job object.

The API leg of `job-search/references/flows/flow-extract.md`, and the one reader
of Ashby, Greenhouse and Lever job field names: `collect.py` calls `facts` on
every job it keeps. HTML becomes ordered text that keeps headings, list items,
links and section order.

`facts(ats, job)` never raises on a wrongly typed field and returns
  {"posting": str | None,            None: no description, the caller opens the posting page
   "jd_date": "YYYY-MM-DD" | "—",
   "work_model": "Remote" | "Hybrid" | "Onsite" | "—",
   "workplace_type": str | "—",     the API's own workplace word
   "is_remote": bool | None,         Ashby `isRemote`; None elsewhere
   "places": [{"label": str, "country": str}, ...],
                                     every location the API prints, in API order; `country` is that
                                     location's structured address country when the address names a
                                     locality or region (a point place), else ""
   "employment_type": str | "—",
   "compensation": str | "—",
   "apply_url": "https://…" | "—"}   normalized per `job-store/scripts/normalize_url.py`
Every string is one line with collapsed whitespace, except `posting`.
"""

import html
import math
import os
import re
import sys
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import List, Optional

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "job-store", "scripts"))
from normalize_url import normalize  # noqa: E402  one home for the URL normalize rules

UNKNOWN = "—"
ATS = ("ashby", "greenhouse", "lever")
# The one timestamp per ATS that dates a posting; never Greenhouse `updated_at`.
DATE_FIELD = {"ashby": "publishedAt", "greenhouse": "first_published", "lever": "createdAt"}
# Greenhouse has no standard workplace field: these metadata names carry it.
GREENHOUSE_LABELS = ("workplace type", "work model", "position open to remote")
GREENHOUSE_EMPLOYMENT_LABELS = ("employment type",)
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


def _line(value: object) -> str:
    """A printed value on one line; "" when it is not a string."""
    return " ".join(value.split()) if isinstance(value, str) else ""


def _dict(value: object) -> dict:
    return value if isinstance(value, dict) else {}


def _list(value: object) -> list:
    return value if isinstance(value, list) else []


def posting(ats: str, job: dict) -> Optional[str]:
    if ats == "ashby":
        body = _text(job.get("descriptionPlain")) or to_text(_text(job.get("descriptionHtml")))
    elif ats == "greenhouse":
        body = to_text(html.unescape(_text(job.get("content"))))
    else:
        # Lever: `descriptionPlain` can hold only the opening paragraph, so the HTML goes first.
        parts = [to_text(_text(job.get("description"))) or _text(job.get("descriptionPlain"))]
        for entry in _list(job.get("lists")):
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
        try:
            return datetime.fromtimestamp(value / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
        except (OverflowError, OSError, ValueError):
            return UNKNOWN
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


def _greenhouse_metadata(job: dict, labels: tuple) -> object:
    for entry in _list(job.get("metadata")):
        if isinstance(entry, dict) and _text(entry.get("name")).lower() in labels:
            return entry.get("value")
    return None


def work_model(ats: str, job: dict) -> str:
    if ats == "greenhouse":
        return _model(_greenhouse_metadata(job, GREENHOUSE_LABELS))
    if job.get("workplaceType") is not None:
        return _model(job["workplaceType"])  # Lever `unspecified` → —
    # Ashby: `isRemote` counts only when `workplaceType` is absent, and false never means onsite.
    if ats == "ashby" and job.get("isRemote") is True:
        return "Remote"
    return UNKNOWN


def workplace_type(ats: str, job: dict) -> str:
    value = _greenhouse_metadata(job, GREENHOUSE_LABELS) if ats == "greenhouse" else job.get("workplaceType")
    return _line(value) or UNKNOWN


def _ashby_place(entry: dict) -> dict:
    postal = _dict(_dict(entry.get("address")).get("postalAddress"))
    # A country with no locality or region is as likely the employer's as the place's.
    point = _text(postal.get("addressLocality")) or _text(postal.get("addressRegion"))
    return {"label": _line(entry.get("location")), "country": _line(postal.get("addressCountry")) if point else ""}


def places(ats: str, job: dict) -> List[dict]:
    if ats == "ashby":
        entries = [job] + [e for e in _list(job.get("secondaryLocations")) if isinstance(e, dict)]
        found = [_ashby_place(entry) for entry in entries]
    elif ats == "greenhouse":
        found = [{"label": _line(_dict(job.get("location")).get("name")), "country": ""}]
    else:
        categories = _dict(job.get("categories"))
        names = _list(categories.get("allLocations")) or [categories.get("location")]
        found = [{"label": _line(name), "country": ""} for name in names]
    return [place for place in found if place["label"]]


def employment_type(ats: str, job: dict) -> str:
    if ats == "ashby":
        value = job.get("employmentType")
    elif ats == "greenhouse":
        value = _greenhouse_metadata(job, GREENHOUSE_EMPLOYMENT_LABELS)
    else:
        value = _dict(job.get("categories")).get("commitment")
    return _line(value) or UNKNOWN


def _amount(value: object) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return ""
    try:
        if isinstance(value, float):
            if not math.isfinite(value):
                return ""
            return str(int(value)) if value == int(value) else str(value)
        return str(value)
    except (OverflowError, ValueError):  # an integer past the interpreter's digit limit
        return ""


def compensation(ats: str, job: dict) -> str:
    if ats == "ashby":
        pay = _dict(job.get("compensation"))
        return (_line(pay.get("compensationTierSummary")) or _line(pay.get("scrapeableCompensationSalarySummary"))
                or UNKNOWN)
    if ats == "lever":
        printed = _line(job.get("salaryDescriptionPlain"))
        if printed:
            return printed
        pay = _dict(job.get("salaryRange"))
        low, high = _amount(pay.get("min")), _amount(pay.get("max"))
        if low and high:
            return " ".join(part for part in (low + "–" + high, _line(pay.get("currency")),
                                              _line(pay.get("interval"))) if part)
    return UNKNOWN  # the Greenhouse board route carries no pay


def apply_url(ats: str, job: dict) -> str:
    value = job.get("applyUrl") if ats in ("ashby", "lever") else None
    if not isinstance(value, str) or not re.fullmatch(r"https?://\S+", value):
        return UNKNOWN
    try:
        # Store identity form: no tracker, no fragment, no apply-step suffix.
        return normalize(value)
    except ValueError:
        return UNKNOWN


def facts(ats: str, job: dict) -> dict:
    remote = job.get("isRemote") if ats == "ashby" else None
    return {
        "posting": posting(ats, job),
        "jd_date": jd_date(ats, job),
        "work_model": work_model(ats, job),
        "workplace_type": workplace_type(ats, job),
        "is_remote": remote if isinstance(remote, bool) else None,
        "places": places(ats, job),
        "employment_type": employment_type(ats, job),
        "compensation": compensation(ats, job),
        "apply_url": apply_url(ats, job),
    }
