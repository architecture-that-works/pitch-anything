"""``pitch library`` prints one line per library entry, sorted: kind, variant, layout and title,
separated by tabs, and exits 0. ``pitch library add <deck.yaml> --slide <n> --as
<kind>/<variant> --title <line> --when <line>`` lifts slide n (from 1) of a deck, resolved, into
a new library entry (src/library/<kind>/<variant>.yaml, created exclusively) and inserts its
``use:`` line into the default deck as text, after the last line of its kind or else at the end
of the slides. A malformed or existing name, a title or when that is not one line, a deck that
cannot be read or has findings, a missing slide number, an open slide, a slide naming a local
file, or a default deck that would not pass the check prints one line each to stderr, writes
nothing and exits 1. Files go through the file interface of src/files.py."""

import argparse
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml

from src.deck.library import (
    DEFAULT_DECK,
    Entry,
    Library,
    entry_path,
    entry_problem,
    entry_text,
    lift_problem,
    name_problem,
    with_use_line,
)
from src.deck.loader import read_deck
from src.deck.structure import DeckError, SlideBase
from src.deck.uses import resolve_and_check
from src.files import Files

Models = Mapping[str, type[SlideBase]]


def add_parser(sub: Any) -> None:
    """The ``library`` verb, and its optional ``add`` action, on the command line's
    subparsers."""
    library = sub.add_parser(
        "library", help="list the default slides a deck can name with use: kind/variant"
    )
    actions = library.add_subparsers(dest="action", required=False)
    add = actions.add_parser(
        "add", help="lift a slide of a deck into the library as a default slide"
    )
    add.add_argument("deck", type=Path, help="the deck's YAML file")
    add.add_argument(
        "--slide", type=int, required=True, help="the slide's number, from 1"
    )
    add.add_argument(
        "--as", dest="name", required=True, help="the new entry, as <kind>/<variant>"
    )
    add.add_argument("--title", required=True, help="what the slide is, in one line")
    add.add_argument("--when", required=True, help="when to use it, in one line")


def list_entries(library: Library) -> int:
    for name, entry in sorted(library.items()):
        kind, variant = name.split("/")
        print(f"{kind}\t{variant}\t{entry.layout}\t{entry.title}")
    return 0


def add(
    args: argparse.Namespace, files: Files, layouts: Models, library: Library
) -> int:
    """Lift one slide of a checked deck into the library and the default deck; every refusal
    is found before either file is written."""
    name: str = args.name
    refused = _name_refusal(args, files, library)
    if refused is not None:
        return _fail([refused])
    try:
        data = read_deck(files, args.deck)
    except DeckError as err:
        return _fail([str(err)])
    data, findings = resolve_and_check(data, library, layouts)
    if findings:
        return _fail([f"{args.deck.name}: {finding.message}" for finding in findings])
    slides = data["slides"]
    if not 1 <= args.slide <= len(slides):
        count = len(slides)
        return _fail(
            [f"{args.deck.name}: has no slide {args.slide}; it has {count} slides"]
        )
    slide = slides[args.slide - 1]
    text = entry_text(args.title, args.when, slide)
    problem = lift_problem(args.slide, slide) or entry_problem(
        name, yaml.safe_load(text)
    )
    if problem is not None:
        return _fail([f"{args.deck.name}: {problem}"])
    deck_text = with_use_line(files.read_text(DEFAULT_DECK), name)
    added = {**library, name: Entry(args.title.strip(), args.when.strip(), slide)}
    _, findings = resolve_and_check(yaml.safe_load(deck_text), added, layouts)
    if findings:
        return _fail([f"default deck: {finding.message}" for finding in findings])
    path = entry_path(name)
    try:
        files.create_bytes(path, text.encode("utf-8"))
    except FileExistsError:
        return _fail([f"library entry {name} already exists"])
    files.write_text(DEFAULT_DECK, deck_text)
    print(
        f"added {name} ({slide['pattern']}): {path} and its use: line in {DEFAULT_DECK}"
    )
    return 0


def _name_refusal(
    args: argparse.Namespace, files: Files, library: Library
) -> str | None:
    """Why the new entry's name, title or when cannot be written, or None."""
    problem = name_problem(args.name)
    if problem is not None:
        return f"library entry {args.name}: {problem}"
    if args.name in library or files.exists(entry_path(args.name)):
        return f"library entry {args.name} already exists"
    for option, value in (("--title", args.title), ("--when", args.when)):
        if not value.strip() or "\n" in value.strip():
            return f"{option} must be one line of text"
    return None


def _fail(lines: list[str]) -> int:
    for line in lines:
        print(line, file=sys.stderr)
    return 1
