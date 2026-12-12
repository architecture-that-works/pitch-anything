"""The build command: ``uv run python -m src.deck.build <deck.yaml> [-o <out.html>]``.

Loads the style registry and the deck, checks the deck strictly against its structure
definition, inlines its posters and clips, renders it and writes one self-contained HTML file
carrying every style. A clip too large to inline or online is linked instead, and the build
prints one line per linked clip naming the slide and what must be present when it is shown.
A style registry error, a deck that cannot be read, an unknown ``meta.style`` or a poster or
clip that cannot be read prints one line naming what fails; a deck with findings prints one line per finding, prefixed with the deck file, to
stderr. Either way it writes nothing and exits 1.
"""

import argparse
import sys
from pathlib import Path

from src.brand.contract import StyleError
from src.brand.registry import load_styles
from src.deck.contract import load_patterns, models
from src.deck.files import Files, FileSystem
from src.deck.loader import read_deck, start_style, to_deck
from src.deck.media import resolve_media
from src.deck.render import load_assets, render
from src.deck.structure import DeckError
from src.deck.validate import validate_deck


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
        styles = load_styles(files)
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
    page = render(deck, load_assets(files, patterns), styles, start, media)
    files.write_text(out, page)
    print(f"wrote {out} ({len(deck.slides)} slides)")
    for item in media.values():
        if item.notice:
            print(item.notice)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
