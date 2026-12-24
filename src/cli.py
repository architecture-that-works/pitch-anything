"""The one command line: ``uv run pitch <verb>`` (``[project.scripts]`` in pyproject.toml). It is
the only module that joins the deck (src/deck/), the styles (src/styles/) and the HTML output
(src/html/).

The settings (src/config.py: pitch.yaml, then the user's own pitch.local.yaml) name the brand
packs every command loads and the style a deck starts in; build, check, pptx and preflight read
them, so settings that cannot be loaded stop each of them.

``pitch build <deck.yaml> [-o <out.html>] [--final] [--brand-pack <folder>]... [--packs-only]``
loads the style registry and the deck, checks the deck strictly against its structure
definition, inlines its pictures and clips, renders it and writes one self-contained HTML file
carrying every style. With brand packs named (``--brand-pack``, repeatable, or else the
``brand_packs`` setting) the file carries the packs' families and the built-in plain family,
which ``--packs-only`` leaves out (src/styles/packs.py, load_registry). The page starts in
``meta.style``, else the ``start_style`` setting, else the registry's default; a setting that
names no loaded style stops every build and pptx run. A clip too large to inline or online is
linked instead, and
the build prints one line per linked clip naming the slide and what must be present when it is
shown. A style registry or pack error prints one line per finding; a deck that cannot be read,
an unknown ``meta.style`` or ``start_style`` setting prints one line naming what fails; every
poster, picture or clip that cannot be read prints one line each; a deck with findings prints
one line per finding, prefixed with the deck file, to stderr.
Either way it writes nothing and exits 1. While a deck is in the making, each open slide
(src/deck/open_slides.py) carries an owner chip and every slide a draft note. ``--final`` refuses
a deck with any open slide, printing one line per open slide to stderr, writing nothing and
exiting 1; otherwise it writes no working mark.

A slide may name a default slide of the library (src/library/) with ``use: <kind>/<variant>``
and set only the fields it changes; every command resolves those slides before the strict check
(src/deck/uses.py), and an unknown ``use`` is a finding. A library entry that cannot load prints
one line naming it and exits 1, whatever other command.

``pitch import <file.pptx> <folder>`` drafts a deck.yaml and its pictures in the folder from a
PowerPoint file (src/ingest/command.py). It loads neither the settings nor the library, so
neither stops it.

``pitch check <deck.yaml> [--brand-pack <folder>]... [--packs-only]`` is the plain build (no
``--final``) stopped before it renders and writes: the same steps, options and lines, so it
refuses exactly what that build refuses. What is wrong with the deck (a finding without the
deck prefix, an unknown ``meta.style``, a poster, picture or clip that cannot be read) goes to
stdout; what stops the command (a deck that cannot be read, a registry or pack error, an
unknown ``start_style`` setting) to stderr. It exits 1 on any of them, else 0 saying nothing.
``pitch owners <deck.yaml>`` reads and strictly checks the deck, then prints one line per
owner with their open slides, or ``no open slides``, and exits 0; a deck that cannot be read
or has findings prints why on stderr and exits 1. Every verb exits 0 done, 1 refused and 2
on wrong usage (the argument parser's own exit, its message on stderr). ``pitch schema [-o FILE]``
writes the deck's JSON Schema, built from the same definition, to FILE or to stdout.
``pitch library`` lists the library and ``pitch library add`` lifts a deck's slide into it
(src/deck/library_command.py).

``pitch pptx <deck.yaml> [--style <name>] [-o <out.pptx>]`` draws the checked deck as an
editable PowerPoint file (src/powerpoint/command.py), by default ``build/deck.pptx`` beside the
deck next to the build's ``deck.html``; it never overwrites a file. ``pitch preflight
<file.pptx>`` checks a PowerPoint file before it is sent and writes nothing
(src/preflight/command.py).
"""

import argparse
import json
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING

from src.deck import library_command
from src.deck.layouts import Layout, load_layouts, models
from src.deck.library import Library, load_library
from src.deck.loader import check_setting, read_deck, start_style, to_deck
from src.deck.open_slides import open_slides, owner_lines
from src.deck.schema import build_deck_schema
from src.deck.structure import Deck, DeckError, DefinitionError, SlideBase
from src.deck.uses import resolve_and_check
from src.files import Files, FileSystem
from src.html.media import SlideMedia, resolve_media
from src.html.render import load_assets, render
from src.ingest import command as ingest
from src.powerpoint import command as pptx
from src.preflight import command as preflight
from src.styles.contract import StyleError, StyleRegistry
from src.styles.packs import load_registry

if TYPE_CHECKING:
    from src.config import Settings

Models = Mapping[str, type[SlideBase]]
Layouts = Mapping[str, Layout]


def main(
    argv: list[str] | None = None,
    files: Files | None = None,
    config: Settings | None = None,
) -> int:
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
        return 0 if _ready(args, files, _settings(config), library, layouts) else 1
    if args.command == "build":
        args.out = args.out or build_output(args.deck, "deck.html")
        return _build(args, files, _settings(config), library, found)
    if args.command == "library":
        return library_command.add(args, files, layouts, library)
    if args.command == "owners":
        return _owners(files, args.deck, layouts, library)
    if args.command == "pptx":
        args.out = args.out or build_output(args.deck, "deck.pptx")
        return pptx.run(args, files, _settings(config), layouts, library)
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


def _build(
    args: argparse.Namespace,
    files: Files,
    config: Settings,
    library: Library,
    found: Layouts,
) -> int:
    """``pitch build``: the plain build's steps, then ``--final``, the render and the write."""
    ready = _ready(args, files, config, library, models(found))
    if ready is None:
        return 1
    deck, styles, start, media = ready
    if args.final and _still_open(deck, args.deck.name):
        return 1
    # A final build reaches here only with no open slide, so the page carries no mark.
    page = render(deck, load_assets(files, found), styles, start, media)
    files.write_text(args.out, page)
    print(f"wrote {args.out} ({len(deck.slides)} slides)")
    for notice in filter(None, (item.notice for item in media.values())):
        print(notice)
    return 0


def _ready(
    args: argparse.Namespace,
    files: Files,
    config: Settings,
    library: Library,
    layouts: Models,
) -> tuple[Deck, StyleRegistry, str, dict[int, SlideMedia]] | None:
    """The plain build's steps up to and including the media, in its order, for build and
    check: what the build renders, or None after printing the first step's refusal. What
    stops the command (a deck that cannot be read among it) goes to stderr; what is wrong with
    the deck goes to stdout for check, and for build to stderr, each finding prefixed with the
    deck file."""
    building = args.command == "build"
    wrong = sys.stderr if building else sys.stdout
    packs = args.brand_packs or config.brand_packs
    try:
        styles = load_registry(files, packs, args.packs_only)
    except StyleError as err:
        print(err, file=sys.stderr)
        return None
    try:
        data = read_deck(files, args.deck)
    except DeckError as err:
        print(err, file=sys.stderr)
        return None
    data, findings = resolve_and_check(data, library, layouts)
    prefix = f"{args.deck.name}: " if building else ""
    for finding in findings:
        print(f"{prefix}{finding.message}", file=wrong)
    if findings:
        return None
    try:
        check_setting(styles, config.start_style)
    except DeckError as err:
        print(err, file=sys.stderr)
        return None
    deck = to_deck(data, layouts)
    try:
        start = start_style(deck, styles, args.deck, config.start_style)
        return deck, styles, start, resolve_media(files, args.deck, args.out, deck)
    except DeckError as err:
        print(err, file=wrong)
        return None


def _still_open(deck: Deck, name: str) -> bool:
    """Whether the deck has an open slide; prints one line per open slide to stderr."""
    still_open = open_slides(deck)
    for slide in still_open:
        print(f"{name}: {slide.label}: {slide.reason}", file=sys.stderr)
    return bool(still_open)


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
