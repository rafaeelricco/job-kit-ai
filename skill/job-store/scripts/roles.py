"""Role slugs (`positions`) and seniority levels (`seniority`) for job_search.yaml.

Shared by job-search collectors and job-match scoring. A role slug is lowercase
words joined by `-`, with no level word (`fullstack-engineer`). A title matches
a slug when a run of consecutive title words, glued together, equals the slug
without hyphens, so `Full-Stack`, `Full Stack`, and `Fullstack` all match
`fullstack-engineer`.
"""
import re
from typing import List, Optional, Sequence, Set

LADDER = ("intern", "junior", "mid", "senior", "staff", "principal")  # contract-match Seniority ladder
LEVEL_WORDS = {
    "intern": "intern", "internship": "intern",
    "junior": "junior", "jr": "junior", "entry": "junior", "graduate": "junior", "associate": "junior",
    "mid": "mid", "intermediate": "mid", "ii": "mid",
    "senior": "senior", "sr": "senior",
    "staff": "staff",
    "principal": "principal",
}  # lead, head, iii, … are off the ladder → unknown
NOT_LEVEL_BEFORE = {
    "mid": {"market", "size", "sized", "stage", "cap", "tier"},
    "associate": {"director", "vp"},
}  # Mid-Market, Mid-size, Associate Director: the next word makes it a compound, not a level
ACRONYMS = {"ai", "ml", "qa", "ui", "ux", "ios", "api", "sre", "llm"}
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def words(text: str) -> List[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def is_slug(value: str) -> bool:
    return bool(SLUG.match(value)) and not any(w in LEVEL_WORDS for w in value.split("-"))


def role_match(title: str, slugs: Sequence[str]) -> Optional[str]:
    """First slug (file order) whose words, glued, equal a run of consecutive title words glued together.

    Free text works too (`Senior Software Engineer`): any word-sequence match is also a glued match."""
    tokens = words(title)
    for slug in slugs:
        want = "".join(words(slug))
        if not want:
            continue
        for i in range(len(tokens)):
            glued = ""
            for token in tokens[i:]:
                glued += token
                if glued == want:
                    return slug
                if not want.startswith(glued):
                    break
    return None


def levels(text: str) -> Set[str]:
    tokens = words(text)
    return {
        LEVEL_WORDS[t]
        for t, after in zip(tokens, tokens[1:] + [""])
        if t in LEVEL_WORDS and after not in NOT_LEVEL_BEFORE.get(t, ())
    }


def level_allowed(text: str, seniority: Sequence[str]) -> bool:
    """Empty seniority → any. No ladder word in text → unknown → allowed."""
    found = levels(text)
    return not seniority or not found or bool(found & set(seniority))


def constraints_error(positions: object, seniority: object) -> Optional[str]:
    if not isinstance(positions, list) or not all(isinstance(p, str) and is_slug(p) for p in positions):
        return "positions must be an array of role slugs (lowercase-hyphenated, no level words)"
    if not isinstance(seniority, list) or not all(s in LADDER for s in seniority):
        return "seniority must be an array of: " + ", ".join(LADDER)
    return None


def phrase(slug: str) -> str:
    return slug.replace("-", " ")


def display(slug: str) -> str:
    return " ".join(w.upper() if w in ACRONYMS else w.capitalize() for w in slug.split("-"))
