"""The PowerPoint export decided in memory (src/powerpoint/, ADR-003), each file read back with
python-pptx (ADR-012): a text set at its role's size, stepped down to fit and else one fit
finding; text measured as Office sets it; each built-in style's look; colours and fonts from the
look only; each layout's drawing over a deck of one slide; the pictures a deck supplies; the
catalog exported once with every title, text and note; the canvas's arrows as native
connectors and its labelled shapes."""

import io
import re
from collections.abc import Iterator, Mapping
from typing import Any

import pytest
import yaml
from building import (
    CANVAS_ARROW,
    CANVAS_BOX,
    CANVAS_EXAMPLE,
    DECK,
    FakeFiles,
    example_text,
)
from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE
from pptx.presentation import Presentation as Pres
from test_powerpoint import FILES, STYLES, notes_of, text_of, texts

from src.deck.layouts import load_layouts, models
from src.deck.library import DEFAULT_DECK, load_library
from src.deck.loader import read_deck, to_deck
from src.deck.structure import DeckError, DeckMeta
from src.deck.uses import resolve_uses
from src.powerpoint.canvas import SLIDE_HEIGHT, SLIDE_WIDTH, Box, Document
from src.powerpoint.drawings.frame import CONTENT, columns
from src.powerpoint.export import draw_deck, export
from src.powerpoint.look import Font, Look, look_of
from src.powerpoint.measure import count_lines, line_height, measure, width
from src.powerpoint.paint import FitFinding, Painter, Text, field_of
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

MODELS = models(load_layouts(FILES))
META = DeckMeta.model_validate({"title": "T"})
LIGHT = look_of(resolve_tokens(STYLES.get("neutral-light")))
ARIAL = FONT_METRICS["Arial"]
COURIER = FONT_METRICS["Courier New"]


# The fit rule (src/powerpoint/paint.py): a text takes the largest size of its role that fits
# its box, 1 pt at a time down to the role's smallest; fitting at none is one finding.

BODY = LIGHT.type("body")
WORDS = " ".join(["Harbour"] * 40)
WIDE = 3_000_000  # EMU: the words wrap onto several lines at every size of the role


def height_at(size: float) -> int:
    return measure(WORDS, BODY.font.metrics, size, WIDE)


# The size the box is measured at, EMU taken off it, the size the text is set at, and
# whether it is a finding.
FIT = {
    "fits at its role's size": ("size", 0, "size", False),
    "fits after stepping down 1 pt": ("step", 0, "step", False),
    "fits only at the role's smallest size": ("min", 0, "min", False),
    "fits nowhere": ("min", 1, "min", True),
}


def sizes() -> dict[str, float]:
    return {"size": BODY.size, "step": BODY.size - 1, "min": BODY.min}


@pytest.mark.parametrize(
    ("box_at", "short", "set_at", "finding"), FIT.values(), ids=FIT
)
def test_a_text_is_set_at_the_largest_size_that_fits_else_one_finding(
    box_at: str, short: int, set_at: str, finding: bool
) -> None:
    at = sizes()
    assert height_at(at["size"]) > height_at(at["step"]) > height_at(at["min"])
    document = Document()
    painter = Painter(document.add_slide(), LIGHT, META)
    box = Box(0, 0, WIDE, height_at(at[box_at]) - short)

    height = painter.text(Text(field_of("body"), WORDS, "body", "--text"), box)

    assert height == height_at(at[set_at])
    assert painter.findings == ([FitFinding("body", BODY.min)] if finding else [])
    (slide,) = Presentation(io.BytesIO(document.to_bytes())).slides
    shape: Any = next(s for s in slide.shapes if s.name == "Body")
    assert shape.text_frame.paragraphs[0].runs[0].font.size.pt == at[set_at]


@pytest.mark.parametrize(("short", "fits"), [(0, True), (1, False)])
def test_fits_judges_at_the_smallest_size_and_records_nothing(
    short: int, fits: bool
) -> None:
    painter = Painter(Document().add_slide(), LIGHT, META)
    box = Box(0, 0, WIDE, height_at(BODY.min) - short)

    assert painter.fits(Text(field_of("body"), WORDS, "body", "--text"), box) is fits
    assert painter.findings == []


# Text measurement (src/powerpoint/measure.py): pure and conservative, every class of
# wrapping a row; the height is the lines times the line height.

WORD = width("abcd", ARIAL, 10)  # four narrow characters
TWO_WORDS = int(2 * WORD + width(" ", ARIAL, 10))
TIDE = int(width("tide", ARIAL, 12)) + 1
CODE_BOX = 4_998_720  # the code box of a split slide
MEASURE = {
    "two words on one line": ("abcd abcd", ARIAL, 10, TWO_WORDS, 1),
    "greedy wrap at a space": ("abcd abcd abcd", ARIAL, 10, TWO_WORDS, 2),
    "a hard break": ("abcd\nabcd", ARIAL, 10, TWO_WORDS, 2),
    "a word wider than its box breaks between characters": (
        "abcdabcdab", ARIAL, 10, int(WORD), 3,
    ),
    "code filling its box": ("a" * 44, COURIER, 14, CODE_BOX, 1),
    "indentation takes a full advance": ("    " + "a" * 44, COURIER, 14, CODE_BOX, 2),
    "a run of spaces takes a full advance each": (
        "a" * 22 + "    " + "a" * 22, COURIER, 14, CODE_BOX, 2,
    ),
    "a line of spaces is one line": ("    ", COURIER, 14, CODE_BOX, 1),
    "lowercase narrow letters": ("tide", ARIAL, 12, TIDE, 1),
    "a wide lowercase letter": ("wide", ARIAL, 12, TIDE, 2),
    "capitals": ("WIDE", ARIAL, 12, TIDE, 2),
}  # fmt: skip


@pytest.mark.parametrize(
    ("text", "metrics", "size", "box", "lines"), MEASURE.values(), ids=MEASURE
)
def test_text_is_measured_in_the_lines_office_sets_it_in(
    text: str, metrics: Any, size: float, box: int, lines: int
) -> None:
    assert count_lines(text, metrics, size, box) == lines
    assert measure(text, metrics, size, box) == lines * line_height(metrics, size)
    assert line_height(metrics, size) == round(metrics.line * size * 12700)


# Each built-in style's look (src/powerpoint/look.py): every role's Office fallback font with
# metrics, and the slide filled from --bg-gradient, flat in every built-in style (the page's
# backdrops are not drawn in the export).


@pytest.mark.parametrize("style", STYLES.names())
def test_a_style_s_look_names_office_fonts_with_metrics_and_its_bg_gradient(
    style: str,
) -> None:
    tokens = resolve_tokens(STYLES.get(style))

    look = look_of(tokens)

    assert {role: font.name for role, font in look.fonts.items()} == {
        "--font-display": "Arial",
        "--font-body": "Arial",
        "--font-mono": tokens.font("--font-mono-fallback"),
    }
    assert all(font.metrics == FONT_METRICS[font.name] for font in look.fonts.values())
    assert look.background == tokens.gradient("--bg-gradient")
    assert len(set(look.background.stops)) == 1
    for role in TEXT_ROLES.values():
        assert 0 < role.min <= role.size and role.font in TOKENS


def test_a_fallback_font_office_lacks_is_refused() -> None:
    registry = STYLES_PATH.read_text(encoding="utf-8").replace(
        '--bg: "#FFFFFF"', '--bg: "#FFFFFF"\n    --font-body-fallback: Inter', 1
    )

    with pytest.raises(StyleError, match="--font-body-fallback must be one of Arial"):
        load_styles(FakeFiles({STYLES_PATH: registry}), STYLES_PATH)


def catalog() -> dict[str, Any]:
    """The library's default deck and the open brief it leaves out, so every layout at least
    once: each needs its drawing."""
    data = read_deck(FILES, DEFAULT_DECK)
    data["slides"].append({"use": "hook/open-brief"})
    data, findings = resolve_uses(data, load_library(FILES))
    assert findings == []
    return data


SENTINEL_BG = ("#0A0A0A", "#0B0B0B")


def test_a_drawing_uses_no_colour_or_font_of_its_own() -> None:
    """Every colour token a sentinel of its own, every font a sentinel name: the file holds
    only those values, each slide filled with the background's stops in order and no text
    sized by Office. Over the unit budget (1.5 s of its own): it draws the whole catalog."""
    tokens = {**TOKENS, **OPTIONAL_TOKENS}
    colours = {
        t: f"#{n:06X}" for n, t in enumerate(tokens, 0x101010) if tokens[t] == COLOR
    }
    fonts = {
        role: Font(f"Sentinel {role}", ARIAL)
        for role in ("--font-display", "--font-body", "--font-mono")
    }
    look = Look(colours, fonts, Gradient(SENTINEL_BG, 135.0), TEXT_ROLES)

    drawn = draw_deck(to_deck(catalog(), MODELS), look, {})

    assert drawn.findings == [] and drawn.data is not None
    allowed = {c.lstrip("#") for c in colours.values()} | {"0A0A0A", "0B0B0B"}
    for slide in Presentation(io.BytesIO(drawn.data)).slides:
        xml = slide.part.blob.decode("utf-8")
        assert set(re.findall(r'srgbClr val="([0-9A-F]{6})"', xml)) <= allowed
        found = set(re.findall(r'latin typeface="([^"]+)"', xml))
        assert found <= {f.name for f in fonts.values()}
        fill = re.search(r"<p:bg>(.*?)</p:bg>", xml)
        assert fill is not None
        found = re.findall(r'srgbClr val="([0-9A-F]{6})"', fill.group(1))
        assert found == ["0A0A0A", "0B0B0B"]
        assert "normAutofit" not in xml and "spAutoFit" not in xml


# The catalog exported once: every layout has a drawing, every title sits in its title
# placeholder, every text and note is written, and no picture the deck did not supply.

# Fields a slide holds without showing them as words.
NOT_SHOWN = {
    "pattern", "notes", "id", "source", "status", "owner", "profile", "station", "url",
    "poster", "kind", "along", "current", "flip", "mirror", "after", "span", "step", "variant", "ring", "signal", "mark",
    "direction", "health", "x",
}  # fmt: skip

# The field whose text fills the title placeholder, where it is not ``title``.
TITLED_BY = {
    "statement": "text", "quote": "text", "bignum": "label", "question": "question",
    "hook": "headline", "profile": "name", "decision": "ask",
}  # fmt: skip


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


def outline(presentation: Pres) -> list[list[tuple[str, str, int, int]]]:
    """The markup of a PowerPoint file every style shares (ADR-005): per slide, each shape's
    name, text and place."""
    return [
        [(s.name, text_of(s), s.left, s.top) for s in slide.shapes]
        for slide in presentation.slides
    ]


@pytest.fixture(scope="module")
def exported() -> Pres:
    deck = to_deck(catalog(), MODELS)
    drawn = export(
        FILES, DEFAULT_DECK, deck, resolve_tokens(STYLES.get("neutral-light"))
    )
    assert drawn.findings == [] and drawn.data is not None
    return Presentation(io.BytesIO(drawn.data))


def test_the_catalog_exports_every_title_text_and_note(exported: Pres) -> None:
    """Over the unit budget (1.5 s of its own): it exports the whole catalog, once, in memory."""
    slides = catalog()["slides"]

    assert (exported.slide_width, exported.slide_height) == (SLIDE_WIDTH, SLIDE_HEIGHT)
    assert SLIDE_WIDTH * 9 == SLIDE_HEIGHT * 16
    assert len(exported.slides) == len(slides)
    for n, (slide, data) in enumerate(zip(exported.slides, slides), 1):
        heading = data.get(TITLED_BY.get(data["pattern"], "title"))
        if heading is not None:
            assert slide.shapes.title is not None, n
            assert slide.shapes.title.text_frame.text == heading, n
            assert slide.shapes.title.name == "Title"
        words = texts(slide)
        for text in shown(data):
            assert text in words, (n, text)
        assert notes_of(slide) == data.get("notes", ""), n
        own = [s.name for s in slide.shapes]
        assert len(own) == len(set(own)), own
        assert MSO_SHAPE_TYPE.PICTURE not in {s.shape_type for s in slide.shapes}
    assert {
        "Title", "Kicker", "Card 2 body", "Cell 1 1 text", "Stage 2 name",
        "Branch 1 leaves", "Metric 1 direction", "Series 1", "Element 2",
        "Terminal line 1 cmd", "Artifact line 2 out", "Situation label",
    } <= {s.name for slide in exported.slides for s in slide.shapes}  # fmt: skip


def test_the_journey_slides_show_the_stations_of_the_deck(exported: Pres) -> None:
    data = catalog()
    names = [s["name"] for s in data["meta"]["journey"]["stations"]]
    journeys = [
        slide
        for slide, d in zip(exported.slides, data["slides"])
        if d["pattern"] == "journey"
    ]

    assert journeys
    for slide in journeys:
        assert all(name in texts(slide) for name in names)


# Each layout's drawing over a deck of one slide held in memory.


def drawn(
    deck_text: str, style: str = "neutral-light", pictures: Mapping[str, bytes] = {}
) -> Any:
    """The one slide ``draw_deck`` draws of ``deck_text`` in ``style``."""
    deck = to_deck(yaml.safe_load(deck_text), MODELS)
    result = draw_deck(deck, look_of(resolve_tokens(STYLES.get(style))), pictures)
    assert result.findings == [] and result.data is not None
    (slide,) = Presentation(io.BytesIO(result.data)).slides
    return slide


def named(slide: Any) -> dict[str, Any]:
    return {shape.name: shape for shape in slide.shapes}


def colour(token: str) -> str:
    return LIGHT.colour(token).lstrip("#").upper()


def text_colour(shape: Any) -> str:
    return str(shape.text_frame.paragraphs[0].runs[0].font.color.rgb)


def fill_of(shape: Any) -> str | None:
    return str(shape.fill.fore_color.rgb) if shape.fill.type == 1 else None


def pictures_of(slide: Any) -> list[str]:
    return [s.name for s in slide.shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]


COVER = """meta: {title: Tracer}
slides:
  - pattern: cover
    kicker: The kicker
    title: The title
"""


def test_the_cover_sets_its_title_and_kicker_in_the_style_s_fonts_and_accent() -> None:
    slide = drawn(COVER)

    title = slide.shapes.title.text_frame.paragraphs[0].runs[0]
    kicker = named(slide)["Kicker"].text_frame.paragraphs[0].runs[0]
    assert slide.shapes.title.text_frame.text == "The title"
    assert title.font.name == LIGHT.fonts["--font-display"].name == "Arial"
    assert kicker.font.name == LIGHT.fonts["--font-mono"].name == "Courier New"
    assert str(kicker.font.color.rgb) == colour("--accent-text")


def png() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (160, 90), "#336699").save(out, format="PNG")
    return out.getvalue()


POSTER = "meta: {title: Demo}\nslides:\n  - pattern: demo\n    title: Watch\n"
POSTER += "    poster: frame.png\n"
SPLIT_IMAGE = """meta: {title: Pier}
slides:
  - pattern: split
    title: The north pier
    visual: {kind: image, src: pier.png, caption: The pier at low tide}
"""
# A deck naming a picture, the file beside it, the pictures drawn, a caption and the notice.
PICTURES = {
    "a raster poster": (POSTER, "frame.png", ["Poster"], None, None),
    "a raster split image with its caption": (
        SPLIT_IMAGE, "pier.png", ["Visual src"], "The pier at low tide", None,
    ),
    "a split image that is not raster is a frame and a notice": (
        SPLIT_IMAGE.replace("pier.png", "pier.webp"), None, [], "The pier at low tide",
        "slide 1 (split): 'visual.src' pier.webp is not a raster picture; drawn as a frame",
    ),
}  # fmt: skip


@pytest.mark.parametrize(
    ("deck_text", "file", "pictures", "caption", "notice"),
    PICTURES.values(),
    ids=PICTURES,
)
def test_a_picture_the_deck_supplies_is_drawn_else_a_frame_with_a_notice(
    deck_text: str,
    file: str | None,
    pictures: list[str],
    caption: str | None,
    notice: str | None,
) -> None:
    beside = {} if file is None else {DECK.parent / file: png()}
    deck = to_deck(yaml.safe_load(deck_text), MODELS)

    result = export(
        FakeFiles({DECK: deck_text, **beside}),
        DECK,
        deck,
        resolve_tokens(STYLES.get("neutral-light")),
    )

    assert result.findings == [] and result.data is not None
    assert result.notices == ([] if notice is None else [notice])
    (slide,) = Presentation(io.BytesIO(result.data)).slides
    assert pictures_of(slide) == pictures
    assert caption is None or caption in texts(slide)
    assert pictures or "Visual src" in named(slide)


def test_a_poster_that_is_not_a_picture_is_a_deck_error_naming_it() -> None:
    files = FakeFiles({DECK: POSTER, DECK.parent / "frame.png": b"not a picture"})
    deck = to_deck(yaml.safe_load(POSTER), MODELS)

    with pytest.raises(
        DeckError, match=r"slide 1 \(demo\): 'poster' frame.png is not a picture"
    ):
        export(files, DECK, deck, resolve_tokens(STYLES.get("neutral-light")))


TREND = """meta: {title: Trend}
slides:
  - pattern: trend
    title: Up
    x: [Q1, Q2, Q3]
    series: [{name: Sales, values: [1, 2, 4]}]
    target: {value: 3}
"""


def test_a_trend_draws_each_series_as_a_native_line_through_its_points() -> None:
    shapes = named(drawn(TREND))

    assert shapes["Series 1"].shape_type == MSO_SHAPE_TYPE.FREEFORM
    assert shapes["Series 1"].element.xpath("./p:style/a:effectRef[@idx='0']")
    assert {"Axis", "Target", "Target label", "X 1", "X 3"} <= shapes.keys()


def test_the_trend_example_names_each_line_at_its_end_as_live_text() -> None:
    slide = drawn(example_text("trend"))
    shapes = named(slide)

    first, second = shapes["Series 1 name"], shapes["Series 2 name"]
    assert first.has_text_frame and first.shape_type == MSO_SHAPE_TYPE.TEXT_BOX
    assert text_of(first) == "Self-service requests · 72.5%"
    assert text_colour(first) == colour("--accent-text")
    assert text_of(second) == "Manual tickets · 27.5%"
    assert text_colour(second) == colour("--muted")
    # Each label sits right of the plot, by the end of its line: the higher line's higher.
    line = shapes["Series 1"]
    assert first.left >= line.left + line.width
    assert first.top < second.top
    assert shapes["Axis"].width < SLIDE_WIDTH * 0.7  # the plot leaves room for them
    assert [s.name for s in slide.shapes].count("Series 1 name") == 1
    assert {"Target label", "Event label"} <= shapes.keys()


def test_a_trend_with_a_name_past_the_limit_draws_the_legend_instead() -> None:
    deck = TREND.replace(
        "series: [{name: Sales, values: [1, 2, 4]}]\n    target: {value: 3}",
        "series:\n      - {name: Sales, values: [1, 2, 4], focal: true}\n"
        "      - {name: Returns counted across every region, values: [3, 2, 1]}",
    )
    shapes = named(drawn(deck))

    assert text_of(shapes["Series 1 name"]) == "Sales"
    assert text_of(shapes["Series 2 name"]) == "Returns counted across every region"
    # The legend row sits above the plot, which keeps its full width.
    assert shapes["Series 1 name"].top < shapes["Series 1"].top
    assert shapes["Axis"].width > SLIDE_WIDTH * 0.8


def test_a_cycle_sets_its_words_and_its_ring_in_equal_halves() -> None:
    shapes = named(drawn(example_text("cycle")))

    words, ring = columns(CONTENT, 2)
    assert (shapes["Title"].left, shapes["Title"].width) == (words.x, words.w)
    top = shapes["Node 1"]
    assert top.left + top.width // 2 == ring.x + ring.w // 2
    nodes = [shapes[name] for name in shapes if re.fullmatch(r"Node \d+", name)]
    assert len(nodes) >= 3 and min(n.left for n in nodes) >= ring.x


# The finish of agenda, cards, compare and tabs (#93) in the drawing.


def test_the_agenda_drawing_has_a_rail_and_lights_the_current_part() -> None:
    shapes = named(drawn(example_text("agenda")))  # four points, current: 2
    rail = shapes["Points"]
    assert rail.shape_type == MSO_SHAPE_TYPE.LINE
    assert str(rail.line.color.rgb) == colour("--track")
    marker = shapes["Point 2 marker"]
    assert fill_of(marker) == colour("--accent")
    assert (
        marker.left < shapes["Point 2"].left and rail.begin_x < shapes["Point 1"].left
    )
    assert [text_colour(shapes[f"Point {n}"]) for n in range(1, 5)] == [
        colour("--muted"),
        colour("--accent-text"),
        colour("--text"),
        colour("--text"),
    ]


def test_an_agenda_drawing_without_current_lights_and_dims_nothing() -> None:
    shapes = named(drawn(example_text("agenda").replace("    current: 2\n", "")))

    assert not any(name.endswith("marker") for name in shapes)
    assert {text_colour(shapes[f"Point {n}"]) for n in range(1, 5)} == {
        colour("--text")
    }


def test_four_cards_stand_two_by_two_in_the_drawing() -> None:
    shapes = named(drawn(example_text("cards")))
    cards = [shapes[f"Card {n}"] for n in range(1, 5)]
    assert cards[0].top == cards[1].top < cards[2].top == cards[3].top
    assert len({card.left for card in cards}) == 2


def test_each_compare_row_is_drawn_as_two_boxes_and_one_arrow_the_right_lit() -> None:
    shapes = named(drawn(example_text("compare")))
    assert [name for name in shapes if name.endswith("arrow")] == [
        "Row 1 arrow",
        "Row 2 arrow",
    ]
    for n in (1, 2):
        arrow = shapes[f"Row {n} arrow"]
        assert arrow.auto_shape_type == MSO_SHAPE.RIGHT_ARROW
        assert fill_of(arrow) == colour("--accent")
        left, right = shapes[f"Row {n} left box"], shapes[f"Row {n} right box"]
        assert (
            left.left + left.width < arrow.left < arrow.left + arrow.width < right.left
        )
        assert fill_of(right) == colour("--accent-fill")
        assert str(right.line.color.rgb) == colour("--accent")
        assert fill_of(left) == colour("--card")


def test_the_tabs_are_drawn_as_pills_the_chosen_filled_above_full_width_panels() -> (
    None
):
    shapes = named(drawn(example_text("tabs")))
    first, second = shapes["Tab 1 label pill"], shapes["Tab 2 label pill"]
    assert first.auto_shape_type == MSO_SHAPE.ROUNDED_RECTANGLE
    assert fill_of(first) == colour("--accent") and fill_of(second) is None
    assert text_colour(shapes["Tab 1 label"]) == colour("--bg")
    assert text_colour(shapes["Tab 2 label"]) == colour("--muted")
    panels = [shapes["Tab 1"], shapes["Tab 2"]]
    assert all(p.left == CONTENT.x and p.width == CONTENT.w for p in panels)
    assert first.top + first.height < panels[0].top < panels[1].top


def test_five_tabs_fit_the_drawing_with_every_panel_shown() -> None:
    tab = '      - {label: Option, title: A panel of its own, body: "One or two lines here."}\n'
    deck = example_text("tabs").split("    tabs:\n")[0] + "    tabs:\n" + tab * 5

    shapes = named(drawn(deck))

    assert [f"Tab {n}" in shapes for n in range(1, 6)] == [True] * 5


@pytest.mark.parametrize("style", STYLES.names())
@pytest.mark.parametrize("name", ["agenda", "cards", "compare", "tabs"])
def test_each_finished_example_fits_its_drawing_in_every_built_in_style(
    name: str, style: str
) -> None:
    assert drawn(example_text(name), style).shapes.title is not None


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
    deck = to_deck(data, MODELS)
    result = export(FILES, CANVAS_EXAMPLE, deck, resolve_tokens(STYLES.get(style)))
    assert result.data is not None
    return list(Presentation(io.BytesIO(result.data)).slides[0].shapes), result.findings


def test_an_arrow_exports_as_a_native_connector_with_a_triangle_head() -> None:
    shapes, findings = _canvas_shapes(_canvas_deck(CANVAS_ARROW))

    (line,) = [s for s in shapes if s.name == "Element 1"]
    assert findings == []
    assert line.shape_type == MSO_SHAPE_TYPE.LINE
    assert 'tailEnd type="triangle"' in line._element.xml
    assert line._element.xpath("./p:spPr/a:effectLst[not(*)]")
    assert line._element.xpath("./p:style/a:effectRef[@idx='0']")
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
    labels = [s.name for s in shapes if s.name.endswith(" text")]
    assert sum(name != "Element 7 text" for name in labels) == 3
