"""The structure commands: ``uv run python -m src.deck.commands check <deck.yaml>``,
``uv run python -m src.deck.commands owners <deck.yaml>`` and
``uv run python -m src.deck.commands schema [-o FILE]``.

``check`` prints one line per finding and exits 1 if there is any, 0 otherwise. ``owners``
checks the deck the same way, then prints one line per owner with their open slides
(src/deck/open_slides.py), or ``no open slides``, and exits 0. ``schema`` writes the deck's JSON
Schema, built from the same definition, to FILE or to stdout.
"""

import argparse
import json
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from src.deck.check import check_deck
from src.deck.layouts import load_layouts, models
from src.deck.loader import read_deck, to_deck
from src.deck.open_slides import open_slides, owner_lines
from src.deck.schema import build_deck_schema
from src.deck.structure import DeckError, SlideBase
from src.files import Files, FileSystem


def main(argv: list[str] | None = None, files: Files | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m src.deck.commands",
        description="Check a deck against its structure, or write the deck JSON Schema.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="check a deck.yaml strictly")
    check.add_argument("deck", type=Path, help="the deck's YAML file")
    owners = sub.add_parser("owners", help="list a deck's open slides per owner")
    owners.add_argument("deck", type=Path, help="the deck's YAML file")
    schema = sub.add_parser("schema", help="write the JSON Schema for decks")
    schema.add_argument("-o", "--out", type=Path, help="output file (default: stdout)")
    args = parser.parse_args(argv)
    files = files or FileSystem()
    layouts = models(load_layouts(files))
    if args.command == "check":
        return 0 if _checked(files, args.deck, layouts) is not None else 1
    if args.command == "owners":
        return _owners(files, args.deck, layouts)
    text = json.dumps(build_deck_schema(layouts), indent=2) + "\n"
    if args.out is None:
        sys.stdout.write(text)
    else:
        files.write_text(args.out, text)
    return 0


def _checked(
    files: Files, deck: Path, layouts: Mapping[str, type[SlideBase]]
) -> dict[str, Any] | None:
    """The deck's data when it reads and passes the strict check; otherwise prints the error
    or one line per finding and returns None."""
    try:
        data = read_deck(files, deck)
    except DeckError as err:
        print(err)
        return None
    findings = check_deck(data, layouts)
    for finding in findings:
        print(finding.message)
    return None if findings else data


def _owners(files: Files, deck: Path, layouts: Mapping[str, type[SlideBase]]) -> int:
    data = _checked(files, deck, layouts)
    if data is None:
        return 1
    for line in owner_lines(open_slides(to_deck(data, layouts))):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
