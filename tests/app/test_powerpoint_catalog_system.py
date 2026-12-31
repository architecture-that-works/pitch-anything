"""The catalog, every layout's example in one deck, exported through ``pitch pptx`` with one
start of an installed browser: every text the page shows is live text in a shape that lies inside
its slide, and of ``tabs`` and ``cycle`` only the open panel is in the file, with one notice per
slide. The expected texts are those of the built page's markup, never those of the export's own
reading, so a text the reader misses fails here. What CSS writes (``content``) is not in the
markup: its rows are in ``test_page_reading_system.py``."""

import contextlib
import io
import math
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Any

import pytest
from building import catalog, installed_browser, sections
from pptx import Presentation
from test_powerpoint import text_of

from src.cli import main
from src.config import Settings
from src.deck.layouts import load_layouts
from src.files import FileSystem

pytestmark = pytest.mark.system

LAYOUTS = sorted(load_layouts(FileSystem()))  # the order of the catalog's slides
PIXEL = 7_620  # EMU: what rounding may put a box over the edge
# Without an end tag, so they open nothing.
VOID = {"br", "circle", "ellipse", "hr", "img", "input", "line", "path", "polygon", "rect"}  # fmt: skip
# Not shown, or drawn by the page around the layout; the table is for screen readers only.
UNSEEN = {"style", "script", "title", "trend-table", "signature", "tracker", "owner-chip", "draft-note"}  # fmt: skip


class Shown(HTMLParser):
    """The texts of a slide's markup: those the page shows, and those of its closed panels."""

    def __init__(self, section: str) -> None:
        super().__init__()
        self.texts: list[str] = []
        self.closed: list[str] = []
        self.panels = 0
        self._choices: list[bool] = []  # one per radio: whether it is checked
        self._open: list[list[str] | None] = [
            self.texts
        ]  # where each element's text goes
        self.feed(section.partition(">")[2])
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        given = dict(attrs)
        if tag == "input":
            self._choices.append("checked" in given)
        if tag in VOID:
            return
        into = self._open[-1]
        if UNSEEN & {tag, *(given.get("class") or "").split()}:
            into = None
        elif "data-panel" in given:
            into = self.texts if self._choices[self.panels] else self.closed
            self.panels += 1
        self._open.append(into)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """An element closed in its own tag holds no text."""

    def handle_endtag(self, tag: str) -> None:
        if tag not in VOID:
            self._open.pop()

    def handle_data(self, data: str) -> None:
        into, text = self._open[-1], _spaced(data)
        if into is not None and text:
            into.append(text)


@dataclass
class Slide:
    """A slide of the catalog: where it is, what its page shows, and the text of each shape
    that lies inside it, from which each text found is taken out."""

    where: str
    page: Shown
    left: list[str]
    missing: list[str] = field(default_factory=list)

    def take(self) -> None:
        """Take each shown text out of a shape once, the longest first, so a text shown twice
        is needed twice and a short one is not found in a longer one. The file holds a text as
        the deck writes it, so one shown in capitals needs no other comparison."""
        for text in sorted(self.page.texts, key=len, reverse=True):
            holder = next(
                (n for n, held in enumerate(self.left) if held == text),
                next((n for n, held in enumerate(self.left) if text in held), None),
            )
            if holder is None:
                self.missing.append(text)
            else:
                self.left[holder] = self.left[holder].replace(text, "", 1).strip()


@dataclass
class Exported:
    slides: list[Slide]
    printed: list[str]


def _spaced(text: str) -> str:
    return " ".join(text.split())


def _closed(panels: int) -> str:
    return "1 closed panel is" if panels == 1 else f"{panels} closed panels are"


def _inside(shape: Any, presentation: Any) -> bool:
    """Whether ``shape``, turned as it is, lies inside the slide."""
    angle = math.radians(shape.rotation)
    cos, sin = abs(math.cos(angle)), abs(math.sin(angle))
    x, y = shape.left + shape.width / 2, shape.top + shape.height / 2
    w, h = (
        (shape.width * cos + shape.height * sin) / 2,
        (shape.width * sin + shape.height * cos) / 2,
    )
    return (
        min(x - w, y - h) >= -PIXEL
        and x + w <= presentation.slide_width + PIXEL
        and y + h <= presentation.slide_height + PIXEL
    )


@pytest.fixture(scope="module")
def exported(tmp_path_factory: pytest.TempPathFactory) -> Exported:
    """The catalog built as a page and exported with the real page reader, once."""
    installed_browser()
    folder = tmp_path_factory.mktemp("catalog")
    page, out = catalog(folder), folder / "deck.pptx"
    args = ["pptx", str(folder / "deck.yaml"), "-o", str(out)]
    said, wrong = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(said), contextlib.redirect_stderr(wrong):
        code = main(args, FileSystem(), Settings(brand_packs=[], start_style=None))
    assert (code, wrong.getvalue()) == (0, "")

    presentation: Any = Presentation(str(out))
    slides = [
        Slide(
            f"slide {n} ({name})",
            Shown(section),
            [_spaced(text_of(s)) for s in drawn.shapes if _inside(s, presentation)],
        )
        for n, (name, section, drawn) in enumerate(
            zip(LAYOUTS, sections(page), presentation.slides, strict=True), 1
        )
    ]
    for slide in slides:
        slide.take()
    return Exported(slides, said.getvalue().splitlines())


def test_every_text_the_page_shows_is_live_text_inside_its_slide(
    exported: Exported,
) -> None:
    """Budget 3 seconds (tests/README.md § Time), spent in the shared export: a build of the
    whole catalog, one browser start and the file written and read back."""
    assert [s.where for s in exported.slides if not s.page.texts] == []
    lines = [
        f'{s.where}: "{text}" is not in the file, or not inside its slide'
        for s in exported.slides
        for text in s.missing
    ]
    assert lines == [], "\n".join(lines)


def test_only_the_open_panel_is_in_the_file_and_the_closed_ones_are_counted(
    exported: Exported,
) -> None:
    summary, *notices = exported.printed
    assert f"({len(LAYOUTS)} slides, " in summary
    with_panels = [s for s in exported.slides if s.page.panels]
    assert {s.where.split("(")[1].rstrip(")") for s in with_panels} >= {"tabs", "cycle"}
    assert notices == [
        f"{s.where}: {_closed(s.page.panels - 1)} not in the file" for s in with_panels
    ]
    # The names of closed steps stand on the ring too: those are already taken out.
    found = [
        f'{s.where}: "{text}"'
        for s in with_panels
        for text in s.page.closed
        if any(text in held for held in s.left)
    ]
    assert found == [], "\n".join(found)
