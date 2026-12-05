#!/usr/bin/env python3
"""Classify each match into a fit level with quoted reasons.

stdin: ``{"candidate", "jobs", "matches", "postings"?}`` where ``postings`` maps
a JobProfile url to the posting text it was extracted from. stdout: one row per
match with ``level`` and ``reasons``, or a per-row ``score_error``. No number is
computed: cells are evidence codes read by ``classify``
(``references/contracts/contract-match.md`` "Fit levels").
"""

import json
import re
import sys
from collections import Counter
from copy import deepcopy
from dataclasses import replace
from typing import Callable, Dict, FrozenSet, Mapping, Optional, Sequence, Tuple

from models import (
    COMPUTED,
    CandidateProfile,
    EvidenceDrop,
    JobProfile,
    Level,
    MatchResult,
    ScoreBreakdown,
    StackScore,
    held_preferred,
    held_terms,
    holder,
    stack_score,
)


# Legal range of each evidence cell. Points are evidence codes read by
# `classify`; nothing sums or averages them.
CEILINGS = {
    "primary_stack": 25,
    "experience": 20,
    "seniority": 15,
    "role_type": 15,
    "location": 10,
    "domain": 5,
    "language": 5,
    "preferences": 5,
}
# The only codes a worker cell may carry (contract-match.md "Evidence cells");
# `classify` tests exact codes, so anything else is a row error, not a pass.
CODES = {
    "seniority": frozenset((0, 8, 15)),
    "location": frozenset((0, 5, 10)),
    "domain": frozenset((0, 5)),
    "language": frozenset((0, 5)),
    "preferences": frozenset((0, 5)),
}
MINOR = ("location", "domain", "language", "preferences")
EXPERIENCE_MET, EXPERIENCE_SHORT = 20, 10
SENIORITY_EXACT, SENIORITY_ONE_STEP = 15, 8
ROLE_HELD = 15
LOCATION_FULL = 10
DERIVED = ("primary_stack", "experience", "role_type")


def require_integer(name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name}: must be an integer, got {value!r}")
    return value


def cell_value(name: str, cell: object) -> Optional[int]:
    """Validate one evidence cell; ``None`` means no evidence (contract ``—``).

    Primary stack returns its held count; ``classify`` never reads it, but a
    malformed cell is still a row error.
    """
    if cell is None:
        return None
    if name == "primary_stack":
        if isinstance(cell, StackScore):
            held, required = cell.held, cell.required
        elif isinstance(cell, dict):
            held = require_integer("primary_stack.held", cell.get("held"))
            required = require_integer("primary_stack.required", cell.get("required"))
        else:
            raise ValueError("primary_stack: cell must carry held/required counts")
        if required < 1:
            raise ValueError("primary_stack.required must be at least 1")
        if not 0 <= held <= required:
            raise ValueError("primary_stack.held must be between 0 and required")
        return held
    points = require_integer(f"{name}: cell", cell)
    if not 0 <= points <= CEILINGS[name]:
        raise ValueError(f"{name}: {points} outside 0..{CEILINGS[name]}")
    if name in CODES and points not in CODES[name]:
        allowed = "/".join(str(code) for code in sorted(CODES[name]))
        raise ValueError(f"{name}: {points} is not a contract code ({allowed})")
    return points


def cell_values(breakdown: ScoreBreakdown) -> Dict[str, Optional[int]]:
    return {name: cell_value(name, getattr(breakdown, name)) for name in CEILINGS}


def experience_points(
    candidate_years: Optional[int], job_years: Optional[str]
) -> Optional[int]:
    """The first one- or two-digit integer in the job token is its floor."""
    if candidate_years is None or job_years is None:
        return None
    match = re.search(r"\b\d{1,2}\b", str(job_years))
    if match is None:
        return None
    return EXPERIENCE_MET if candidate_years >= int(match.group()) else EXPERIENCE_SHORT


def _words(text: object) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip()


def role_type_points(title: str, roles: Sequence[str]) -> Optional[int]:
    """Match a candidate role as whole normalized words within the job title."""
    if not roles:
        return None
    haystack = f" {_words(title)} "
    hit = any(f" {_words(role)} " in haystack for role in roles if _words(role))
    return ROLE_HELD if hit else 0


def derive(
    breakdown: ScoreBreakdown,
    candidate: CandidateProfile,
    job: JobProfile,
) -> ScoreBreakdown:
    """Return comparison-defined cells; code wins over worker values."""
    return replace(
        breakdown,
        primary_stack=stack_score(candidate, job),
        experience=experience_points(candidate.years_experience, job.years_experience),
        role_type=role_type_points(job.title, candidate.roles),
    )


def fold(text: str) -> str:
    """Whitespace-folded text: the only normalization a verbatim quote gets."""
    return " ".join(text.split())


def quote_in(quote: object, sources: Optional[Sequence[str]]) -> bool:
    """The quote is verbatim inside one source: never across two of them."""
    if not sources or not isinstance(quote, str) or not fold(quote):
        return False
    return any(fold(quote) in fold(source) for source in sources)


def terms(values: Sequence[str]) -> Tuple[str, ...]:
    """Non-blank terms, first spelling kept, duplicates dropped by casefold."""
    seen, kept = set(), []
    for term in values:
        key = term.strip().casefold()
        if key and key not in seen:
            seen.add(key)
            kept.append(term)
    return tuple(kept)


def names(quote: str, term: str) -> bool:
    """The quote names the term as a whole token: `Go` is not in `Good`."""
    pattern = r"(?<![\w])" + re.escape(fold(term).casefold()) + r"(?![\w])"
    return re.search(pattern, fold(quote).casefold()) is not None


def verified_quotes(job: JobProfile, posting: Optional[Sequence[str]]) -> FrozenSet[str]:
    """Requirement terms whose quote names the term and is verbatim in the posting.

    No posting supplied → nothing is verified, so nothing reaches Strong.
    """
    return frozenset(
        term
        for term in terms(job.required_skills + job.preferred_skills)
        if quote_in(job.quotes.get(term), posting) and names(job.quotes[term], term)
    )


def keep_risks(row: MatchResult, posting: Optional[Sequence[str]]) -> MatchResult:
    """Keep only ``{text, quote}`` risks whose quote is verbatim in the posting."""
    kept, dropped = [], []
    for item in row.risks or ():
        ok = (
            isinstance(item, dict)
            and isinstance(item.get("text"), str)
            and bool(item["text"].strip())
            and quote_in(item.get("quote"), posting)
        )
        (kept if ok else dropped).append(item)
    updates: Dict[str, object] = {"risks": tuple(kept)}
    if dropped:
        updates["evidence_dropped"] = tuple(EvidenceDrop("risks", item) for item in dropped)
    return replace(row, **updates)


def misses(cells: Mapping[str, Optional[int]], job: JobProfile, held: Sequence[str]) -> int:
    """Required skills not held directly, plus one when printed years are short."""
    return sum(1 for term in terms(job.required_skills) if term not in held) + (
        1 if cells["experience"] == EXPERIENCE_SHORT else 0
    )


def classify(
    cells: Mapping[str, Optional[int]],
    job: JobProfile,
    held: Sequence[str],
    held_pref: Sequence[str],
    quoted: FrozenSet[str],
    risks: Sequence[object],
) -> Level:
    """contract-match.md "Fit levels", checked top-down; the first match wins."""
    core = (cells["seniority"], cells["experience"], cells["role_type"])
    if not terms(job.required_skills) or all(cell is None for cell in core):
        return "insufficient_info"
    missed = misses(cells, job, held)
    role_miss = cells["role_type"] == 0
    if (
        cells["seniority"] == 0
        or missed >= 2
        or (role_miss and (missed == 1 or cells["seniority"] == SENIORITY_ONE_STEP))
    ):
        return "low"
    if (
        missed == 1
        or role_miss
        or cells["seniority"] == SENIORITY_ONE_STEP
        or risks
        or any(term not in quoted for term in terms(held))
    ):
        return "medium"
    perfect = (
        cells["experience"] == EXPERIENCE_MET
        and cells["seniority"] == SENIORITY_EXACT
        and cells["role_type"] == ROLE_HELD
        and len(terms(held_pref)) == len(terms(job.preferred_skills))
        and cells["location"] in (LOCATION_FULL, None)
        and all(cells[name] != 0 for name in MINOR)
    )
    return "perfect_fit" if perfect else "strong"


def reasons(
    candidate: CandidateProfile,
    job: JobProfile,
    quoted: FrozenSet[str],
    risks: Sequence[object],
    cells: Mapping[str, Optional[int]],
) -> Dict[str, Tuple[Mapping[str, object], ...]]:
    """Held and missing must-haves with their verified posting quotes, the
    experience / seniority / role-type codes that lowered the level, and risks."""

    def quote(term: str) -> Optional[str]:
        return job.quotes[term] if term in quoted else None

    required = terms(job.required_skills)
    held = tuple(
        {"term": term, "quote": quote(term), "profile": holder(candidate, term)}
        for term in required
        if holder(candidate, term) is not None
    )
    missing = tuple(
        {"term": term, "quote": quote(term)}
        for term in required
        if holder(candidate, term) is None
    )
    factors = tuple(
        {"factor": name, "code": cells[name], "printed": printed}
        for name, lowered, printed in (
            ("experience", cells["experience"] == EXPERIENCE_SHORT, job.years_experience),
            ("seniority", cells["seniority"] in (0, SENIORITY_ONE_STEP), job.seniority),
            ("role_type", cells["role_type"] == 0, job.title),
        )
        if lowered
    )
    # insufficient_info: name the evidence that is absent (contract "Reasons").
    if not required:
        factors += ({"factor": "required_skills", "code": None, "printed": None},)
    core = (("seniority", job.seniority), ("experience", job.years_experience), ("role_type", job.title))
    if all(cells[name] is None for name, _ in core):
        factors += tuple({"factor": name, "code": None, "printed": printed} for name, printed in core)
    return {
        "held": held,
        "missing": missing,
        "factors": factors,
        "risks": tuple(deepcopy(dict(item)) for item in risks if isinstance(item, dict)),
    }


def score_with_profiles(
    row: MatchResult,
    candidate: CandidateProfile,
    job: Optional[JobProfile],
    posting: Optional[str] = None,
) -> MatchResult:
    """Derive the comparison cells, verify quotes, and classify one row."""
    if job is None:
        raise ValueError("no JobProfile for this url")
    if posting is not None and not isinstance(posting, str):
        raise ValueError("posting must be a string")
    # The title is posting text a quote may come from (a stack named only there),
    # checked as its own source so no quote spans the title/body boundary.
    sources = None if posting is None else tuple(s for s in (job.title, posting) if s)
    derived = keep_risks(
        replace(row, score_breakdown=derive(row.score_breakdown, candidate, job)),
        sources,
    )
    cells = cell_values(derived.score_breakdown)
    quoted = verified_quotes(job, sources)
    risks = derived.risks or ()
    level = classify(
        cells, job, held_terms(candidate, job), held_preferred(candidate, job), quoted, risks
    )
    return replace(derived, level=level, reasons=reasons(candidate, job, quoted, risks, cells))


def _safe(operation: Callable[[], MatchResult], source: object) -> Dict[str, object]:
    """Return a row-local score error without mutating the source value."""
    try:
        return operation().to_json()
    except ValueError as error:
        # An error row echoes the input minus classifier/retired keys, so a
        # forged `level` or old `match_score` never reaches stdout.
        output = (
            {k: deepcopy(v) for k, v in source.items() if k not in COMPUTED}
            if isinstance(source, dict)
            else {}
        )
        output["score_error"] = str(error)
        return output


def score_all(payload: object) -> Sequence[Dict[str, object]]:
    if not isinstance(payload, dict):
        raise ValueError("stdin must be a candidate/jobs/matches object")
    candidate_source = payload.get("candidate")
    jobs_source = payload.get("jobs")
    matches = payload.get("matches")
    postings = payload.get("postings")
    if postings is None:
        postings = {}
    if (
        not isinstance(candidate_source, dict)
        or not isinstance(jobs_source, list)
        or not isinstance(matches, list)
    ):
        raise ValueError("payload needs candidate (object), jobs (array), matches (array)")
    if not isinstance(postings, dict):
        raise ValueError("postings must be an object of url → posting text")

    candidate = CandidateProfile.from_json(candidate_source)
    # A malformed job fails only the rows that point at it, never the batch.
    parsed, broken = [], {}
    for item in jobs_source:
        if not isinstance(item, dict):
            continue
        try:
            parsed.append(JobProfile.from_json(item))
        except ValueError as error:
            url = item.get("url")
            if isinstance(url, str):
                broken[url] = str(error)
    counts = Counter([job.url for job in parsed] + list(broken))
    by_url = {job.url: job for job in parsed if counts[job.url] == 1}
    duplicates = frozenset(url for url, n in counts.items() if n > 1)

    def operation(source: object) -> MatchResult:
        url = source.get("url") if isinstance(source, dict) else None
        if isinstance(url, str) and url in duplicates:
            raise ValueError("duplicate JobProfile url")
        if isinstance(url, str) and url in broken:
            raise ValueError(broken[url])
        job = by_url.get(url) if isinstance(url, str) else None
        if job is None:
            raise ValueError("no JobProfile for this url")
        row = MatchResult.from_json(source, ignored_breakdown=DERIVED)
        return score_with_profiles(row, candidate, job, postings.get(url))

    return [_safe(lambda row=row: operation(row), row) for row in matches]


def write_json(value: object, indent: Optional[int] = 2) -> None:
    """UTF-8 on every platform: Windows pipes default to the ANSI code page."""
    sys.stdout.buffer.write(json.dumps(value, indent=indent, ensure_ascii=False).encode("utf-8"))


def main() -> int:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
        output = score_all(payload)
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as error:
        write_json({"score_error": str(error)}, indent=None)
        sys.stdout.buffer.write(b"\n")
        return 1
    write_json(output)
    sys.stdout.buffer.write(b"\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
