"""``pitch import <file.pptx> <target-folder>``: draft a deck.yaml from a PowerPoint file
(src/ingest/importer.py). It writes ``deck.yaml`` and the slides' pictures into the target
folder, prints the import report and exits 0. A file that cannot be read or imported, or a
target folder that already holds a deck.yaml or a file of a picture's name, prints one line to
stderr, writes nothing and exits 1; a target folder that cannot be written prints one line
naming it and exits 1. It reads neither the settings nor the slide library."""

import argparse
import sys
from pathlib import Path
from typing import Any

from src.files import Files
from src.ingest.importer import DECK_FILE, WriteError, import_pptx
from src.ingest.powerpoint import IngestError

DESCRIPTION = "Draft a deck.yaml from a PowerPoint file (.pptx)."


def add_parser(sub: Any) -> None:
    """The ``import`` verb on the command line's subparsers."""
    parser = sub.add_parser("import", help=DESCRIPTION, description=DESCRIPTION)
    parser.add_argument("source", type=Path, help="the PowerPoint file (.pptx)")
    parser.add_argument("target", type=Path, help="the folder to write deck.yaml into")


def run(args: argparse.Namespace, files: Files) -> int:
    deck = args.target / DECK_FILE
    if files.exists(deck):
        print(f"{deck}: already exists; nothing written", file=sys.stderr)
        return 1
    try:
        report = import_pptx(files, args.source, files, args.target)
    except WriteError as err:
        print(err, file=sys.stderr)
        return 1
    except OSError as err:
        print(f"{args.source.name}: cannot be read ({err.strerror})", file=sys.stderr)
        return 1
    except IngestError as err:
        print(f"{args.source.name}: {err}", file=sys.stderr)
        return 1
    print(report.render())
    return 0
