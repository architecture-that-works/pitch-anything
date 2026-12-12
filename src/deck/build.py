"""The build command:
``uv run python -m src.deck.build <deck.yaml> [-o <out.html>] [--brand-pack <folder>]...``.

Loads the style registry and the deck, checks the deck strictly against its structure
definition, renders it and writes one self-contained HTML file carrying every style. With brand
packs named (``--brand-pack``, repeatable, or else the ``brand_packs`` setting) the file carries
only the packs' families. A style registry or pack error prints one line per finding, a deck
that cannot be read or an unknown ``meta.style`` one line naming what fails; a deck with
findings prints one line per finding, prefixed with the deck file, to stderr. Either way it
writes nothing and exits 1.
"""

import argparse
import sys
from pathlib import Path

from src.brand.contract import StyleError
from src.brand.packs import load_packs
from src.brand.registry import load_styles
from src.config import Settings, settings
from src.deck.contract import load_patterns, models
from src.deck.files import Files, FileSystem
from src.deck.loader import read_deck, start_style, to_deck
from src.deck.render import load_assets, render
from src.deck.structure import DeckError
from src.deck.validate import validate_deck


def main(
    argv: list[str] | None = None,
    files: Files | None = None,
    config: Settings | None = None,
) -> int:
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
    parser.add_argument(
        "--brand-pack",
        action="append",
        type=Path,
        dest="brand_packs",
        metavar="PATH",
        help="a brand pack folder, repeatable; replaces the brand_packs setting",
    )
    args = parser.parse_args(argv)
    files = files or FileSystem()
    out: Path = args.out or args.deck.parent / "build" / "deck.html"
    packs = [
        Path.cwd() / p for p in args.brand_packs or (config or settings).brand_packs
    ]
    try:
        styles = load_styles(files)
        if packs:
            styles = load_packs(files, packs, styles)
        data = read_deck(files, args.deck)
    except (StyleError, DeckError) as err:
        print(err, file=sys.stderr)
        return 1
    patterns = load_patterns(files)
    findings = validate_deck(data, models(patterns))
    for finding in findings:
        print(f"{args.deck.name}: {finding.message}", file=sys.stderr)
    if findings:
        return 1
    deck = to_deck(data, models(patterns))
    try:
        start = start_style(deck, styles, args.deck)
    except DeckError as err:
        print(err, file=sys.stderr)
        return 1
    page = render(deck, load_assets(files, patterns), styles, start)
    files.write_text(out, page)
    print(f"wrote {out} ({len(deck.slides)} slides)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
