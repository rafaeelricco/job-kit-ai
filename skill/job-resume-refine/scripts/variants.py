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
Evidence mode extends stdin with:
  evidence: one validated ResumeEvidence v1 case (valid[i]), for this posting
  tasks: 1-3 ordered requirement IDs from that case
  achievements: optional approved cv_achievements in file order, each like a
    variant with a new globally unique id instead of replaces
  roles[i].verified_numbers: verified outcomes for this role only (global
    verified_numbers is ignored). Additions cannot inherit base numbers.
  roles[i].budget: optional positive maximum bullet count after selection

The caller supplies only role-verified, approved alternatives. Each item may
carry source_id for a cited achievement with the same visible text (cv for
base, profile for alternatives). Omit source_id for uncited items. They get
no task credit and uncited alternatives are not used. Both types of alternatives
require an explicit process_count boolean. No budget keeps every base slot.
A budget that would lose attainable task coverage fails instead of truncating.

Extra stdout fields: additions [{block_id, achievement}], omitted [{block_id,
reason: "budget"}], coverage [{requirement_id, support, block_ids}]. skipped
may use achievement instead of variant (both zero-based). Coverage reports the
validated row's support if any of its achievement citations were selected,
else null. A contributor need not establish the entire requirement on its own.
Bad input -> stdout {"error": str}, exit 2.
"""
import json
import re
import sys
from collections import namedtuple

from evaluate_pdf import _term_matches, _term_normalize

NUMBER_RE = re.compile(r"(?<![A-Za-z0-9])\d+(?:[.,]\d+)*")


def _fold(text):
    return " ".join(text.split())


_FORMATTING = re.compile(r"\\(?:textbf|textit|texttt|textsf|textrm|textnormal|emph|underline|mbox)\s*\{")


def _citation_text(source):
    """Compare visible profile wording without editing or executing the citation."""
    raw = source["text"]
    if source["origin"] != "profile":
        return _fold(raw)
    visible = []
    pos = depth = 0
    while pos < len(raw):
        wrapper = _FORMATTING.match(raw, pos)
        if wrapper:
            depth += 1
            pos = wrapper.end()
            continue
        if raw[pos] == "\\" and pos + 1 < len(raw) and raw[pos + 1] in "&%$#_{}":
            pos += 1
            visible.append(raw[pos])
        elif raw[pos] == "}" and depth:
            depth -= 1
        elif raw[pos] in "\\{}":
            # Unsupported commands or unmatched groups must not erase words.
            return _fold(raw)
        else:
            visible.append(raw[pos])
        pos += 1
    return _fold(raw if depth else "".join(visible))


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


def _screen(roles, entry, addition, never_say, verified):
    role = _role_index(roles, entry)
    if role is None or (addition and not roles[role]["bullets"]):
        return None, None, "unmapped"
    base = None
    if not addition:
        prefix = _fold(entry["replaces"])
        targets = [b for b in roles[role]["bullets"] if prefix and _fold(b["visible"]).startswith(prefix)]
        if len(targets) != 1:
            return None, None, "matched_0" if not targets else "matched_n"
        base = targets[0]
    if verified is None:
        verified = roles[role].get("verified_numbers", [])
        if not isinstance(verified, list) or not all(map(_nonempty, verified)):
            raise ValueError("expected role verified_numbers as a list of strings")
        for item in (entry, base or {}):
            words = item.get("spelled_numbers", [])
            if not isinstance(words, list) or not all(NUMBER_RE.fullmatch(n) for n in words):
                raise ValueError("expected spelled_numbers as a list of numeric strings")
    allowed = {n for value in verified for n in _numbers(value)}
    if base:
        allowed |= _numbers(base["visible"]) | set(base.get("spelled_numbers", []))
    text = entry["visible"]
    if _banned(text, never_say):
        return role, base, "never_say"
    if entry.get("process_count"):
        return role, base, "process_count"
    if not (_numbers(text) | set(entry.get("spelled_numbers", []))) <= allowed:
        return role, base, "unverified_number"
    return role, base, None


def pick(roles, variants, required_terms, never_say, verified_numbers):
    """Legacy term-only selection for inventories without evidence."""
    skipped, candidates = [], {}
    for index, variant in enumerate(variants):
        _, base, reason = _screen(roles, variant, False, never_say, verified_numbers)
        if not reason:
            hits = _hits(variant["visible"], required_terms)
            if hits > _hits(base["visible"], required_terms):
                candidates.setdefault(base["id"], []).append((hits, index))
                continue
            reason = "no_gain"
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


def _nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def _proof_index(case, tasks):
    """Index the validator's expanded citations, never worker-supplied scores."""
    if (type(case["schema_version"]) is not int or case["schema_version"] != 1
            or not _nonempty(case["target"]) or not isinstance(case["requirements"], list)):
        raise ValueError("expected one validated ResumeEvidence v1 case")
    if (not isinstance(tasks, list) or not 1 <= len(tasks) <= 3
            or not all(map(_nonempty, tasks)) or len(set(tasks)) != len(tasks)):
        raise ValueError("expected 1-3 distinct task IDs")
    support, sources, proof = {}, {}, {}
    for row in case["requirements"]:
        task = row["requirement_id"]
        if not _nonempty(task) or task in support or row["support"] not in (
                "direct", "partial", "listed_only", "confirmed_unmet", "unresolved"):
            raise ValueError("invalid evidence requirement")
        support[task] = row["support"]
        ids = row["source_ids"]
        if (not isinstance(row["sources"], list) or ids != [s["id"] for s in row["sources"]]
                or len(set(ids)) != len(ids)):
            raise ValueError("inconsistent citations")
        for source in row["sources"]:
            key = source["id"]
            if (not all(_nonempty(source[k]) for k in ("id", "location", "text"))
                    or source["origin"] not in ("cv", "profile", "user")
                    or source["kind"] not in ("achievement", "summary", "skill", "limitation")
                    or sources.setdefault(key, source) != source):
                raise ValueError("invalid or conflicting source")
            if (task in tasks and support[task] in ("direct", "partial")
                    and source["kind"] == "achievement"):
                proof.setdefault(key, set()).add(task)
        if support[task] in ("direct", "partial") and not any(
                s["kind"] == "achievement" for s in row["sources"]):
            raise ValueError("missing achievement citation")
    if not set(tasks) <= support.keys():
        raise ValueError("task absent from evidence")
    return support, sources, proof


_Choice = namedtuple("_Choice", "block variant achievement proof hits")


def _choose(slots, budget, rank):
    """Keep the best plan for each (covered task set, size), at most 8 sets.

    Greedily taking the strongest variant can strand a task that no other
    slot covers. Evaluate mutually exclusive variants together before fitting.
    """
    plans = {(frozenset(), 0): ((), (0, 0, 0, 0))}
    for options in slots:
        following = {}
        optional = budget is not None or options[0].achievement is not None
        for (covered, size), (plan, score) in plans.items():
            for item in options + ([None] if optional else []):
                key, value = (covered, size), (plan, score)
                if item is not None:
                    if item.achievement is not None and item.proof <= covered:
                        continue
                    key = (covered | item.proof, size + 1)
                    retained, direct, total, hits = score
                    value = (plan + (item,), (retained + (item.achievement is None),
                                              direct + rank(item.proof)[0],
                                              total + len(item.proof), hits + item.hits))
                if key not in following or value[1] > following[key][1]:
                    following[key] = value
        plans = following

    # An explicit cap may remove redundant bullets, never distinct evidence.
    strongest = max(rank(covered) for covered, _ in plans)
    fitting = [(score[0], -size, score[1:], plan)
               for (covered, size), (plan, score) in plans.items()
               if rank(covered) == strongest and (budget is None or size <= budget)]
    if not fitting:
        raise ValueError("budget would lose task evidence")
    remaining = list(max(fitting, key=lambda value: value[:-1])[-1])
    ordered, seen = [], set()
    while remaining:
        best = max(remaining, key=lambda x: (rank(x.proof - seen), rank(x.proof), x.hits))
        remaining.remove(best)
        ordered.append(best)
        seen.update(best.proof)
    return ordered


def select(data):
    roles = data["roles"]
    variants, terms = data.get("variants", []), data.get("required_terms", [])
    bans = data.get("never_say", [])
    if (not {"evidence", "tasks", "achievements"}.intersection(data)
            and not any("budget" in r or "verified_numbers" in r for r in roles)
            and not any("source_id" in b for r in roles for b in r["bullets"])
            and not any("source_id" in v for v in variants)):
        swaps, order, skipped = pick(roles, variants, terms, bans, data.get("verified_numbers", []))
        return {"swaps": swaps, "order": order, "skipped": skipped}

    tasks = data["tasks"]
    support, sources, proof = _proof_index(data["evidence"], tasks)
    direct = {task for task in tasks if support[task] == "direct"}

    def rank(covered):
        return len(covered & direct), len(covered), tuple(t in covered for t in tasks)

    def choice(entry, block, variant=None, achievement=None):
        origin = "cv" if variant is None and achievement is None else "profile"
        if not _nonempty(entry["visible"]):
            raise ValueError("empty bullet")
        key = entry.get("source_id")
        if key is not None:
            source = sources.get(key)
            if (not source or source["origin"] != origin or source["kind"] != "achievement"
                    or _citation_text(source) != _fold(entry["visible"])):
                raise ValueError("source_id must cite this exact achievement")
        return _Choice(block, variant, achievement, frozenset(proof.get(key, ())),
                       _hits(entry["visible"], terms))

    achievements = data.get("achievements", [])
    blocks = [b["id"] for r in roles for b in r["bullets"]] + [a["id"] for a in achievements]
    if not all(map(_nonempty, blocks)) or len(set(blocks)) != len(blocks):
        raise ValueError("expected unique block IDs")
    slots = [{b["id"]: [choice(b, b["id"])] for b in role["bullets"]} for role in roles]
    reasons = {}
    for kind, entries in (("variant", variants), ("achievement", achievements)):
        for index, entry in enumerate(entries):
            if type(entry["process_count"]) is not bool:
                raise ValueError("process_count must be boolean")
            role, base, reason = _screen(roles, entry, kind == "achievement", bans, None)
            if not reason:
                block = (base or entry)["id"]
                item = choice(entry, block, **{kind: index})
                options = slots[role].get(block, [])
                if not item.proof or (base and not options[0].proof <= item.proof):
                    reason = "no_gain"
                elif base and options[0].proof == item.proof and options[0].hits >= item.hits:
                    reason = "no_gain"
                else:
                    slots[role].setdefault(block, []).append(item)
            reasons[kind, index] = reason or "outranked"

    selected, order, omitted = [], [], []
    for role, options in zip(roles, slots):
        budget = role.get("budget")
        if "budget" in role and (type(budget) is not int or budget < 1):
            raise ValueError("budget must be a positive integer")
        chosen = _choose(options.values(), budget, rank)
        selected.extend(chosen)
        ids = [item.block for item in chosen]
        order.append(ids)
        omitted.extend({"block_id": b["id"], "reason": "budget"}
                       for b in role["bullets"] if b["id"] not in ids)

    def changes(kind):
        result = []
        for item in selected:
            index = getattr(item, kind)
            if index is not None:
                del reasons[kind, index]
                result.append({"block_id": item.block, kind: index})
        return sorted(result, key=lambda row: row[kind])

    coverage = []
    for task in tasks:
        ids = [item.block for item in selected if task in item.proof]
        coverage.append({"requirement_id": task, "support": support[task] if ids else None,
                         "block_ids": ids})
    swaps, additions = changes("variant"), changes("achievement")
    return {"swaps": swaps, "additions": additions, "order": order,
            "omitted": omitted, "coverage": coverage,
            "skipped": [{kind: i, "reason": reason} for (kind, i), reason in reasons.items()]}


def main():
    try:
        result = select(json.load(sys.stdin))
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        print(json.dumps({"error": "invalid input: {}".format(error)}))
        return 2
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
