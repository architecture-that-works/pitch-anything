"""``pitch pptx <deck.yaml> [--style <name>] [-o <out.pptx>]``: checks the deck as the build does
and draws it as an editable 16:9 PowerPoint file (src/powerpoint/export.py) in the named style,
or without ``--style`` in the style the build starts in (src/deck/loader.py, start_style); a
style of a ``brand_packs`` pack may be named (src/styles/packs.py, load_registry). It prints one
line with the path, the slide count and the file size, and exits 0. The command line hands in the
output path: ``-o``, else ``build/deck.pptx`` beside the deck (src/cli.py, build_output); its
folder is created if missing. An existing output file, an unknown style or ``start_style``
setting, a deck that cannot be read or has findings, a picture or clip that cannot be read (in
the build's words), a layout without a PowerPoint drawing or a text that does not fit prints one
line each to stderr, writes nothing and exits 1.

A deck whose layouts are all drawn from the page (src/powerpoint/export.py, FROM_PAGE) goes
through the page reader the command line hands in, after every refusal above that needs no
drawing; a page that cannot be read (no browser can be opened, the one used does not start or
answer in time, a malformed reading) is one more such line, and so is a picture or brand mark
the browser cannot decode (src/powerpoint/pictures.py). After the summary, one line per slide
counts the closed panels that are not in the file."""

import argparse
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from src.deck.library import Library
from src.deck.loader import check_setting, read_deck, start_style, to_deck
from src.deck.structure import Deck, DeckError, SlideBase
from src.deck.uses import resolve_and_check
from src.files import Files
from src.powerpoint.export import Drawn, export, export_page, reads_page
from src.powerpoint.pictures import read_stored, slide_pictures
from src.powerpoint.reading_fields import PageReadError
from src.powerpoint.reading_items import PageReader
from src.styles.contract import StyleError, StyleRegistry
from src.styles.packs import load_registry
from src.styles.tokens import resolve_tokens

if TYPE_CHECKING:
    from src.config import Settings

_EXISTS = "{}: already exists; pptx never overwrites a file"


@dataclass(frozen=True)
class Handed:
    """What the command line hands the export: the files, the settings, the layouts' models,
    the slide library, the build's check of a deck's pictures and clips (a DeckError with one
    line per file that cannot be read) and the reader of a rendered page."""

    files: Files
    config: Settings
    layouts: Mapping[str, type[SlideBase]]
    library: Library
    check_media: Callable[[Deck], None]
    page_reader: PageReader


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


def run(args: argparse.Namespace, handed: Handed) -> int:
    files, config, layouts = handed.files, handed.config, handed.layouts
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
    data, findings = resolve_and_check(data, handed.library, layouts)
    lines = [finding.message for finding in findings]
    deck = None if lines else to_deck(data, layouts)
    if deck is not None:
        try:
            style = args.style or start_style(
                deck, styles, args.deck, config.start_style
            )
            handed.check_media(deck)
            drawn = _draw(handed, args.deck, deck, styles, style)
        except (DeckError, PageReadError) as err:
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


def _draw(
    handed: Handed, path: Path, deck: Deck, styles: StyleRegistry, style: str
) -> Drawn:
    """The checked deck drawn in ``style``, from its page or by each layout's drawing."""
    if reads_page(deck):
        reading = handed.page_reader(deck, style)
        family, _ = styles.family_of(style)
        stored = read_stored(handed.files, path, deck, reading)
        pictures = slide_pictures(path.name, deck, reading, stored, family.source)
        return export_page(deck, reading, pictures)
    return export(handed.files, path, deck, resolve_tokens(styles.get(style)))


def _fail(lines: list[str]) -> int:
    for line in lines:
        print(line, file=sys.stderr)
    return 1
