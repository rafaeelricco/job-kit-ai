#!/usr/bin/env python3
"""Decide the /job-match selector and modifiers from raw argument tokens.

stdin: ``{"tokens": [str], "dossiers": [filename under scout/jobs/],
"has_posting": bool}``; ``tokens`` and ``has_posting`` are required. ``has_posting`` is the caller's judgment that the
message already holds a posting body (role text or structured facts, not a
lone company/title token).

stdout: ``{"select": "posting" | "all" | "new" | "<file>.md", "exclude":
[status], "top": int | null, "typesafe": bool}`` with exit 0, or
``{"error": "<reason naming the bad token>"}`` with exit 1.
"""

import json
import os
import sys
from typing import Dict, List, Optional, Sequence

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "job-store", "scripts"))
from slice_store import STATUSES  # noqa: E402


class ArgsError(ValueError):
    """A token the command line cannot accept."""


def _top(value: Optional[str]) -> int:
    error = ArgsError(f"--top needs one positive integer, got {value!r}")
    if value is None or not (value.isascii() and value.isdigit()):
        raise error
    try:
        top = int(value)
    except ValueError:  # past Python's integer-string digit limit
        raise error from None
    if top < 1:
        raise error
    return top


def _statuses(value: Optional[str]) -> List[str]:
    if value is None or value.startswith("--"):
        raise ArgsError("--exclude needs a status list")
    statuses = [status.strip() for status in value.split(",")]
    unknown = [status for status in statuses if status not in STATUSES]
    if unknown:
        raise ArgsError(f"unknown status {unknown[0]!r}; known: {', '.join(STATUSES)}")
    return statuses


def parse(tokens: Sequence[str], dossiers: Sequence[str], has_posting: bool) -> Dict[str, object]:
    """Apply the selector and modifier rules; raise ArgsError on any bad token."""
    selectors: List[str] = []
    exclude: List[str] = []
    excluded = False
    top: Optional[int] = None
    typesafe = False
    queue = list(tokens)
    while queue:
        token = queue.pop(0)
        if token == "--exclude":
            exclude.extend(status for status in _statuses(queue.pop(0) if queue else None) if status not in exclude)
            excluded = True
        elif token == "--top":
            if top is not None:
                raise ArgsError("--top repeated")
            top = _top(queue.pop(0) if queue else None)
        elif token == "--typesafe":
            if typesafe:
                raise ArgsError("--typesafe repeated")
            typesafe = True
        elif token.startswith("--"):
            raise ArgsError(f"unknown flag {token!r}")
        elif token == "all" or token in dossiers:
            selectors.append(token)
        elif token.endswith(".md"):
            raise ArgsError(f"no dossier named {token!r} under scout/jobs/")
        else:
            raise ArgsError(f"unexpected token {token!r}")
    if len(selectors) > 1:
        raise ArgsError(f"two selectors: {selectors[0]!r} and {selectors[1]!r}")
    selector = selectors[0] if selectors else None
    if selector is None and has_posting:
        if excluded:
            raise ArgsError("--exclude does not apply to a pasted posting")
        select = "posting"
    elif selector is None:
        select = "all" if excluded else "new"
    elif selector == "all":
        select = "all"
    else:
        if excluded:
            raise ArgsError("--exclude does not apply to a named dossier")
        select = selector
    return {"select": select, "exclude": exclude, "top": top, "typesafe": typesafe}


def _strings(payload: Dict[str, object], key: str) -> List[str]:
    value = payload.get(key, [])
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ArgsError(f"{key} must be a list of strings")
    return value


def main() -> int:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
        if not isinstance(payload, dict) or "tokens" not in payload:
            raise ArgsError("stdin must be an object with tokens")
        has_posting = payload.get("has_posting")
        if not isinstance(has_posting, bool):
            raise ArgsError("has_posting must be true or false")
        output = parse(_strings(payload, "tokens"), _strings(payload, "dossiers"), has_posting)
        code = 0
    except (ArgsError, json.JSONDecodeError, UnicodeDecodeError) as error:
        output, code = {"error": str(error)}, 1
    sys.stdout.buffer.write(json.dumps(output, ensure_ascii=False).encode("utf-8") + b"\n")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
