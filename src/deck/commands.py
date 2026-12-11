"""The structure commands: ``uv run python -m src.deck.commands check <deck.yaml>`` and
``uv run python -m src.deck.commands schema [-o FILE]``.

``check`` prints one line per finding and exits 1 if there is any, 0 otherwise. ``schema``
writes the deck's JSON Schema, built from the same definition, to FILE or to stdout.
"""

import argparse
import json
import sys
from collections.abc import Mapping
from pathlib import Path

from src.deck.contract import load_patterns, models
from src.deck.files import Files, FileSystem
from src.deck.loader import read_deck
from src.deck.schema import build_deck_schema
from src.deck.structure import DeckError, DeckMeta, SlideBase
from src.deck.themes import load_themes
from src.deck.validate import validate_deck


def main(argv: list[str] | None = None, files: Files | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m src.deck.commands",
        description="Check a deck against its structure, or write the deck JSON Schema.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="check a deck.yaml strictly")
    check.add_argument("deck", type=Path, help="the deck's YAML file")
    schema = sub.add_parser("schema", help="write the JSON Schema for decks")
    schema.add_argument("-o", "--out", type=Path, help="output file (default: stdout)")
    args = parser.parse_args(argv)
    files = files or FileSystem()
    patterns = models(load_patterns(files))
    meta_model = load_themes(files).meta
    if args.command == "check":
        return _check(files, args.deck, patterns, meta_model)
    text = json.dumps(build_deck_schema(patterns, meta_model), indent=2) + "\n"
    if args.out is None:
        sys.stdout.write(text)
    else:
        files.write_text(args.out, text)
    return 0


def _check(
    files: Files,
    deck: Path,
    patterns: Mapping[str, type[SlideBase]],
    meta_model: type[DeckMeta],
) -> int:
    try:
        data = read_deck(files, deck)
    except DeckError as err:
        print(err)
        return 1
    findings = validate_deck(data, patterns, meta_model)
    for finding in findings:
        print(finding.message)
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
