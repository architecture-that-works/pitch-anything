"""The PowerPoint export drawn in memory (src/powerpoint/): the catalog in every built-in
style with every title, text and note, colours and fonts from the style only, and the text
measurement; the canvas's arrows as native connectors and its labelled shapes."""

import io
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from building import CANVAS_ARROW, CANVAS_BOX, CANVAS_EXAMPLE
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.presentation import Presentation as Pres
from test_powerpoint import FILES, STYLES, notes_of, text_of, texts

from src.deck.layouts import load_layouts, models
from src.deck.library import DEFAULT_DECK, load_library
from src.deck.loader import read_deck, to_deck
from src.deck.uses import resolve_uses
from src.powerpoint.canvas import SLIDE_HEIGHT, SLIDE_WIDTH
from src.powerpoint.export import draw_deck, export
from src.powerpoint.look import Font, Look, look_of
from src.powerpoint.measure import EMU_PER_PT, count_lines, measure, width
from src.styles.contract import (
    COLOR,
    FONT_METRICS,
    OPTIONAL_TOKENS,
    TEXT_ROLES,
    TOKENS,
    Gradient,
    StyleError,
)
from src.styles.registry import STYLES_PATH, load_styles
from src.styles.tokens import resolve_tokens

pytestmark = pytest.mark.unit


# The catalog in every built-in style.


# Fields a slide holds without showing them as words.
NOT_SHOWN = {
    "pattern", "notes", "id", "purpose", "takeaway", "source", "status", "owner",
    "updated", "tags", "profile", "station", "url", "poster", "kind", "along", "current",
    "flip", "mirror", "after", "span", "step", "variant", "ring", "signal", "mark",
    "direction", "health", "x",
}  # fmt: skip

# The field whose text fills the title placeholder, where it is not ``title``.
TITLED_BY = {
    "statement": "text", "quote": "text", "bignum": "label", "question": "question",
    "hook": "headline", "profile": "name", "decision": "ask",
}  # fmt: skip

ARIAL = FONT_METRICS["Arial"]


def catalog() -> dict[str, Any]:
    """The library's default deck and the open brief it leaves out, so every layout at least
    once: each needs its drawing."""
    data = read_deck(FILES, DEFAULT_DECK)
    data["slides"].append({"use": "hook/open-brief"})
    data, findings = resolve_uses(data, load_library(FILES))
    assert findings == []
    return data


def export_catalog(style: str) -> Pres:
    deck = to_deck(catalog(), models(load_layouts(FILES)))
    drawn = export(FILES, DEFAULT_DECK, deck, resolve_tokens(STYLES.get(style)))
    assert drawn.findings == [] and drawn.data is not None
    return Presentation(io.BytesIO(drawn.data))


def shown(value: Any, key: str = "") -> Iterator[str]:
    """Every text a slide shows: its strings, outside the fields it does not show."""
    if key in NOT_SHOWN:
        return
    if isinstance(value, dict) and {"kind", "x", "y"} <= value.keys():
        value = value.get("text")  # a canvas element shows only its text
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for k, v in value.items():
            yield from shown(v, k)
    elif isinstance(value, list):
        for v in value:
            yield from shown(v, key)


@pytest.fixture(scope="module")
def exported() -> dict[str, Pres]:
    return {style: export_catalog(style) for style in STYLES.names()}


@pytest.mark.parametrize("style", STYLES.names())
def test_the_catalog_exports_every_title_text_and_note(
    exported: dict[str, Pres], style: str
) -> None:
    presentation = exported[style]
    slides = catalog()["slides"]

    assert (presentation.slide_width, presentation.slide_height) == (
        SLIDE_WIDTH,
        SLIDE_HEIGHT,
    )
    assert SLIDE_WIDTH * 9 == SLIDE_HEIGHT * 16
    assert len(presentation.slides) == len(slides)
    for n, (slide, data) in enumerate(zip(presentation.slides, slides), 1):
        heading = data.get(TITLED_BY.get(data["pattern"], "title"))
        if heading is not None:
            assert slide.shapes.title is not None, n
            assert slide.shapes.title.text_frame.text == heading, n
            assert slide.shapes.title.name == "Title"
        words = texts(slide)
        for text in shown(data):
            assert text in words, (n, text)
        assert notes_of(slide) == data.get("notes", ""), n


def test_the_journey_slides_show_the_stations_of_the_deck(
    exported: dict[str, Pres],
) -> None:
    data = catalog()
    names = [s["name"] for s in data["meta"]["journey"]["stations"]]
    journeys = [
        slide
        for slide, d in zip(exported["atw-deep-water"].slides, data["slides"])
        if d["pattern"] == "journey"
    ]

    assert journeys
    for slide in journeys:
        assert all(name in texts(slide) for name in names)


def test_no_slide_holds_a_picture_the_deck_did_not_supply(
    exported: dict[str, Pres],
) -> None:
    for presentation in exported.values():
        for slide in presentation.slides:
            kinds = {shape.shape_type for shape in slide.shapes}
            assert MSO_SHAPE_TYPE.PICTURE not in kinds


def outline(presentation: Pres) -> list[list[tuple[str, str, int, int]]]:
    """The markup of a PowerPoint file every style shares (ADR-005): per slide, each shape's
    name, text and place."""
    return [
        [(s.name, text_of(s), s.left, s.top) for s in slide.shapes]
        for slide in presentation.slides
    ]


def test_two_styles_differ_only_in_colours_and_fonts(
    exported: dict[str, Pres],
) -> None:
    deep_water, light = exported["atw-deep-water"], exported["neutral-light"]

    assert outline(deep_water) == outline(light)
    names = [s.name for slide in deep_water.slides for s in slide.shapes]
    assert {
        "Title", "Kicker", "Card 2 body", "Cell 1 1 text", "Stage 2 name",
        "Branch 1 leaves", "Metric 1 direction", "Series 1", "Element 2",
        "Terminal line 1 cmd", "Artifact line 2 out", "Situation label",
    } <= set(names)  # fmt: skip
    for slide in deep_water.slides:
        own = [s.name for s in slide.shapes]
        assert len(own) == len(set(own)), own


@pytest.mark.parametrize("style", STYLES.names())
def test_colours_and_fonts_come_only_from_the_style(
    exported: dict[str, Pres], style: str
) -> None:
    look = look_of(resolve_tokens(STYLES.get(style)))
    allowed = {c.upper().lstrip("#") for c in look.colours.values()}
    fonts = {font.name for font in look.fonts.values()}

    for slide in exported[style].slides:
        xml = slide.part.blob.decode("utf-8")
        assert set(re.findall(r'srgbClr val="([0-9A-F]{6})"', xml)) <= allowed
        assert set(re.findall(r'latin typeface="([^"]+)"', xml)) <= fonts
        assert "normAutofit" not in xml and "spAutoFit" not in xml
    assert fonts == {"Arial", "Courier New"}


@pytest.mark.parametrize("style", STYLES.names())
def test_every_slide_is_filled_with_bg_gradient_and_draws_no_backdrop(
    exported: dict[str, Pres], style: str
) -> None:
    """The page's backdrops (grid, glow, deep, beam, vignette, grain) are not drawn in the
    export: each slide is filled from --bg-gradient alone, flat in every built-in style."""
    stops = resolve_tokens(STYLES.get(style)).gradient("--bg-gradient").stops

    for slide in exported[style].slides:
        xml = slide.part.blob.decode("utf-8")
        fill = re.search(r"<p:bg>(.*?)</p:bg>", xml)
        assert fill is not None
        found = re.findall(r'srgbClr val="([0-9A-F]{6})"', fill.group(1))
        assert found == [stops[0].lstrip("#").upper()]


def test_a_drawing_uses_no_colour_or_font_of_its_own() -> None:
    """Every colour token a sentinel of its own, every font a sentinel name: the file holds
    only those values."""
    data = catalog()
    deck = to_deck(data, models(load_layouts(FILES)))
    tokens = {**TOKENS, **OPTIONAL_TOKENS}
    colours = {
        t: f"#{n:06X}" for n, t in enumerate(tokens, 0x101010) if tokens[t] == COLOR
    }
    fonts = {
        role: Font(f"Sentinel {role}", ARIAL)
        for role in ("--font-display", "--font-body", "--font-mono")
    }
    look = Look(colours, fonts, Gradient(("#0A0A0A", "#0B0B0B"), 135.0), TEXT_ROLES)

    drawn = draw_deck(deck, look, {})

    assert drawn.findings == [] and drawn.data is not None
    presentation = Presentation(io.BytesIO(drawn.data))
    allowed = {c.lstrip("#") for c in colours.values()} | {"0A0A0A", "0B0B0B"}
    for slide in presentation.slides:
        xml = slide.part.blob.decode("utf-8")
        assert set(re.findall(r'srgbClr val="([0-9A-F]{6})"', xml)) <= allowed
        found = set(re.findall(r'latin typeface="([^"]+)"', xml))
        assert found <= {f.name for f in fonts.values()}


# Text measurement: pure, conservative.


def test_measuring_wraps_words_greedily_and_counts_line_height() -> None:
    size = 10.0
    word = width("abcd", ARIAL, size)  # four narrow characters
    space = width(" ", ARIAL, size)
    box = int(2 * word + space)

    assert count_lines("abcd abcd", ARIAL, size, box) == 1
    assert count_lines("abcd abcd abcd", ARIAL, size, box) == 2
    assert count_lines("abcd\nabcd", ARIAL, size, box) == 2
    assert measure("abcd abcd abcd", ARIAL, size, box) == 2 * round(
        ARIAL.line * size * EMU_PER_PT
    )


def test_a_word_wider_than_its_box_breaks_between_characters() -> None:
    size = 10.0
    box = int(width("abcd", ARIAL, size))

    assert count_lines("abcdabcdab", ARIAL, size, box) == 3


def test_indentation_and_runs_of_spaces_are_measured_as_office_sets_them() -> None:
    courier = FONT_METRICS["Courier New"]
    code_box = 4_998_720  # the code box of a split slide

    assert count_lines("a" * 44, courier, 14, code_box) == 1
    assert count_lines("    " + "a" * 44, courier, 14, code_box) == 2
    assert count_lines("a" * 22 + "    " + "a" * 22, courier, 14, code_box) == 2
    assert count_lines("    ", courier, 14, code_box) == 1


def test_capitals_are_measured_wider_than_lowercase() -> None:
    assert (
        width("WIDE", ARIAL, 12) > width("wide", ARIAL, 12) > width("tide", ARIAL, 12)
    )


def test_every_style_names_an_office_font_with_metrics_for_every_role() -> None:
    for style in STYLES.styles.values():
        resolved = resolve_tokens(style)
        for role in ("display", "body", "mono"):
            assert resolved.font(f"--font-{role}-fallback") in FONT_METRICS
        assert resolved.font("--font-display-fallback") == "Arial"
        assert resolved.font("--font-body-fallback") == "Arial"
    for role in TEXT_ROLES.values():
        assert 0 < role.min <= role.size
        assert role.font in TOKENS


def test_a_fallback_font_office_lacks_is_refused() -> None:
    registry = STYLES_PATH.read_text(encoding="utf-8").replace(
        '--bg: "#FFFFFF"', '--bg: "#FFFFFF"\n    --font-body-fallback: Inter', 1
    )

    with pytest.raises(StyleError, match="--font-body-fallback must be one of Arial"):
        load_styles(_Text(registry), STYLES_PATH)


class _Text:
    def __init__(self, text: str) -> None:
        self.text = text

    def read_text(self, path: Path) -> str:
        return self.text

    def read_bytes(self, path: Path) -> bytes:
        raise FileNotFoundError(path)

    def exists(self, path: Path) -> bool:
        return False


# The canvas: arrows as native connectors, a shape's label as its own text.


def _canvas_deck(*elements: dict[str, Any]) -> dict[str, Any]:
    return {
        "meta": {"title": "T"},
        "slides": [{"pattern": "canvas", "elements": list(elements)}],
    }


def _canvas_shapes(
    data: dict[str, Any], style: str = STYLES.default
) -> tuple[list[Any], list[Any]]:
    """The deck exported to .pptx in ``style``: the first slide's shapes and the fit
    findings."""
    deck = to_deck(data, models(load_layouts(FILES)))
    drawn = export(FILES, CANVAS_EXAMPLE, deck, resolve_tokens(STYLES.get(style)))
    assert drawn.data is not None
    return list(Presentation(io.BytesIO(drawn.data)).slides[0].shapes), drawn.findings


def test_an_arrow_exports_as_a_native_connector_with_a_triangle_head() -> None:
    shapes, findings = _canvas_shapes(_canvas_deck(CANVAS_ARROW))

    (line,) = [s for s in shapes if s.name == "Element 1"]
    assert findings == []
    assert line.shape_type == MSO_SHAPE_TYPE.LINE
    assert 'tailEnd type="triangle"' in line._element.xml
    assert (line.begin_x < line.end_x, line.begin_y == line.end_y) == (True, True)


@pytest.mark.parametrize(
    ("to", "start_after_end"),
    [("right", False), ("left", True), ("down", False), ("up", True)],
)
def test_a_left_or_up_arrow_s_connector_runs_back_so_its_head_is_where_it_points(
    to: str, start_after_end: bool
) -> None:
    shapes, _ = _canvas_shapes(_canvas_deck({**CANVAS_ARROW, "to": to}))

    (line,) = [s for s in shapes if s.name == "Element 1"]
    across = to in ("right", "left")
    begin, end = (line.begin_x, line.end_x) if across else (line.begin_y, line.end_y)
    assert (begin > end) == start_after_end
    assert (line.begin_y == line.end_y) == across


def test_a_shape_s_label_exports_as_a_text_named_after_its_element() -> None:
    shapes, findings = _canvas_shapes(
        _canvas_deck({"kind": "shape", "text": "Inside", **CANVAS_BOX})
    )

    assert findings == []
    (label,) = [s for s in shapes if s.name == "Element 1 text"]
    assert label.text_frame.text == "Inside"


@pytest.mark.parametrize("style", sorted(STYLES.styles))
def test_the_canvas_example_exports_without_a_finding_in_every_built_in_style(
    style: str,
) -> None:
    shapes, findings = _canvas_shapes(read_deck(FILES, CANVAS_EXAMPLE), style)

    assert findings == []
    assert sum(s.shape_type == MSO_SHAPE_TYPE.LINE for s in shapes) == 2
