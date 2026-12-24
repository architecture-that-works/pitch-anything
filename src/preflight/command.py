"""``pitch preflight <file.pptx> [--purpose NAME]``: checks a PowerPoint file before it is sent,
reading it only (the reader port of src/files.py; nothing is written). It prints one line per
finding, ``slide <n>: <severity> <rule>: <message>`` or ``file: …``, then the media, the hidden
slides, the fonts that are not theme fonts and the storyline. It exits 1 when a finding is an
error (``SEVERITY`` in src/preflight/rules.py) or the file cannot be read, printing the cause on stderr;
otherwise 0. The size limit is the ``pptx_size_limit_mb`` setting; the word budget is the one of
``--purpose`` (default ``briefing``)."""

import argparse
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any, get_args

from src.deck.structure import Purpose
from src.files import Reader
from src.ingest.powerpoint import IngestError
from src.preflight.reading import read_presentation
from src.preflight.rules import info, preflight

if TYPE_CHECKING:
    from src.config import Settings


def add_parser(sub: Any) -> None:
    """The ``preflight`` verb on the command line's subparsers."""
    parser = sub.add_parser(
        "preflight", help="check a PowerPoint file before it is sent; changes nothing"
    )
    parser.add_argument("file", type=Path, help="the .pptx file")
    parser.add_argument(
        "--purpose",
        choices=get_args(Purpose),
        default="briefing",
        help="the purpose whose word budget every shown slide gets (default: briefing)",
    )


def run(files: Reader, args: argparse.Namespace, config: Settings) -> int:
    path: Path = args.file
    if not files.exists(path):
        print(f"{path}: no such file", file=sys.stderr)
        return 1
    try:
        pres = read_presentation(files.read_bytes(path))
    except (IngestError, OSError) as err:
        print(f"{path.name}: {err}", file=sys.stderr)
        return 1
    lock = path.with_name("~$" + path.name)
    findings = preflight(
        pres,
        files.size(path),
        config.pptx_size_limit_mb,
        lock.name if files.exists(lock) else None,
        args.purpose,
    )
    for line in [f.line() for f in findings] + info(pres):
        print(line)
    return 1 if any(f.severity == "error" for f in findings) else 0
