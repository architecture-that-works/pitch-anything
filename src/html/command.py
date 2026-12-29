"""``pitch build`` and ``pitch check``: the steps that turn a deck.yaml into the one page.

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

``pitch check <deck.yaml> [--brand-pack <folder>]... [--packs-only]`` is the plain build (no
``--final``) stopped before it renders and writes: the same steps, options and lines, so it
refuses exactly what that build refuses. What is wrong with the deck (a finding without the
deck prefix, an unknown ``meta.style``, a poster, picture or clip that cannot be read) goes to
stdout; what stops the command (a deck that cannot be read, a registry or pack error, an
unknown ``start_style`` setting) to stderr. It exits 1 on any of them, else 0 saying nothing."""

import argparse
import sys
from collections.abc import Mapping
from typing import TYPE_CHECKING

from src.deck.layouts import Layout, models
from src.deck.library import Library
from src.deck.loader import check_setting, read_deck, start_style, to_deck
from src.deck.open_slides import open_slides
from src.deck.structure import Deck, DeckError, SlideBase
from src.deck.uses import resolve_and_check
from src.files import Files
from src.html.media import SlideMedia, resolve_media
from src.html.render import load_assets, render
from src.styles.contract import StyleError, StyleRegistry
from src.styles.packs import load_registry

if TYPE_CHECKING:
    from src.config import Settings

Models = Mapping[str, type[SlideBase]]
Layouts = Mapping[str, Layout]


def build(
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


def check(
    args: argparse.Namespace,
    files: Files,
    config: Settings,
    library: Library,
    layouts: Models,
) -> int:
    """``pitch check``: the plain build stopped before it renders and writes."""
    return 1 if _ready(args, files, config, library, layouts) is None else 0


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
