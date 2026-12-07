#!/usr/bin/env python3
"""splash_pick.py < SAMPLES: which window was the splash (#94), from observe.sh's samples, one JSON line each.
The first game window seen with a size is the splash; the game replaces it with a new window (another id). Prints the splash's last
sample with a size as JSON, or null. Exit 0 once a second game window has been seen, 1 while not yet (the splash is then null:
without a second window it cannot be told apart from the game window). Lines that are not JSON or not a game sample are skipped."""
from __future__ import annotations

import json
import sys
from typing import Any, Iterable, Optional


def sized(w: Any) -> bool:
    try:
        return isinstance(w, dict) and "id" in w and w["frame"][2] > 0 and w["frame"][3] > 0
    except (KeyError, IndexError, TypeError):
        return False


def pick(lines: Iterable[str]) -> tuple[Optional[dict[str, Any]], bool]:
    """(the splash window or None, whether a second game window replaced it)"""
    first: Any = None
    last: Optional[dict[str, Any]] = None
    replaced = False
    for line in lines:
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if not isinstance(d, dict) or d.get("game") is not True or not isinstance(d.get("windows"), list):
            continue
        for w in (w for w in d["windows"] if sized(w)):
            if first is None:
                first = w["id"]
            if w["id"] == first:
                last = w
            else:
                replaced = True
    return (last if replaced else None), replaced


def main() -> int:
    splash, replaced = pick(sys.stdin)
    print(json.dumps(splash))
    return 0 if replaced else 1


if __name__ == "__main__":
    sys.exit(main())
