#!/usr/bin/env python3
"""Choose and order the visible Skills tokens.

stdin {
  "required":  [{"term": str, "fact": str | null}],   # posting spelling -> skills Fact it names
  "preferred": [{"term": str, "fact": str | null}],
  "primary":   [str],                                 # skills.yaml primary[]
  "skills":    [str]                                  # every skills.yaml item, file order
}
A null fact means the posting term is unsupported and never printed.
stdout {"tokens": [str]}   at most 20; posting spelling wins for a Fact it names.
Bad input -> stdout {"error": str}, exit 2.
"""
import json
import sys

CAP = 20


def order(required, preferred, primary, skills):
    tokens, seen = [], set()

    def add(printed, fact):
        key = fact.casefold()
        if key not in seen and len(tokens) < CAP:
            seen.add(key)
            tokens.append(printed)

    for entry in list(required) + list(preferred):
        if entry.get("fact"):
            add(entry["term"], entry["fact"])
    for fact in list(primary) + list(skills):
        add(fact, fact)
    return tokens


def main():
    try:
        data = json.load(sys.stdin)
        tokens = order(data.get("required", []), data.get("preferred", []),
                       data.get("primary", []), data.get("skills", []))
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        print(json.dumps({"error": "invalid input: {}".format(error)}))
        return 2
    print(json.dumps({"tokens": tokens}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
