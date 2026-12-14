"""The one command line: ``uv run pitch <verb>`` (``[project.scripts]`` in pyproject.toml). It is
the only module that joins the deck (src/deck/), the styles (src/styles/) and the HTML output
(src/html/).

``pitch build <deck.yaml> [-o <out.html>] [--final] [--brand-pack <folder>]...`` loads the style
registry and the deck, checks the deck strictly against its structure definition, inlines its
pictures and clips, renders it and writes one self-contained HTML file carrying every style. With
brand packs named (``--brand-pack``, repeatable, or else the ``brand_packs`` setting) the file
carries only the packs' families. A clip too large to inline or online is linked instead, and
the build prints one line per linked clip naming the slide and what must be present when it is
shown. A style registry or pack error prints one line per finding; a deck that cannot be read,
an unknown ``meta.style`` or a poster or clip that cannot be read prints one line naming what
fails; a deck with findings prints one line per finding, prefixed with the deck file, to stderr.
Either way it writes nothing and exits 1. While a deck is in the making, each open slide
(src/deck/open_slides.py) carries an owner chip and every slide a draft note. ``--final`` refuses
a deck with any open slide, printing one line per open slide to stderr, writing nothing and
exiting 1; otherwise it writes no working mark.

A slide may name a default slide of the library (src/library/) with ``use: <kind>/<variant>``
and set only the fields it changes; every command resolves those slides before the strict check
(src/deck/uses.py), and an unknown ``use`` is a finding. A library entry that cannot load prints
one line naming it and exits 1, whatever the command.

``pitch check <deck.yaml>`` prints one line per finding and exits 1 if there is any, 0
otherwise. ``pitch owners <deck.yaml>`` checks the deck the same way, then prints one line per
owner with their open slides, or ``no open slides``, and exits 0. ``pitch schema [-o FILE]``
writes the deck's JSON Schema, built from the same definition, to FILE or to stdout.
``pitch library`` prints one line per library entry, sorted: kind, variant, layout and title,
separated by tabs, and exits 0.

``pitch pptx <deck.yaml> --style <name> -o <out.pptx>`` checks the deck as the build does and
draws it as an editable 16:9 PowerPoint file in the named built-in style (src/powerpoint/). It
prints one line with the path, the slide count and the file size, and exits 0. An existing
output file, an unknown style, a deck that cannot be read or has findings, a layout without a
PowerPoint drawing or a text that does not fit its box prints one line each to stderr, writes
nothing and exits 1. ``pitch preflight <file.pptx>`` checks a PowerPoint file before it is sent
and writes nothing (src/preflight/command.py).
"""

import argparse
import json
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any

from src.deck.check import check_deck
from src.deck.findings import Finding
from src.deck.layouts import load_layouts, models
from src.deck.library import Library, load_library
from src.deck.loader import read_deck, start_style, to_deck
from src.deck.open_slides import open_slides, owner_lines
from src.deck.schema import build_deck_schema
from src.deck.structure import Deck, DeckError, DefinitionError, SlideBase
from src.deck.uses import resolve_uses
from src.files import Files, FileSystem
from src.html.media import resolve_media
from src.html.render import load_assets, render
from src.powerpoint.export import export
from src.preflight import command as preflight
from src.styles.contract import StyleError, StyleRegistry
from src.styles.packs import load_packs
from src.styles.registry import load_styles
from src.styles.tokens import resolve_tokens

if TYPE_CHECKING:
    from src.config import Settings

Models = Mapping[str, type[SlideBase]]


def main(
    argv: list[str] | None = None,
    files: Files | None = None,
    config: Settings | None = None,
) -> int:
    args = _parser().parse_args(argv)
    files = files or FileSystem()
    try:
        library = load_library(files)
    except DefinitionError as err:
        print(err, file=sys.stderr)
        return 1
    if args.command in ("build", "preflight"):
        # Only these verbs read the settings (.env): the other verbs run without them.
        from src.config import settings

        if args.command == "preflight":
            return preflight.run(files, args, config or settings)
        return _build(args, files, config or settings, library)
    if args.command == "library":
        return _library(library)
    layouts = models(load_layouts(files))
    if args.command == "check":
        return 0 if _checked(files, args.deck, layouts, library) is not None else 1
    if args.command == "owners":
        return _owners(files, args.deck, layouts, library)
    if args.command == "pptx":
        return _pptx(args, files, layouts, library)
    return _schema(files, args.out, layouts, library)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pitch",
        description="Build a deck.yaml into one HTML file or an editable PowerPoint "
        "file, check it, list its open slides, list the slide library, write the deck "
        "JSON Schema, or check a PowerPoint file before it is sent.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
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
    build.add_argument(
        "--brand-pack",
        action="append",
        type=Path,
        dest="brand_packs",
        metavar="PATH",
        help="a brand pack folder, repeatable; replaces the brand_packs setting",
    )
    check = sub.add_parser("check", help="check a deck.yaml strictly")
    check.add_argument("deck", type=Path, help="the deck's YAML file")
    owners = sub.add_parser("owners", help="list a deck's open slides per owner")
    owners.add_argument("deck", type=Path, help="the deck's YAML file")
    schema = sub.add_parser("schema", help="write the JSON Schema for decks")
    schema.add_argument("-o", "--out", type=Path, help="output file (default: stdout)")
    sub.add_parser(
        "library", help="list the default slides a deck can name with use: kind/variant"
    )
    pptx = sub.add_parser(
        "pptx", help="draw a deck.yaml as an editable PowerPoint file in one style"
    )
    pptx.add_argument("deck", type=Path, help="the deck's YAML file")
    pptx.add_argument("--style", required=True, help="a built-in style's name")
    pptx.add_argument(
        "-o", "--out", type=Path, required=True, help="the new .pptx; never overwritten"
    )
    preflight.add_parser(sub)
    return parser


def _build(
    args: argparse.Namespace, files: Files, config: Settings, library: Library
) -> int:
    out: Path = args.out or args.deck.parent / "build" / "deck.html"
    packs = [Path.cwd() / p for p in args.brand_packs or config.brand_packs]
    try:
        styles = _load_registry(files, packs)
        data = read_deck(files, args.deck)
    except (StyleError, DeckError) as err:
        print(err, file=sys.stderr)
        return 1
    layouts = load_layouts(files)
    data, findings = _resolved(data, library, models(layouts))
    for finding in findings:
        print(f"{args.deck.name}: {finding.message}", file=sys.stderr)
    if findings:
        return 1
    deck = to_deck(data, models(layouts))
    try:
        start = start_style(deck, styles, args.deck)
        media = resolve_media(files, args.deck, out, deck)
    except DeckError as err:
        print(err, file=sys.stderr)
        return 1
    if args.final and _still_open(deck, args.deck.name):
        return 1
    # A final build reaches here only with no open slide, so the page carries no mark.
    page = render(deck, load_assets(files, layouts), styles, start, media)
    files.write_text(out, page)
    print(f"wrote {out} ({len(deck.slides)} slides)")
    for notice in filter(None, (item.notice for item in media.values())):
        print(notice)
    return 0


def _still_open(deck: Deck, name: str) -> bool:
    """Whether the deck has an open slide; prints one line per open slide to stderr."""
    still_open = open_slides(deck)
    for slide in still_open:
        print(f"{name}: {slide.label}: {slide.reason}", file=sys.stderr)
    return bool(still_open)


def _load_registry(files: Files, packs: list[Path]) -> StyleRegistry:
    """The built-in styles, or only the named packs' families when any pack is named."""
    styles = load_styles(files)
    return load_packs(files, packs, styles) if packs else styles


def _resolved(
    data: Any, library: Library, layouts: Models
) -> tuple[Any, list[Finding]]:
    """The deck with its ``use`` slides resolved, and its findings: those of resolving, or
    else those of the strict check of the resolved deck."""
    data, findings = resolve_uses(data, library)
    return data, findings or check_deck(data, layouts)


def _checked(
    files: Files, deck: Path, layouts: Models, library: Library
) -> dict[str, Any] | None:
    """The deck's resolved data when it reads and passes the strict check; otherwise prints
    the error or one line per finding and returns None."""
    try:
        data = read_deck(files, deck)
    except DeckError as err:
        print(err)
        return None
    data, findings = _resolved(data, library, layouts)
    for finding in findings:
        print(finding.message)
    return None if findings else data


def _owners(files: Files, deck: Path, layouts: Models, library: Library) -> int:
    data = _checked(files, deck, layouts, library)
    if data is None:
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


_EXISTS = "{}: already exists; pptx never overwrites a file"


def _pptx(
    args: argparse.Namespace, files: Files, layouts: Models, library: Library
) -> int:
    try:
        styles = load_styles(files)
        data = read_deck(files, args.deck)
    except (StyleError, DeckError) as err:
        return _fail([str(err)])
    if files.exists(args.out):  # fail fast; the write itself refuses too
        return _fail([_EXISTS.format(args.out)])
    if args.style not in styles.styles:
        known = ", ".join(styles.names())
        return _fail([f"style {args.style!r} is unknown; known styles: {known}"])
    data, findings = _resolved(data, library, layouts)
    lines = [finding.message for finding in findings]
    deck = None if lines else to_deck(data, layouts)
    if deck is not None:
        try:
            drawn = export(
                files, args.deck, deck, resolve_tokens(styles.get(args.style))
            )
        except DeckError as err:
            return _fail([str(err)])
        if drawn.data is not None:
            try:
                files.create_bytes(args.out, drawn.data)
            except FileExistsError:
                return _fail([_EXISTS.format(args.out)])
            print(drawn.summary(args.out, len(deck.slides)), *drawn.notices, sep="\n")
            return 0
        lines = drawn.findings
    return _fail([f"{args.deck.name}: {line}" for line in lines])


def _fail(lines: list[str]) -> int:
    for line in lines:
        print(line, file=sys.stderr)
    return 1


def _library(library: Library) -> int:
    for name, entry in sorted(library.items()):
        kind, variant = name.split("/")
        print(f"{kind}\t{variant}\t{entry.layout}\t{entry.title}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
