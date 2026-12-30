"""What the page's reading script (src/html/page_reading.js) posts from an installed browser: one
slide with an invented element per rule (``fixtures/reading_kinds.html``) beside layouts whose
marks are borders, generated content, turned text, SVG and margins between inline texts. What is written from a reading needs no
browser and is in ``test_page_reading_unit.py``."""

import math
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from src.browser.capture import capture
from src.files import FileSystem
from src.html.reading_copy import load_reading_script, reading_copy
from src.powerpoint.from_page import draw_reading
from src.powerpoint.reading import parse_reading
from src.powerpoint.reading_items import (
    Item,
    PageReading,
    PathItem,
    ShapeItem,
    TextBlock,
)
from tests.app.building import build_deck, changed, example, installed_browser

pytestmark = pytest.mark.system

KINDS = Path(__file__).parent / "fixtures" / "reading_kinds.html"
STYLES = ("neutral-light", "atw-deep-water")
AXIS = {"label": "Closer to the hardware", "along": "rows"}


def read(folder: Path, style: str) -> PageReading:
    """The deck built in ``style`` into ``folder``, the kinds put into its first slide, read in
    the browser."""
    folder.mkdir()
    layers = changed(example("layers"), "slides.0.axis", AXIS)
    slides = [
        deck["slides"][0]
        for deck in (
            example("statement"), layers, example("checklist"), example("bricks"),
            example("tabs"),
        )
    ]  # fmt: skip
    meta = {"title": "Kinds", "style": style}
    code, page = build_deck(folder, {"meta": meta, "slides": slides})
    assert code == 0
    page = page.replace("</section>", f"{KINDS.read_text('utf-8')}</section>", 1)
    raw = capture(reading_copy(page, load_reading_script(FileSystem())))
    return parse_reading(raw, len(slides))


@pytest.fixture(scope="module")
def readings(tmp_path_factory: pytest.TempPathFactory) -> Mapping[str, PageReading]:
    """Both styles read at the same time: the two browser starts of this file."""
    installed_browser()
    folder = tmp_path_factory.mktemp("kinds")
    with ThreadPoolExecutor() as pool:
        read_in = [pool.submit(read, folder / style, style) for style in STYLES]
        return {style: r.result() for style, r in zip(STYLES, read_in, strict=True)}


@pytest.fixture(scope="module")
def kinds(
    readings: Mapping[str, PageReading],
) -> dict[str, Item]:
    return {item.name: item for item in readings[STYLES[0]].slides[0].items}


def words(item: object) -> list[str]:
    assert isinstance(item, TextBlock)
    return [run.text for run in item.runs]


def test_only_what_the_page_paints_is_read(kinds: Mapping[str, object]) -> None:
    """Budget 3 seconds (tests/README.md § Time): the first case waits for the browser."""
    assert words(kinds["Seen"]) == ["Only seen"]  # aria-hidden, and painted
    assert words(kinds["Half"]) == ["Half in sight"]  # a clip that leaves some of it
    assert not {"Unseen", "Wiped", "Gone"} & kinds.keys()


# The element's name and the text of its runs.
TEXTS = {
    "in capitals, as typed": ("Tag", ["As typed"]),
    "with a counter before it": ("Numbered", ["07. ", "Counted"]),
    "white space folded": ("Folded", ["One line ", "and strong"]),
    "the author's break kept": ("Kept", ["One\n  two"]),
    "a break element": ("Broken", ["One", "\n", "two"]),
    "a list's bullet": ("Entry marker", ["•"]),
    "no break where it wraps": ("Wrapped", ["several words on lines"]),
}


@pytest.mark.parametrize(("name", "runs"), TEXTS.values(), ids=TEXTS)
def test_a_text_is_read_as_the_author_wrote_it(
    kinds: Mapping[str, object], name: str, runs: list[str]
) -> None:
    assert words(kinds[name]) == runs


def test_each_run_has_what_the_page_computes_for_it(
    kinds: Mapping[str, object],
) -> None:
    folded, tag, linked = (kinds[n] for n in ("Folded", "Tag", "Linked"))
    assert isinstance(folded, TextBlock)
    assert isinstance(tag, TextBlock) and isinstance(linked, TextBlock)

    assert [(r.bold, r.italic) for r in folded.runs] == [(False, False), (True, False)]
    assert (tag.runs[0].caps, folded.runs[0].caps) == (True, False)
    assert linked.runs[0].link == "https://example.org/"


# The element's name and the gap after each of its runs.
GAPS = {
    "an end margin, then nested start margins": ("Apart", [6, 5, 0]),
    "an empty element's, and none of a hidden one": ("Parted", [7, 0]),
    "of generated content": ("Numbered", [5, 0]),
    "none beside the author's break": ("Broken", [0, 0, 0]),
    "none without a margin": ("Folded", [0, 0]),
}


@pytest.mark.parametrize(("name", "gaps"), GAPS.values(), ids=GAPS)
def test_a_margin_between_two_inline_texts_is_the_gap_after_the_first(
    kinds: Mapping[str, object], name: str, gaps: list[float]
) -> None:
    item = kinds[name]
    assert isinstance(item, TextBlock)
    assert [run.gap for run in item.runs] == gaps


@pytest.mark.parametrize("label", ["For", "Limit"])
def test_the_labels_of_bricks_keep_the_margin_after_them(
    readings: Mapping[str, PageReading], label: str
) -> None:
    items = readings[STYLES[0]].slides[3].items
    lines = [i.runs for i in items if isinstance(i, TextBlock) and words(i)[0] == label]

    assert len(lines) == 5  # one for each brick of the example
    for first, following in lines:
        assert first.gap == pytest.approx(0.3 * first.size, abs=0.01)
        assert following.text.startswith(" ")


def test_generated_and_one_sided_borders_are_shapes(
    kinds: Mapping[str, object],
) -> None:
    rule, box = kinds["Ruled after"], kinds["Box 2"]
    assert isinstance(rule, ShapeItem) and isinstance(box, ShapeItem)

    top, *others = rule.border
    assert top is not None and (top.width, top.style) == (4, "dashed")
    assert others == [None, None, None]
    assert (rule.place.x, rule.place.y, rule.place.w) == (10, 400, 100)
    assert box.radius == 12
    assert [side is not None for side in box.border] == [False, False, False, True]


def test_an_outline_is_a_shape_of_its_own_around_the_box(
    kinds: Mapping[str, object],
) -> None:
    outline = kinds["Front outline"]
    assert isinstance(outline, ShapeItem)

    assert outline.fill is None
    assert {side and (side.width, side.style) for side in outline.border} == {
        (2, "dashed")
    }
    assert (outline.place.x, outline.place.y) == (594, 94)
    assert (outline.place.w, outline.place.h) == (112, 112)


def test_items_are_in_paint_order_with_the_opacity_of_what_they_lie_in(
    kinds: Mapping[str, object],
) -> None:
    order = list(kinds)
    # By z-index: below the texts, then above each other against the document's order.
    assert (
        order.index("Box 2")
        < order.index("Seen")
        < order.index("Box")
        < order.index("Inner")
        < order.index("Front")
    )
    inner = kinds["Inner"]
    assert isinstance(inner, ShapeItem) and inner.fill
    assert (inner.oval, inner.fill.stops[0].opacity) == (True, 0.25)


def test_a_turned_box_keeps_its_own_size_and_its_gradient_s_stops(
    kinds: Mapping[str, object],
) -> None:
    turned = kinds["Box 3"]
    assert isinstance(turned, ShapeItem) and turned.fill

    place = turned.place
    assert (place.x, place.y, place.w, place.h) == pytest.approx((600, 300, 100, 40))
    assert place.rotation == 45
    assert [(s.at, s.opacity) for s in turned.fill.stops] == [(0.25, 1), (0.25, 0)]
    assert turned.fill.angle == 90


def steps(item: object) -> list[tuple[str, list[int]]]:
    assert isinstance(item, PathItem)
    return [(s.command, [round(v) for p in s.points for v in p]) for s in item.steps]


def test_svg_is_read_as_lines_and_cubic_curves_on_the_slide(
    kinds: Mapping[str, object],
) -> None:
    """The drawing of 100×100 is shown at 200×200, its top left at 1000, 100."""
    quadratic, arc, level = (kinds[n] for n in ("Quadratic", "Arc", "Level"))
    assert isinstance(quadratic, PathItem) and quadratic.stroke
    assert isinstance(arc, PathItem) and isinstance(level, PathItem) and level.stroke

    assert steps(quadratic) == [
        ("move", [1000, 100]), ("cubic", [1040, 180, 1080, 180, 1120, 100]),
        ("cubic", [1160, 20, 1173, 20, 1160, 100]),
    ]  # fmt: skip
    assert steps(kinds["Smooth"]) == [
        ("move", [1000, 100]), ("cubic", [1000, 120, 1020, 120, 1020, 100]),
        ("cubic", [1020, 80, 1040, 80, 1040, 100]),
        ("line", [1060, 100]), ("line", [1060, 120]),
    ]  # fmt: skip
    pull = 100 * 4 / 3 * math.tan(math.pi / 8)  # of a quarter circle of radius 100
    assert steps(arc) == [
        ("move", [1000, 200]),
        ("cubic", [1000, round(200 - pull), round(1100 - pull), 100, 1100, 100]),
        ("cubic", [round(1100 + pull), 100, 1200, round(200 - pull), 1200, 200]),
        ("close", []),
    ]
    assert arc.fill and not quadratic.fill
    assert steps(level) == [("move", [1000, 280]), ("line", [1200, 280])]
    assert (quadratic.stroke.width, quadratic.stroke.style) == (4, "solid")
    assert (level.stroke.width, level.stroke.style) == (2, "dotted")
    assert [s[0] for s in steps(kinds["Round"])] == ["move", *["cubic"] * 4, "close"]


def test_a_text_the_page_does_not_show_whole_is_read_with_its_problem(
    readings: Mapping[str, PageReading],
) -> None:
    kinds, *examples = readings[STYLES[0]].slides

    assert [(u.text, u.problem) for u in kinds.unfit_texts] == [
        ("Past the edge", "outside its slide"),
        ("Past it in a clip", "outside its slide"),  # drawn, so judged
        ("Incomprehensibilities", "outside its slide"),  # its box is not
        ("Generated", "outside its slide"),
        ("Too long for its box", "cut off by its box"),
        ("Shortened on purpose", "cut off by its box"),
    ]
    assert [slide.unfit_texts for slide in examples] == [()] * len(examples)


def test_the_panels_the_page_keeps_closed_are_counted_on_their_slide(
    readings: Mapping[str, PageReading],
) -> None:
    tabs = len(example("tabs")["slides"][0]["tabs"])
    closed = [slide.closed_panels for slide in readings[STYLES[0]].slides]
    assert closed == [0, 0, 0, 0, tabs - 1]


def test_path_data_with_relative_commands_is_read_as_the_same_path(
    kinds: Mapping[str, object],
) -> None:
    """One path twice: made absolute by Chrome, and as written, which is what Firefox gives."""
    read = steps(kinds["Written"])

    assert read == steps(kinds["Computed"])
    assert read[-3:] == [
        ("line", [1030, 180]), ("move", [1040, 190]), ("line", [1050, 200]),
    ]  # fmt: skip


def test_text_that_runs_up_the_slide_is_turned_with_its_own_box(
    readings: Mapping[str, PageReading],
) -> None:
    items = readings[STYLES[0]].slides[1].items
    (label,) = [
        i for i in items if isinstance(i, TextBlock) and words(i) == [AXIS["label"]]
    ]

    assert label.place.rotation == 270  # vertical writing, turned half round
    assert label.place.w > label.place.h


def test_every_name_is_the_same_in_two_styles_and_every_slide_is_drawn(
    readings: Mapping[str, PageReading],
) -> None:
    light, dark = (
        [[item.name for item in slide.items] for slide in readings[style].slides]
        for style in STYLES
    )

    assert light == dark
    for reading in readings.values():
        count = len(reading.slides)
        assert draw_reading(reading, [None] * count, [{}] * count)
