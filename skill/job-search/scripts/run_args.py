#!/usr/bin/env python3
"""Bind the tokens after /job-search to a run, per `job-search/references/flows/flow-preflight.md`.

stdin:  {"tokens": ["all" | "<pack id>" | "<url or bare domain>" | "refresh" | "--typesafe", ...],
         "deck": [{"id", "enabled"?, "entry"?}, ...]}            (deck in file order)
stdout: {"mode": "list", "packs": [{"id"}...], "typesafe": bool}      no run token: list enabled packs, wait
      | {"mode": "packs", "packs": [{"id", "adhoc": false} | {"id", "adhoc": true, "source", "entry"}], "typesafe": bool}
      | {"mode": "refresh", "packs": [], "typesafe": bool}
      or {"stop": "<reason>"} with exit 2; {"run_args_error": "..."} with exit 1 for malformed stdin.
`--typesafe` needs a non-empty TYPESAFE_API_KEY in the environment.
"""

import json
import os
import re
import sys
from typing import List
from urllib.parse import urlsplit

DOMAIN = re.compile(r"(?i)^[a-z0-9-]+(\.[a-z0-9-]+)+(:\d+)?(/\S*)?$")


class Stop(Exception):
    pass


def is_url(token: str) -> bool:
    return bool(re.match(r"(?i)^https?://\S+$", token)) or bool(DOMAIN.match(token))


def entry_of(token: str) -> str:
    return token if re.match(r"(?i)^https?://", token) else "https://" + token


def adhoc(token: str, taken: set) -> dict:
    entry = entry_of(token)
    host = (urlsplit(entry).hostname or "").lower()
    if not host:
        raise Stop("not a URL: {0}".format(token))
    pack_id, n = host, 1
    while pack_id in taken:
        n += 1
        pack_id = "{0}-{1}".format(host, n)
    taken.add(pack_id)
    return {"id": pack_id, "adhoc": True, "source": host, "entry": entry, "formulations": ["[role]"]}


def bind(tokens: List[str], deck: List[dict], env: dict) -> dict:
    flags = [t for t in tokens if t.startswith("--")]
    words = [t for t in tokens if not t.startswith("--")]
    for flag in flags:
        if flag != "--typesafe":
            raise Stop("unknown flag {0}".format(flag))
    if len(flags) > 1:
        raise Stop("--typesafe given more than once")
    typesafe = bool(flags)
    if typesafe and not env.get("TYPESAFE_API_KEY"):
        raise Stop("--typesafe needs TYPESAFE_API_KEY set")

    if "refresh" in words:
        if words != ["refresh"]:
            raise Stop("refresh takes no other token except --typesafe")
        return {"mode": "refresh", "packs": [], "typesafe": typesafe}

    enabled = [p for p in deck if p.get("enabled", True) is not False]
    urls = [w for w in words if is_url(w)]
    names = [w for w in words if not is_url(w)]
    if not enabled and not urls:
        raise Stop("no enabled pack; enable one via /job-profile")
    if not words:
        return {"mode": "list", "packs": [{"id": p["id"]} for p in enabled], "typesafe": typesafe}

    known = {p["id"]: p for p in deck}
    if "all" in names:
        if names != ["all"]:
            raise Stop("`all` takes no other pack id")
        chosen = [p["id"] for p in enabled]
    else:
        for name in names:
            if name not in known:
                raise Stop("unknown pack id {0}".format(name))
            if known[name].get("enabled", True) is False:
                raise Stop("pack {0} is disabled".format(name))
        chosen = [p["id"] for p in deck if p["id"] in set(names)]  # file order, unique
    # Two deck packs may share an `entry`; ad-hoc packs are unique by `entry` among themselves.
    packs = [{"id": i, "adhoc": False} for i in dict.fromkeys(chosen)]
    taken, entries = set(known), set()
    for url in urls:
        if entry_of(url) not in entries:  # a repeated entry takes no id, so the next host collision is -2
            entries.add(entry_of(url))
            packs.append(adhoc(url, taken))
    return {"mode": "packs", "packs": packs, "typesafe": typesafe}


def main() -> int:
    try:
        payload = json.loads(sys.stdin.read())
        tokens, deck = payload["tokens"], payload["deck"]
        if not isinstance(tokens, list) or not isinstance(deck, list):
            raise ValueError("tokens and deck must be arrays")
        if not all(isinstance(t, str) for t in tokens) or not all(isinstance(p, dict) and "id" in p for p in deck):
            raise ValueError("tokens must be strings and every deck pack needs an id")
    except (ValueError, KeyError, TypeError) as error:
        print(json.dumps({"run_args_error": str(error)}))
        return 1
    try:
        out = bind(tokens, deck, dict(os.environ))
    except Stop as stop:
        print(json.dumps({"stop": str(stop)}))
        return 2
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
