"""Placing a PowerPoint file's slides on their closest layouts (src/ingest/importer.py,
src/ingest/placing.py) over files in memory: an invented .pptx in (tests/app/pptx_factory.py,
ADR-009), the deck the importer writes, its pictures and its report. The importer checks the
deck strictly before it writes, so every row's deck passes the check."""

from pathlib import Path
from typing import Any

import pytest
import yaml
from building import FakeFiles
from pptx_factory import (
    COLOURS,
    MAJOR_FONT,
    MINOR_FONT,
    PICTURE,
    as_linked,
    as_webp,
    bullets,
    chart,
    crowded,
    deck,
    picture,
    two_columns,
    webp,
)
from pptx_factory import (
    title_slide as title,
)

from src.deck.check import visible_words
from src.deck.layouts import load_layouts, models
from src.deck.loader import to_deck
from src.files import FileSystem
from src.ingest.importer import import_pptx

pytestmark = pytest.mark.unit

SOURCE = Path("/drafts/draft.pptx")
TARGET = Path("/drafts/out")
FIVE = (
    title("Field notes from Lakeview", "A tour of an invented harbour"),
    bullets(
        "What we found",
        "Three piers, one ferry",
        "Gulls outnumber visitors",
        notes="Pause after the gulls.",
    ),
    picture("The north pier", "The pier at low tide"),
    two_columns(
        "Then and now",
        ["Then", "Wooden boards", "One lamp"],
        ["Now", "Stone slabs", "Ten lamps"],
    ),
    title("Questions?", "Thank you for listening"),
)


def imported(data: bytes) -> tuple[dict[str, Any], dict[str, bytes], str]:
    """The deck written for ``data``, the pictures written by name, and the report."""
    files = FakeFiles({SOURCE: data})
    report = import_pptx(files, SOURCE, files, TARGET)
    pictures = {path.name: blob for path, blob in files.binary.items()}
    return yaml.safe_load(files.writes[TARGET / "deck.yaml"]), pictures, report.render()


PIER = {"kind": "image", "src": "slide03-1.png", "caption": "The pier at low tide"}
LINES = [f"Point number {i}" for i in range(1, 8)]
# Each file: the slides the deck holds, the pictures written and lines of the report.
PLACING = {
    "five slides on their closest layouts": (
        deck(*FIVE),
        [
            {"pattern": "cover", "title": "Field notes from Lakeview",
             "subtitle": "A tour of an invented harbour"},
            {"pattern": "split", "title": "What we found",
             "bullets": ["Three piers, one ferry", "Gulls outnumber visitors"],
             "notes": "Pause after the gulls."},
            {"pattern": "split", "title": "The north pier", "visual": PIER},
            {"pattern": "compare", "title": "Then and now", "left_label": "Then",
             "right_label": "Now", "rows": [
                 {"left": "Wooden boards", "right": "Stone slabs"},
                 {"left": "One lamp", "right": "Ten lamps"}]},
            {"pattern": "closing", "title": "Questions?", "sub": "Thank you for listening"},
        ],
        ["slide03-1.png"],
        ['slide 1 "Field notes from Lakeview": cover, fallback: no',
         'slide 2 "What we found": split, fallback: no',
         'slide 3 "The north pier": split, fallback: no',
         'slide 4 "Then and now": compare, fallback: no',
         'slide 5 "Questions?": closing, fallback: no'],
    ),
    "a bullets slide becomes a split with its note": (
        deck(bullets("Harbour hours", "Open at dawn", "Closed at dusk", notes="Smile.")),
        [{"pattern": "split", "title": "Harbour hours",
          "bullets": ["Open at dawn", "Closed at dusk"], "notes": "Smile."}],
        [],
        ['slide 1 "Harbour hours": split, fallback: no',
         f"theme fonts: major {MAJOR_FONT}, minor {MINOR_FONT}",
         "theme colours: " + ", ".join(f"{k} #{v}" for k, v in COLOURS.items())],
    ),
    "a chart is named and its text kept": (
        deck(chart("Visits so far", "Visits per week", "Steady growth")),
        [{"pattern": "split", "title": "Visits so far",
          "bullets": ["Steady growth", "Visits per week"]}],
        [],
        ['slide 1 "Visits so far": split, fallback: yes',
         '  not placed: Visits chart (chart) "Visits per week"'],
    ),
    "a table, a group and an extra picture are named and every picture written": (
        deck(crowded("Harbour lamps", ["Old lamp", "New lamp"], "Since 1920")),
        [{"pattern": "split", "title": "Harbour lamps",
          "bullets": ["Old lamp", "New lamp", "Since 1920"],
          "visual": {"kind": "image", "src": "slide01-1.png"}}],
        ["slide01-1.png", "slide01-2.png", "slide01-3.png"],
        ['slide 1 "Harbour lamps": split, fallback: yes',
         "  not placed: Picture 4 (picture), written as slide01-2.png",
         '  not placed: Lamp table (table) "Old lamp / New lamp"',
         '  not placed: Badge (group) "Since 1920", written as slide01-3.png'],
    ),
    "a webp picture is kept as written": (
        as_webp(deck(picture("The north pier", "The pier at low tide")), webp()),
        [{"pattern": "split", "title": "The north pier",
          "visual": {**PIER, "src": "slide01-1.webp"}}],
        ["slide01-1.webp"],
        [],
    ),
    "a linked picture is named and its slide still imported": (
        as_linked(deck(picture("The north pier", "The pier at low tide"),
                       bullets("Next stop", "The ferry"))),
        [{"pattern": "split", "title": "The north pier", "bullets": ["The pier at low tide"]},
         {"pattern": "closing", "title": "Next stop", "sub": "The ferry"}],
        [],
        ['slide 1 "The north pier": split, fallback: no',
         "  not placed: Picture Placeholder 2 (other)"],
    ),
    "text longer than a layout holds continues on the next slide": (
        deck(bullets("Many points", *LINES)),
        [{"pattern": "split", "title": "Many points", "bullets": LINES[:5]},
         {"pattern": "split", "title": "Many points", "bullets": LINES[5:]}],
        [],
        ['slide 1 "Many points": split, fallback: no, continued over 2 slides'],
    ),
}  # fmt: skip


@pytest.mark.parametrize(
    ("data", "slides", "pictures", "lines"), PLACING.values(), ids=PLACING
)
def test_each_slide_lands_on_its_closest_layout_and_the_report_names_the_rest(
    data: bytes, slides: list[dict[str, Any]], pictures: list[str], lines: list[str]
) -> None:
    written, files, report = imported(data)

    assert written["slides"] == slides
    assert sorted(files) == pictures
    assert set(lines) <= set(report.splitlines())


@pytest.mark.parametrize(
    ("data", "title"),
    [
        (deck(*FIVE), "Field notes from Lakeview"),
        (deck(bullets("Harbour hours", "Open at dawn"), core_title="Harbour guide"), "Harbour guide"),
    ],
    ids=["the first slide's title", "the core title"],
)  # fmt: skip
def test_meta_title_is_the_core_title_else_the_first_slide_s(
    data: bytes, title: str
) -> None:
    assert imported(data)[0]["meta"] == {"title": title}


def test_a_picture_is_written_as_read_and_notes_are_not_visible_words() -> None:
    written, pictures, _ = imported(deck(*FIVE))

    assert pictures["slide03-1.png"] == PICTURE
    slide = to_deck(written, models(load_layouts(FileSystem()))).slides[1]
    assert visible_words(slide) == visible_words(
        slide.model_copy(update={"notes": None})
    )
