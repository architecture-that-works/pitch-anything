#!/usr/bin/env python3
"""Ghost deck: print only the slide titles, in order, to test the storyline before any design.

Minto's horizontal logic test: in an exec-brief deck, the titles read top to bottom must argue
the whole case on their own. Run it on the outline first, again before every review round.

usage: ghost.py deck.yaml
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import load_deck, plain  # noqa: E402
from check import TITLE_PARAM  # noqa: E402

KEYS = ("title", "text", "question", "ask", "label", "part")


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    deck = load_deck(Path(sys.argv[1]))
    prof = deck["meta"].get("profile", "exec-brief")
    print(f"{deck['meta']['title']}  ·  {prof}\n")
    for i, s in enumerate(deck["slides"], 1):
        key = TITLE_PARAM.get(s.get("pattern"), None)
        t = plain(s.get("takeaway") or (s.get(key) if key else next((s[k] for k in KEYS if s.get(k)), "")))
        n = len(t.split())
        flag = ""
        if (s.get("profile") or prof) == "exec-brief" and s.get("pattern") not in ("cover", "closing", "quote", "canvas", "raw"):
            flag = "  ← label, not a takeaway" if n < 4 else ("  ← over 15 words" if n > 15 else "")
        print(f"{i:>2}  {s.get('pattern', '?'):<12} {t}{flag}")


if __name__ == "__main__":
    main()
