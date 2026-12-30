"""The one command line: ``uv run pitch <verb>`` (``[project.scripts]`` in pyproject.toml). It is
the only module that joins the deck (src/deck/), the styles (src/styles/), the HTML output
(src/html/), the PowerPoint output (src/powerpoint/) and the browser (src/browser/).

The settings (src/config.py: pitch.yaml, then the user's own pitch.local.yaml) name the brand
packs every command loads and the style a deck starts in; build, check, pptx and preflight read
them, so settings that cannot be loaded stop each of them.

``pitch build`` writes the page and ``pitch check`` stops the same steps before the render
(src/html/command.py).

A slide may name a default slide of the library (src/library/) with ``use: <kind>/<variant>``
and set only the fields it changes; every command resolves those slides before the strict check
(src/deck/uses.py), and an unknown ``use`` is a finding. A library entry that cannot load prints
one line naming it and exits 1, whatever other command.

``pitch import <file.pptx> <folder>`` drafts a deck.yaml and its pictures in the folder from a
PowerPoint file (src/ingest/command.py). It loads neither the settings nor the library, so
neither stops it.

``pitch owners <deck.yaml>`` reads and strictly checks the deck, then prints one line per
owner with their open slides, or ``no open slides``, and exits 0; a deck that cannot be read
or has findings prints why on stderr and exits 1. Every verb exits 0 done, 1 refused and 2
on wrong usage (the argument parser's own exit, its message on stderr). ``pitch schema [-o FILE]``
writes the deck's JSON Schema, built from the same definition, to FILE or to stdout.
``pitch library`` lists the library and ``pitch library add`` lifts a deck's slide into it
(src/deck/library_command.py).

``pitch pptx <deck.yaml> [--style <name>] [-o <out.pptx>]`` draws the checked deck as an
editable PowerPoint file (src/powerpoint/command.py), by default ``build/deck.pptx`` beside the
deck next to the build's ``deck.html``; it never overwrites a file. Its pictures and clips are
resolved as a build does (src/html/media.py). A deck of covers only is read from its rendered
page in an installed browser, or else in the default one (``rendered_page_reader``). ``pitch
preflight <file.pptx>`` checks a PowerPoint file before it is sent and writes nothing
(src/preflight/command.py).
"""

import argparse
import json
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING

from src.browser.capture import CaptureError, capture
from src.deck import library_command
from src.deck.layouts import Layout, load_layouts, models
from src.deck.library import Library, load_library
from src.deck.loader import read_deck, to_deck
from src.deck.open_slides import open_slides, owner_lines
from src.deck.schema import build_deck_schema
from src.deck.structure import Deck, DeckError, DefinitionError, SlideBase
from src.deck.uses import resolve_and_check
from src.files import Files, FileSystem
from src.html import command as html
from src.html.media import SlideMedia, resolve_media
from src.html.reading_copy import load_reading_script, reading_copy
from src.html.render import load_assets, render
from src.ingest import command as ingest
from src.powerpoint import command as pptx
from src.powerpoint.reading import parse_reading
from src.powerpoint.reading_fields import PageReadError
from src.powerpoint.reading_items import PageReader, PageReading
from src.preflight import command as preflight
from src.styles.packs import load_registry

if TYPE_CHECKING:
    from src.config import Settings

Models = Mapping[str, type[SlideBase]]


def main(
    argv: list[str] | None = None,
    files: Files | None = None,
    config: Settings | None = None,
    page_reader: PageReader | None = None,
) -> int:
    """Run one verb. ``page_reader`` reads a deck's rendered page for ``pptx``; by default in a
    browser."""
    args = parser().parse_args(argv)
    files = files or FileSystem()
    if args.command == "import":
        return ingest.run(args, files)
    try:
        library = load_library(files)
    except DefinitionError as err:
        print(err, file=sys.stderr)
        return 1
    if args.command == "preflight":
        return preflight.run(files, args, _settings(config))
    if args.command == "library" and args.action is None:
        return library_command.list_entries(library)
    found = load_layouts(files)
    layouts = models(found)
    if args.command == "check":
        # check has no -o: it resolves the media as the default build would.
        args.out = build_output(args.deck, "deck.html")
        return html.check(args, files, _settings(config), library, layouts)
    if args.command == "build":
        args.out = args.out or build_output(args.deck, "deck.html")
        return html.build(args, files, _settings(config), library, found)
    if args.command == "library":
        return library_command.add(args, files, layouts, library)
    if args.command == "owners":
        return _owners(files, args.deck, layouts, library)
    if args.command == "pptx":
        args.out = args.out or build_output(args.deck, "deck.pptx")
        config = _settings(config)
        check_media, reader = rendered_page_reader(args, files, config, found)
        handed = pptx.Handed(
            files, config, layouts, library, check_media, page_reader or reader
        )
        return pptx.run(args, handed)
    return _schema(files, args.out, layouts, library)


def build_output(deck: Path, name: str) -> Path:
    """Where a verb writes ``name`` without ``-o``: the ``build`` folder beside the deck."""
    return deck.parent / "build" / name


def _settings(config: Settings | None) -> Settings:
    """``config``, or the settings read from pitch.yaml. Only build, check, pptx and
    preflight read them: the other verbs run without them."""
    if config is not None:
        return config
    from src.config import settings

    return settings


def rendered_page_reader(
    args: argparse.Namespace,
    files: Files,
    config: Settings,
    found: Mapping[str, Layout],
    read_page: Callable[[str], bytes] = capture,
) -> tuple[Callable[[Deck], None], PageReader]:
    """The build's media check, and the real page reader: the deck rendered as a build does,
    with the media the check resolved, opened in a browser and read there (``read_page``). The
    check runs first; neither does anything until it is called."""
    media: dict[int, SlideMedia] = {}

    def check_media(deck: Deck) -> None:
        media.update(resolve_media(files, args.deck, args.out, deck))

    def read(deck: Deck, style: str) -> PageReading:
        styles = load_registry(files, config.brand_packs)
        page = render(deck, load_assets(files, found), styles, style, media)
        try:
            raw = read_page(reading_copy(page, load_reading_script(files)))
        except CaptureError as err:
            raise PageReadError(str(err)) from err
        return parse_reading(raw, len(deck.slides))

    return check_media, read


def parser() -> argparse.ArgumentParser:
    """The ``pitch`` argument parser: one subparser per verb, the top-level verbs a deck
    author runs."""
    top = argparse.ArgumentParser(
        prog="pitch",
        description="Build a deck.yaml into one HTML file or an editable PowerPoint "
        "file, check it, list its open slides, list the slide library, write the deck "
        "JSON Schema, import a PowerPoint file, or check a PowerPoint file before it is "
        "sent.",
    )
    sub = top.add_subparsers(dest="command", required=True)
    build = sub.add_parser(
        "build",
        help="build a deck.yaml into one self-contained HTML file",
        description="Build a deck.yaml into one self-contained HTML file.",
    )
    build.add_argument("deck", type=Path, help="the deck's YAML file")
    build.add_argument(
        "-o",
        "--out",
        type=Path,
        help="output file (default: build/deck.html beside the deck)",
    )
    build.add_argument(
        "--final",
        action="store_true",
        help="refuse a deck with open slides; otherwise build without working marks",
    )
    check = sub.add_parser("check", help="check a deck.yaml as a plain build would")
    check.add_argument("deck", type=Path, help="the deck's YAML file")
    for verb in (build, check):
        verb.add_argument(
            "--brand-pack",
            action="append",
            type=Path,
            dest="brand_packs",
            metavar="PATH",
            help="a brand pack folder, repeatable; replaces the brand_packs setting",
        )
        verb.add_argument(
            "--packs-only",
            action="store_true",
            help="carry only the brand packs' families, without the built-in plain family",
        )
    owners = sub.add_parser("owners", help="list a deck's open slides per owner")
    owners.add_argument("deck", type=Path, help="the deck's YAML file")
    schema = sub.add_parser("schema", help="write the JSON Schema for decks")
    schema.add_argument("-o", "--out", type=Path, help="output file (default: stdout)")
    library_command.add_parser(sub)
    pptx.add_parser(sub)
    preflight.add_parser(sub)
    ingest.add_parser(sub)
    return top


def _owners(files: Files, deck: Path, layouts: Models, library: Library) -> int:
    """``pitch owners``: one line per owner on stdout, or exit 1 after printing why it
    stopped (the deck cannot be read, or one line per finding) on stderr."""
    try:
        data = read_deck(files, deck)
    except DeckError as err:
        print(err, file=sys.stderr)
        return 1
    data, findings = resolve_and_check(data, library, layouts)
    for finding in findings:
        print(finding.message, file=sys.stderr)
    if findings:
        return 1
    for line in owner_lines(open_slides(to_deck(data, layouts))):
        print(line)
    return 0


def _schema(files: Files, out: Path | None, layouts: Models, library: Library) -> int:
    text = json.dumps(build_deck_schema(layouts, library), indent=2) + "\n"
    if out is None:
        sys.stdout.write(text)
    else:
        files.write_text(out, text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
