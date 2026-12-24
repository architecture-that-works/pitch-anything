"""``pitch pptx <deck.yaml> [--style <name>] [-o <out.pptx>]``: checks the deck as the build does
and draws it as an editable 16:9 PowerPoint file (src/powerpoint/export.py) in the named style,
or without ``--style`` in the style the build starts in (src/deck/loader.py, start_style); a
style of a ``brand_packs`` pack may be named (src/styles/packs.py, load_registry). It prints one
line with the path, the slide count and the file size, and exits 0. The command line hands in the
output path: ``-o``, else ``build/deck.pptx`` beside the deck (src/cli.py, build_output); its
folder is created if missing. An existing output file, an unknown style or ``start_style``
setting, a deck that cannot be read or has findings, a layout without a PowerPoint drawing or a
text that does not fit its box prints one line each to stderr, writes nothing and exits 1."""

import argparse
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any

from src.deck.library import Library
from src.deck.loader import check_setting, read_deck, start_style, to_deck
from src.deck.structure import DeckError, SlideBase
from src.deck.uses import resolve_and_check
from src.files import Files
from src.powerpoint.export import export
from src.styles.contract import StyleError
from src.styles.packs import load_registry
from src.styles.tokens import resolve_tokens

if TYPE_CHECKING:
    from src.config import Settings

_EXISTS = "{}: already exists; pptx never overwrites a file"


def add_parser(sub: Any) -> None:
    """The ``pptx`` verb on the command line's subparsers."""
    pptx = sub.add_parser(
        "pptx", help="draw a deck.yaml as an editable PowerPoint file in one style"
    )
    pptx.add_argument("deck", type=Path, help="the deck's YAML file")
    pptx.add_argument(
        "--style",
        help="a style's name (default: meta.style, then the start_style setting)",
    )
    pptx.add_argument(
        "-o",
        "--out",
        type=Path,
        help="the new .pptx (default: build/deck.pptx beside the deck); never overwritten",
    )


def run(
    args: argparse.Namespace,
    files: Files,
    config: Settings,
    layouts: Mapping[str, type[SlideBase]],
    library: Library,
) -> int:
    out: Path = args.out  # resolved by the command line: -o, else its default
    try:
        styles = load_registry(files, config.brand_packs)
        data = read_deck(files, args.deck)
        check_setting(styles, config.start_style)
    except (StyleError, DeckError) as err:
        return _fail([str(err)])
    if files.exists(out):  # fail fast; the write itself refuses too
        return _fail([_EXISTS.format(out)])
    if args.style is not None and args.style not in styles.styles:
        known = ", ".join(styles.names())
        return _fail([f"style {args.style!r} is unknown; known styles: {known}"])
    data, findings = resolve_and_check(data, library, layouts)
    lines = [finding.message for finding in findings]
    deck = None if lines else to_deck(data, layouts)
    if deck is not None:
        try:
            style = args.style or start_style(
                deck, styles, args.deck, config.start_style
            )
            drawn = export(files, args.deck, deck, resolve_tokens(styles.get(style)))
        except DeckError as err:
            return _fail([str(err)])
        if drawn.data is not None:
            try:
                files.create_bytes(out, drawn.data)
            except FileExistsError:
                return _fail([_EXISTS.format(out)])
            print(drawn.summary(out, len(deck.slides)), *drawn.notices, sep="\n")
            return 0
        lines = drawn.findings
    return _fail([f"{args.deck.name}: {line}" for line in lines])


def _fail(lines: list[str]) -> int:
    for line in lines:
        print(line, file=sys.stderr)
    return 1
