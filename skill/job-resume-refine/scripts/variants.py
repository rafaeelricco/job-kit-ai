#!/usr/bin/env python3
"""Pick approved whole-bullet variants and the in-role bullet order.

stdin {
  "roles": [{"company": str, "date": str,
             "bullets": [{"id": str, "visible": str,
                          "spelled_numbers": [str]}]}],    # frozen base inventory, base order
  "variants": [{"company": str, "date": str, "replaces": str,
                "visible": str, "process_count": bool,
                "spelled_numbers": [str]}],                   # experiences.yml cv_variants, file order
  "required_terms": [str],     # supported required posting terms
  "never_say": [str],
  "verified_numbers": [str]    # kind: outcome impact_numbers whose verified is not "unverified"
}
`visible` is the bullet text with its item macro stripped. `process_count` is the
model's reading of whether the variant prints a process count (PRs, commits, lines).
`spelled_numbers` (variant or base bullet) lists numbers printed in words, as digits
("three" -> "3"); write `verified_numbers` entries in digits too.
A number is a digit run not glued to a preceding letter, so "S3", "P99", and "ES2015"
are names, not numbers.
A `never_say` phrase hits when it starts a word, case-folded ("rockstar" hits
"rockstars", "AI" misses "maintained"). Term hits use the evaluator's whole-word rule.

stdout {
  "swaps": [{"block_id": str, "variant": int}],               # variant = index into input
  "order": [[block_id, ...], ...],                             # one list per role, input role order
  "skipped": [{"variant": int, "reason": str}]
}
reason: unmapped | matched_0 | matched_n | never_say | process_count |
        unverified_number | no_gain | outranked. A skip is reported, never a failure.
Bad input -> stdout {"error": str}, exit 2.
"""
import json
import re
import sys

from evaluate_pdf import _term_matches, _term_normalize

NUMBER_RE = re.compile(r"(?<![A-Za-z0-9])\d+(?:[.,]\d+)*")


def _fold(text):
    return " ".join(text.split())


def _numbers(text):
    return set(NUMBER_RE.findall(text))


def _unique(terms):
    seen = {}
    for term in terms:
        term = _term_normalize(term)
        if term:
            seen.setdefault(term.casefold(), term)
    return list(seen.values())


def _hits(text, terms):
    hay = _term_normalize(text)
    return sum(1 for term in _unique(terms) if _term_matches(hay, term))


def _banned(text, never_say):
    folded = text.casefold()
    return any(re.search(r"(?<!\w)" + re.escape(ban.casefold().strip()), folded)
               for ban in never_say if ban.strip())


def _role_index(roles, variant):
    matches = [i for i, role in enumerate(roles)
               if _fold(role["company"]) == _fold(variant["company"])
               and _fold(role["date"]) == _fold(variant["date"])]
    return matches[0] if len(matches) == 1 else None


def pick(roles, variants, required_terms, never_say, verified_numbers):
    """Return (swaps, order, skipped) as described in the module docstring."""
    verified = set()
    for entry in verified_numbers:
        verified |= _numbers(entry)
    skipped, candidates = [], {}  # block_id -> [(hits, index)]
    for index, variant in enumerate(variants):
        role = _role_index(roles, variant)
        if role is None:
            skipped.append({"variant": index, "reason": "unmapped"})
            continue
        prefix = _fold(variant["replaces"])
        targets = [b for b in roles[role]["bullets"] if _fold(b["visible"]).startswith(prefix)]
        if len(targets) != 1:
            skipped.append({"variant": index, "reason": "matched_0" if not targets else "matched_n"})
            continue
        base = targets[0]
        text = variant["visible"]
        numbers = _numbers(text) | set(variant.get("spelled_numbers", []))
        if _banned(text, never_say):
            reason = "never_say"
        elif variant.get("process_count"):
            reason = "process_count"
        elif not numbers <= (_numbers(base["visible"]) | set(base.get("spelled_numbers", [])) | verified):
            reason = "unverified_number"
        elif _hits(text, required_terms) <= _hits(base["visible"], required_terms):
            reason = "no_gain"
        else:
            candidates.setdefault(base["id"], []).append((_hits(text, required_terms), index))
            continue
        skipped.append({"variant": index, "reason": reason})

    swaps, chosen_text = [], {}
    for block_id, options in candidates.items():
        best = max(options, key=lambda item: (item[0], -item[1]))
        swaps.append({"block_id": block_id, "variant": best[1]})
        chosen_text[block_id] = variants[best[1]]["visible"]
        skipped.extend({"variant": i, "reason": "outranked"} for _, i in options if i != best[1])
    swaps.sort(key=lambda swap: swap["variant"])
    skipped.sort(key=lambda skip: skip["variant"])

    order = []
    for role in roles:
        ids = [b["id"] for b in role["bullets"]]
        text = {b["id"]: chosen_text.get(b["id"], b["visible"]) for b in role["bullets"]}
        first = [i for i in ids if _hits(text[i], required_terms)]
        order.append(first + [i for i in ids if i not in first])
    return swaps, order, skipped


def main():
    try:
        data = json.load(sys.stdin)
        swaps, order, skipped = pick(
            data["roles"], data.get("variants", []), data.get("required_terms", []),
            data.get("never_say", []), data.get("verified_numbers", []),
        )
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        print(json.dumps({"error": "invalid input: {}".format(error)}))
        return 2
    print(json.dumps({"swaps": swaps, "order": order, "skipped": skipped}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
