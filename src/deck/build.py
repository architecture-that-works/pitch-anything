"""The build command: ``uv run python -m src.deck.build <deck.yaml> [-o <out.html>]``.

Loads the deck, renders it and writes one self-contained HTML file. A deck error prints one
line naming the deck file and the failing field to stderr, writes nothing and exits 1.
"""

import argparse
import sys
from pathlib import Path

from src.deck.files import Files, FileSystem
from src.deck.loader import load_deck
from src.deck.render import load_assets, render
from src.deck.schema import DeckError


def main(argv: list[str] | None = None, files: Files | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m src.deck.build",
        description="Build a deck.yaml into one self-contained HTML file.",
    )
    parser.add_argument("deck", type=Path, help="the deck's YAML file")
    parser.add_argument(
        "-o",
        "--out",
        type=Path,
        help="output file (default: build/deck.html beside the deck)",
    )
    args = parser.parse_args(argv)
    files = files or FileSystem()
    out: Path = args.out or args.deck.parent / "build" / "deck.html"
    try:
        deck = load_deck(files, args.deck)
    except DeckError as err:
        print(err, file=sys.stderr)
        return 1
    files.write_text(out, render(deck, load_assets(files)))
    print(f"wrote {out} ({len(deck.slides)} slides)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
