#!/usr/bin/env python3
"""Build a deck: deck.yaml + patterns + theme + engine  ->  one self-contained HTML file.

usage: build.py path/to/deck.yaml [-o out.html]
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import default_out, load_deck, render  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("deck", type=Path)
    ap.add_argument("-o", "--out", type=Path)
    a = ap.parse_args()
    deck = load_deck(a.deck)
    out = a.out or default_out(a.deck)
    out.parent.mkdir(parents=True, exist_ok=True)
    html = render(deck, a.deck.resolve().parent)
    out.write_text(html)
    print(f"built {out} · {len(deck['slides'])} slides · {len(html) // 1024} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
