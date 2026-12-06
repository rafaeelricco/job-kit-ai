#!/usr/bin/env python3
"""Decide the tailored Headline text and the package file stem.

decide: stdin {"posting_title": str, "positions": [slug], "experience_positions": [str],
               "has_marker": bool}
        stdout {"headline": str | null, "reason": str, "slug": str | null}
        A null headline keeps the base `% headline` line byte-for-byte. reason is one of
        no_marker, ladder, separator, no_slug, match.
stem:   argv NAME TITLE -> stdout "{Name}_{Title}_Resume"
Bad input -> stdout {"error": str}, exit 2.
"""
import json
import re
import sys

# A level word means the posting asks for a rung the base Headline may not claim.
LADDER = (
    "staff", "lead", "principal", "head", "director", "manager", "architect", "chief",
    "vp", "president", "founding", "distinguished", "fellow", "expert", "level",
)
LADDER_RE = re.compile(r"\b(?:" + "|".join(LADDER) + r")\b", re.IGNORECASE)
DIGIT_RE = re.compile(r"\d")
# Uppercase I-XXXIX as its own token; lowercase too when two letters or more ("ii", "xii").
_ROMAN = r"(?<![A-Za-z])(?=[IVX])X{0,3}(?:IX|IV|V?I{0,3})(?![A-Za-z])"
ROMAN_RE = re.compile(_ROMAN)
ROMAN_LOWER_RE = re.compile(r"(?<![A-Za-z])(?=[ivx]{2})x{0,3}(?:ix|iv|v?i{0,3})(?![A-Za-z])")
INNER_PAREN_RE = re.compile(r"\([^()]*\)")
OPEN_PAREN_RE = re.compile(r"\(.*$")
CUT_RE = re.compile(r",|\s[-–—|]\s")
LEFTOVER_RE = re.compile(r"[/&:@]")
SENIOR_RE = re.compile(r"^(?:senior\s+|sr\.\s*|sr\s+)", re.IGNORECASE)


def _glue(text):
    return "".join(ch for ch in text.casefold() if ch.isalnum())


def decide(posting_title, positions, experience_positions, has_marker):
    """Return (headline or None, reason, matched slug or None)."""
    if not has_marker:
        return None, "no_marker", None
    if any(rule.search(posting_title) for rule in (LADDER_RE, DIGIT_RE, ROMAN_RE, ROMAN_LOWER_RE)):
        return None, "ladder", None
    remainder = CUT_RE.split(posting_title, maxsplit=1)[0]
    previous = None
    while previous != remainder:
        previous, remainder = remainder, INNER_PAREN_RE.sub(" ", remainder)
    remainder = OPEN_PAREN_RE.sub(" ", remainder)
    remainder = " ".join(remainder.split())
    if LEFTOVER_RE.search(remainder):
        return None, "separator", None
    stripped = SENIOR_RE.sub("", remainder, count=1)
    had_senior = stripped != remainder
    glued = _glue(stripped)
    slug = next((s for s in positions if glued and _glue(s) == glued), None)
    if slug is None:
        return None, "no_slug", None
    senior = had_senior and any("Senior" in p for p in experience_positions)
    return ("Senior " + stripped) if senior else stripped, "match", slug


def slugify(text):
    """Letters and digits stay; every other run becomes one `_`; edges stripped."""
    out, gap = [], False
    for ch in text:
        if ch.isalnum():
            if gap and out:
                out.append("_")
            out.append(ch)
            gap = False
        else:
            gap = True
    return "".join(out)


def stem(name, title):
    return "{}_{}_Resume".format(slugify(name), slugify(title))


def _fail(message):
    print(json.dumps({"error": message}))
    return 2


def main(argv):
    if len(argv) == 4 and argv[1] == "stem":
        print(stem(argv[2], argv[3]))
        return 0
    if len(argv) != 2 or argv[1] != "decide":
        return _fail("usage: headline.py decide < input.json | headline.py stem NAME TITLE")
    try:
        data = json.load(sys.stdin)
        title = data["posting_title"]
        positions = data.get("positions", [])
        experience = data.get("experience_positions", [])
        has_marker = data.get("has_marker", False)
        if not isinstance(title, str) or not isinstance(has_marker, bool):
            raise TypeError("posting_title must be a string and has_marker a boolean")
        if not all(isinstance(v, list) and all(isinstance(x, str) for x in v)
                   for v in (positions, experience)):
            raise TypeError("positions and experience_positions must be lists of strings")
        headline, reason, slug = decide(title, positions, experience, has_marker)
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        return _fail("invalid input: {}".format(error))
    print(json.dumps({"headline": headline, "reason": reason, "slug": slug}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
