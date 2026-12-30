"""What the application's tests share: a deck built through the command line, held in memory (at
its own path or a made-up one) or written into a temporary folder, the library's default deck,
the slides of the page it builds, the catalog, the installed browser and a page reader that needs none."""

import copy
import os
import shutil
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest
import yaml

from src.browser.find import BROWSERS, find_browser
from src.cli import main
from src.deck.layouts import LAYOUTS_DIR, load_layouts
from src.deck.library import DEFAULT_DECK, load_library
from src.deck.loader import read_deck
from src.deck.structure import Deck
from src.deck.uses import resolve_uses
from src.files import FileSystem
from src.powerpoint.reading_items import (
    PageReading,
    Place,
    Run,
    SlideReading,
    TextBlock,
)
from src.styles.contract import Gradient

DECK = Path("/decks/deck.yaml")
OUT = Path("/decks/build/deck.html")
# The canvas's example and the boxes its tests place by hand: a shape and an arrow.
CANVAS_EXAMPLE = LAYOUTS_DIR / "canvas" / "example.yaml"
CANVAS_BOX = {"x": 10, "y": 20, "w": 30, "h": 40}
CANVAS_ARROW = {"kind": "arrow", "x": 10, "y": 20, "w": 30, "h": 10}


class FakeFiles:
    """The given files in memory, reads of media and writes (text and binary) recorded; every
    other file (the page's own, the layouts, the styles) comes from disk."""

    def __init__(self, files: Mapping[Path, str | bytes]) -> None:
        self.files = files
        self.sizes: dict[Path, int] = {}
        self.read: list[Path] = []
        self.writes: dict[Path, str] = {}
        self.binary: dict[Path, bytes] = {}

    def read_text(self, path: Path) -> str:
        value = self.files.get(path)
        return value if isinstance(value, str) else FileSystem().read_text(path)

    def read_bytes(self, path: Path) -> bytes:
        self.read.append(path)
        value = self.files.get(path)
        return value if isinstance(value, bytes) else FileSystem().read_bytes(path)

    def exists(self, path: Path) -> bool:
        """A held file, a folder holding one, or a path on disk."""
        held = path in self.files or any(path in p.parents for p in self.files)
        return held or FileSystem().exists(path)

    def size(self, path: Path) -> int:
        return self.sizes[path] if path in self.sizes else len(self.read_bytes(path))

    def list_names(self, folder: Path, suffix: str) -> list[str]:
        held = {p.name.removesuffix(suffix) for p in self._held(folder, suffix)}
        return sorted(held | set(_on_disk(FileSystem().list_names, folder, suffix)))

    def list_folders(self, folder: Path) -> list[str]:
        held = {p.parent.name for p in self.files if p.parent.parent == folder}
        return sorted(held | set(_on_disk(FileSystem().list_folders, folder)))

    def _held(self, folder: Path, suffix: str) -> list[Path]:
        return [p for p in self.files if p.parent == folder and p.name.endswith(suffix)]

    def write_text(self, path: Path, text: str) -> None:
        self.writes[path] = text

    def create_bytes(self, path: Path, data: bytes) -> None:
        if self.exists(path) or path in self.binary:
            raise FileExistsError(path)
        self.binary[path] = data


def _on_disk(listing: Any, folder: Path, *args: str) -> list[str]:
    """A folder's listing on disk; a folder that is only in memory lists nothing."""
    return listing(folder, *args) if folder.is_dir() else []


def build_text(deck_text: str, *flags: str) -> tuple[int, FakeFiles]:
    """Build a deck held in memory; the page is ``files.writes[OUT]``."""
    files = FakeFiles({DECK: deck_text})
    return main(["build", str(DECK), *flags], files), files


def build_at(path: Path, deck: dict[str, Any], *flags: str) -> tuple[int, FakeFiles]:
    """Build ``deck`` held in memory at ``path``, so the files it names (a poster, a library
    entry's picture) are read beside ``path`` on disk; the page is ``files.writes[OUT]``."""
    files = FakeFiles({path: yaml.safe_dump(deck, sort_keys=False)})
    return main(["build", str(path), "-o", str(OUT), *flags], files), files


def default_deck() -> dict[str, Any]:
    """The library's default deck with its ``use`` slides resolved: every layout but the
    brief at least once."""
    files = FileSystem()
    deck, findings = resolve_uses(read_deck(files, DEFAULT_DECK), load_library(files))
    assert findings == []
    return deck


def build_deck(folder: Path, deck: dict[str, Any], *flags: str) -> tuple[int, str]:
    """Build a deck written into ``folder`` with ``pitch build`` and ``flags``; the page is
    empty when the build fails."""
    source = folder / "deck.yaml"
    source.write_text(yaml.safe_dump(deck, sort_keys=False), encoding="utf-8")
    out = folder / "deck.html"
    code = main(["build", str(source), "-o", str(out), *flags])
    return code, out.read_text(encoding="utf-8") if out.exists() else ""


def installed_browser() -> Path:
    """The browser the application finds. With none, the test skips with the reason, and fails
    with it on a GitHub-hosted runner, where every pull request check runs."""
    found = find_browser()
    if found is not None:
        return found
    reason = f"no installed browser ({', '.join(b.name for b in BROWSERS)})"
    if os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted":
        pytest.fail(reason)
    pytest.skip(reason)


def fake_page_reader(deck: Deck, style: str) -> PageReading:
    """A page reader without a browser: each slide's title alone, marked, on one colour."""
    return PageReading(
        tuple(
            SlideReading(
                Gradient(("#ffffff",), 180),
                (
                    TextBlock(
                        "Title",
                        Place(100, 100, 1000, 100),
                        "left",
                        50,
                        True,
                        (
                            Run(
                                str(getattr(s, "title", s.pattern)),
                                "Arial",
                                40,
                                True,
                                "#000000",
                                0,
                                False,
                            ),
                        ),
                    ),
                ),
            )
            for s in deck.slides
        )
    )


def example(name: str) -> dict[str, Any]:
    """The example of layout ``name``: a deck of one slide."""
    return read_deck(FileSystem(), LAYOUTS_DIR / name / "example.yaml")


def catalog(folder: Path, *ahead: dict[str, Any]) -> str:
    """The catalog built in ``folder``: one slide per layout from its example, in layout-name
    order, after the slides ``ahead``, with the journey example's stations and the demo's poster
    beside the deck (deck.yaml)."""
    slides = [
        slide
        for name in sorted(load_layouts(FileSystem()))
        for slide in example(name)["slides"]
    ]
    shutil.copy(LAYOUTS_DIR / "demo" / "poster.svg", folder / "poster.svg")
    code, page = build_deck(
        folder, {"meta": example("journey")["meta"], "slides": [*ahead, *slides]}
    )
    assert code == 0
    return page


def example_text(name: str) -> str:
    """The example of layout ``name`` as it is written."""
    return (LAYOUTS_DIR / name / "example.yaml").read_text(encoding="utf-8")


def single(name: str, slide: dict[str, Any] | None = None) -> dict[str, Any]:
    """The example deck of layout ``name``, or the same deck with ``slide`` in its place."""
    held = example(name)
    return held if slide is None else {**held, "slides": [slide]}


# Two invented brand packs (ADR-009: nothing of a real organisation is stored here), each held
# in memory or written at test time into a folder outside the source tree. Switches break the
# Fernhollow Studio pack one way at a time; Brightwater Notes dresses the built-in neutral family.
FONT = "ui-sans-serif, system-ui, sans-serif"
MONO = "ui-monospace, Menlo, Consolas, monospace"
LIGHT = {
    "--bg": "#FFFFFF",
    "--surface": "#F4F6F2",
    "--text": "#13201A",
    "--muted": "#3F5248",
    "--accent": "#337D5A",
    "--accent-text": "#2A5F46",
    "--track": "#D9DED9",
    "--font-display": FONT,
    "--font-body": FONT,
    "--font-mono": MONO,
}
DARK = {
    **LIGHT,
    "--bg": "#10201A",
    "--surface": "#0A1712",
    "--text": "#F1F5F2",
    "--muted": "#C3D0C8",
    "--accent": "#5FC49A",
    "--accent-text": "#8FDAB8",
    "--track": "#24372E",
}
# A mid-blue that passes as a rule but not as small text on white.
WEAK_ACCENT_TEXT = "#4A90D9"
SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><circle r="4"/></svg>'
)
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
# Two more invented marks, each a different file: a dark logo and a square emblem.
SVG_DARK = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><circle r="2"/></svg>'
)
EMBLEM = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect/></svg>'
# Invented font files: only the WOFF2 signature makes a file a font to the check.
WOFF2 = b"wOF2" + b"\x00" * 12
FONT_FILES = {
    "display.woff2": WOFF2,
    "display.woff": b"wOFF" + b"\x00" * 12,
    "display.ttf": WOFF2,
    "huge.woff2": b"wOF2" + b"\x00" * (128 * 1024),
}
BRAND_FONT = '"Fernhollow Sans", ui-sans-serif, system-ui, sans-serif'
LINE = "Brightwater Notes · invented for tests"
PACKS = Path("/packs")


def pack_files(root: Path = PACKS, **switches: Any) -> dict[Path, str | bytes]:
    """The Fernhollow Studio pack's files in ``root/fernhollow``. Switches: ``weak_accent``,
    ``no_dark``, ``unknown_key`` (bool), ``mark`` (the primary mark's file), ``template`` (the
    template file the manifest names), ``family`` (the family id), ``fonts`` (the family's fonts
    mapping), ``display`` (both styles' display stack) and ``dark_display`` (the dark style's
    display stack)."""
    family = switches.get("family", "fernhollow")
    display = switches.get("display", FONT)
    light = {**LIGHT, "--font-display": display}
    if switches.get("weak_accent", False):
        light["--accent-text"] = WEAK_ACCENT_TEXT
    dark = {**DARK, "--font-display": switches.get("dark_display", display)}
    variants = {"light": f"{family}-light", "dark": f"{family}-dark"}
    styles = {f"{family}-light": light, f"{family}-dark": dark}
    if switches.get("no_dark", False):
        del variants["dark"], styles[f"{family}-dark"]
    fonts = {"fonts": switches["fonts"]} if "fonts" in switches else {}
    manifest: dict[str, Any] = {
        "name": "fernhollow-studio",
        "families": {family: {"label": "Fernhollow Studio", **variants, **fonts}},
        "styles": styles,
        "marks": {"primary": switches.get("mark", "mark.svg")},
        "pptx_template": switches.get("template", "template.pptx"),
    }
    if switches.get("unknown_key", False):
        manifest["colours"] = {}
    held: dict[str, str | bytes] = {
        **FONT_FILES,
        "template.pptx": b"PK\x03\x04 placeholder",
        "mark.svg": SVG,
        "mark.png": PNG,
        "mark.gif": b"GIF89a",
        "pack.yaml": yaml.safe_dump(manifest),
    }
    return {root / "fernhollow" / name: data for name, data in held.items()}


def dressing_files(root: Path = PACKS, **manifest: Any) -> dict[Path, str | bytes]:
    """The Brightwater Notes pack's files in ``root/brightwater``: it dresses ``neutral`` with
    a light and a dark logo, an emblem and a signature line. A keyword replaces a manifest key;
    ``None`` leaves it out."""
    data = {
        "name": "brightwater-notes",
        "dresses": "neutral",
        "marks": {
            "primary": {"light": "logo-light.svg", "dark": "logo-dark.svg"},
            "emblem": "emblem.svg",
        },
        "footer": LINE,
        **manifest,
    }
    held: dict[str, str | bytes] = {
        "logo-light.svg": SVG,
        "logo-dark.svg": SVG_DARK,
        "emblem.svg": EMBLEM,
        "pack.yaml": yaml.safe_dump({k: v for k, v in data.items() if v is not None}),
    }
    return {root / "brightwater" / name: data for name, data in held.items()}


def write_files(held: Mapping[Path, str | bytes]) -> Path:
    """``held`` written to disk; the folder of the first file."""
    for path, data in held.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, bytes):
            path.write_bytes(data)
        else:
            path.write_text(data, encoding="utf-8")
    return next(iter(held)).parent


def write_pack(root: Path, **switches: Any) -> Path:
    """The Fernhollow Studio pack written into ``root/fernhollow`` (``pack_files``)."""
    return write_files(pack_files(root, **switches))


def sections(page: str) -> list[str]:
    return [s.split("</section>")[0] for s in page.split('<section class="slide"')[1:]]


def changed(data: dict[str, Any], path: str, value: Any) -> dict[str, Any]:
    """A copy of ``data`` with ``value`` at ``path`` (``cards.1.tag``, positions from 0);
    ``None`` leaves the key out."""
    data = copy.deepcopy(data)
    *parents, last = path.split(".")
    target: Any = data
    for part in parents:
        target = target[int(part) if part.isdigit() else part]
    key: Any = int(last) if last.isdigit() else last
    if value is None:
        del target[key]
    else:
        target[key] = value
    return data
