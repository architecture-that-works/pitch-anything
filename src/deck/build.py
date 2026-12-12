"""The build command:
``uv run python -m src.deck.build <deck.yaml> [-o <out.html>] [--final] [--brand-pack <folder>]...``.

Loads the style registry and the deck, checks the deck strictly against its structure
definition, inlines its posters and clips, renders it and writes one self-contained HTML file
carrying every style. With brand packs named (``--brand-pack``, repeatable, or else the
``brand_packs`` setting) the file carries only the packs' families. A clip too large to inline
or online is linked instead, and the build prints one line per linked clip naming the slide and
what must be present when it is shown. A style registry or pack error prints one line per
finding; a deck that cannot be read, an unknown ``meta.style`` or a poster or clip that cannot
be read prints one line naming what fails; a deck with findings prints one line per finding,
prefixed with the deck file, to stderr. Either way it writes nothing and exits 1.

While a deck is in the making, each open slide (src/deck/marks.py) carries an owner chip and
every slide a draft note. ``--final`` refuses a deck with any open slide, printing one line per
open slide to stderr, writing nothing and exiting 1; otherwise it writes no working mark.
"""

import argparse
import sys
from pathlib import Path

from src.config import Settings, settings
from src.deck.contract import load_patterns, models
from src.deck.files import Files, FileSystem
from src.deck.loader import read_deck, start_style, to_deck
from src.deck.marks import open_slides
from src.deck.media import resolve_media
from src.deck.render import load_assets, render
from src.deck.structure import DeckError
from src.deck.validate import validate_deck
from src.styles.contract import StyleError, StyleRegistry
from src.styles.packs import load_packs
from src.styles.registry import load_styles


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
        "--final",
        action="store_true",
        help="refuse a deck with open slides; otherwise build without working marks",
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
        styles = _load_registry(files, packs)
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
        media = resolve_media(files, args.deck, out, deck)
    except DeckError as err:
        print(err, file=sys.stderr)
        return 1
    if args.final:
        still_open = open_slides(deck)
        for slide in still_open:
            print(f"{args.deck.name}: {slide.label}: {slide.reason}", file=sys.stderr)
        if still_open:
            return 1
    # A final build reaches here only with no open slide, so the page carries no mark.
    page = render(deck, load_assets(files, patterns), styles, start, media)
    files.write_text(out, page)
    print(f"wrote {out} ({len(deck.slides)} slides)")
    for item in media.values():
        if item.notice:
            print(item.notice)
    return 0


def _load_registry(files: Files, packs: list[Path]) -> StyleRegistry:
    """The built-in styles, or only the named packs' families when any pack is named."""
    styles = load_styles(files)
    return load_packs(files, packs, styles) if packs else styles


if __name__ == "__main__":
    raise SystemExit(main())
