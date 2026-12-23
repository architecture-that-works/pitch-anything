"""An editable PowerPoint file drawn from a deck (``pitch pptx``, src/powerpoint/, ADR-003): the
catalog (the library's default deck and its open brief, every layout at least once, each with
its drawing) exports in every built-in style, and reading the file back finds every title in its
title placeholder, every text, every note, native shapes with the same names in every style, and
colours and fonts only from the style's tokens. Text that does not fit, an existing file, an unknown style and a
layout without a drawing each write nothing and exit 1. No browser and no PowerPoint: the file
is read back with python-pptx (ADR-012)."""

import io
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from building import DECK, FakeFiles
from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.presentation import Presentation as Pres
from test_brand_packs import DARK, write_pack

from src.cli import main
from src.config import Settings
from src.deck.layouts import load_layouts, models
from src.deck.library import DEFAULT_DECK, load_library
from src.deck.loader import read_deck, to_deck
from src.deck.uses import resolve_uses
from src.files import FileSystem
from src.powerpoint.canvas import SLIDE_HEIGHT, SLIDE_WIDTH
from src.powerpoint.drawings.frame import CONTENT, columns
from src.powerpoint.export import DRAWINGS, draw_deck, export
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

FILES = FileSystem()
STYLES = load_styles(FILES)
OUT = Path("/decks/deck.pptx")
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


def text_of(shape: Any) -> str:
    return shape.text_frame.text if shape.has_text_frame else ""


def texts(slide: Any) -> str:
    return "\n".join(text_of(shape) for shape in slide.shapes)


def notes_of(slide: Any) -> str:
    return slide.notes_slide.notes_text_frame.text


@pytest.fixture(scope="module")
def exported() -> dict[str, Pres]:
    return {style: export_catalog(style) for style in STYLES.names()}


# The catalog in every built-in style.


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


def test_two_styles_differ_only_in_colours_and_fonts(
    exported: dict[str, Pres],
) -> None:
    def outline(presentation: Pres) -> list[list[tuple[str, str, int, int]]]:
        return [
            [(s.name, text_of(s), s.left, s.top) for s in slide.shapes]
            for slide in presentation.slides
        ]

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


# One slide: the tracer bullet, and every way the command refuses.

COVER = """meta: {title: Tracer}
slides:
  - pattern: cover
    kicker: The kicker
    title: The title
    notes: Say this first.
"""


def run(deck_text: str, *extra: str, **files: bytes) -> tuple[int, FakeFiles]:
    fake = FakeFiles(
        {DECK: deck_text, **{DECK.parent / k: v for k, v in files.items()}}
    )
    args = ["pptx", str(DECK), "--style", "neutral-light", "-o", str(OUT), *extra]
    return main(args, fake), fake


def test_a_cover_slide_exports_its_title_kicker_and_notes(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, files = run(COVER)

    assert code == 0
    data = files.binary[OUT]
    out = capsys.readouterr().out.strip()
    assert out.startswith(f"wrote {OUT} (1 slide, ") and out.endswith(" KB)")
    (slide,) = Presentation(io.BytesIO(data)).slides
    assert slide.shapes.title is not None
    assert slide.shapes.title.text_frame.text == "The title"
    kicker: Any = next(s for s in slide.shapes if s.name == "Kicker")
    run_ = kicker.text_frame.paragraphs[0].runs[0]
    look = look_of(resolve_tokens(STYLES.get("neutral-light")))
    assert run_.font.name == look.fonts["--font-mono"].name == "Courier New"
    title_run = slide.shapes.title.text_frame.paragraphs[0].runs[0]
    assert title_run.font.name == look.fonts["--font-display"].name == "Arial"
    assert f"#{run_.font.color.rgb}" == look.colour("--accent-text").upper()
    assert notes_of(slide) == "Say this first."


def test_an_existing_file_is_never_overwritten(tmp_path: Path) -> None:
    deck = tmp_path / "deck.yaml"
    deck.write_text(COVER, encoding="utf-8")
    out = tmp_path / "deck.pptx"
    args = ["pptx", str(deck), "--style", "atw-deep-water", "-o", str(out)]
    assert main(args) == 0
    before = out.read_bytes()

    assert main(args) == 1
    assert out.read_bytes() == before


def test_an_existing_path_is_refused_through_the_file_interface(
    capsys: pytest.CaptureFixture[str],
) -> None:
    fake = FakeFiles({DECK: COVER, OUT: b"hand edits"})
    args = ["pptx", str(DECK), "--style", "neutral-light", "-o", str(OUT)]

    assert main(args, fake) == 1
    assert fake.binary == {}
    assert f"{OUT}: already exists" in capsys.readouterr().err


def test_text_that_cannot_fit_names_the_slide_and_field(
    capsys: pytest.CaptureFixture[str],
) -> None:
    long = " ".join(["Overflowing"] * 120)
    deck = COVER + "  - pattern: cards\n    title: Fine\n    cards:\n"
    deck += f"      - {{title: One}}\n      - {{title: Two, body: {long}}}\n"

    code, files = run(deck)

    assert code == 1
    assert files.binary == {}
    min_size = TEXT_ROLES["body"].min
    expected = (
        "deck.yaml: slide 2 (cards): field 'cards[2].body' does not fit its box "
        f"at {min_size:g}pt"
    )
    assert capsys.readouterr().err.splitlines() == [expected]


def test_an_unknown_style_lists_the_known_ones(
    capsys: pytest.CaptureFixture[str],
) -> None:
    fake = FakeFiles({DECK: COVER})
    args = ["pptx", str(DECK), "--style", "sepia", "-o", str(OUT)]

    assert main(args, fake) == 1
    assert fake.binary == {}
    assert capsys.readouterr().err.strip() == (
        f"style 'sepia' is unknown; known styles: {', '.join(STYLES.names())}"
    )


def test_a_deck_with_findings_writes_nothing(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, files = run("meta: {title: Bad}\nslides:\n  - pattern: cover\n")

    assert code == 1
    assert files.binary == {}
    assert capsys.readouterr().err.startswith("deck.yaml: slide 1 (cover): ")


def test_a_layout_without_a_drawing_fails_naming_the_ones_with_one(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delitem(DRAWINGS, "cover")

    code, files = run(COVER)

    assert code == 1
    assert files.binary == {}
    known = ", ".join(sorted(DRAWINGS))
    assert capsys.readouterr().err.strip() == (
        "deck.yaml: slide 1 (cover): layout 'cover' has no PowerPoint drawing; "
        f"layouts with one: {known}"
    )


def test_a_raster_poster_the_deck_supplies_is_the_one_picture() -> None:
    png = io.BytesIO()
    Image.new("RGB", (160, 90), "#336699").save(png, format="PNG")
    deck = "meta: {title: Demo}\nslides:\n  - pattern: demo\n    title: Watch\n"
    deck += "    poster: frame.png\n"

    code, files = run(deck, **{"frame.png": png.getvalue()})

    assert code == 0
    (slide,) = Presentation(io.BytesIO(files.binary[OUT])).slides
    pictures = [s for s in slide.shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]
    assert [p.name for p in pictures] == ["Poster"]


SPLIT_IMAGE = """meta: {title: Pier}
slides:
  - pattern: split
    title: The north pier
    visual: {kind: image, src: pier.png, caption: The pier at low tide}
"""


def test_a_split_image_visual_exports_as_a_picture_with_its_caption() -> None:
    png = io.BytesIO()
    Image.new("RGB", (160, 90), "#336699").save(png, format="PNG")

    code, files = run(SPLIT_IMAGE, **{"pier.png": png.getvalue()})

    assert code == 0
    (slide,) = Presentation(io.BytesIO(files.binary[OUT])).slides
    pictures = [s for s in slide.shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]
    assert [p.name for p in pictures] == ["Visual src"]
    assert "The pier at low tide" in texts(slide)


def test_a_split_image_that_is_not_raster_is_a_frame_named_in_a_notice(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, files = run(SPLIT_IMAGE.replace("pier.png", "pier.webp"))

    assert code == 0
    (slide,) = Presentation(io.BytesIO(files.binary[OUT])).slides
    assert not [s for s in slide.shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]
    assert "Visual src" in [s.name for s in slide.shapes]
    assert "The pier at low tide" in texts(slide)
    assert "'visual.src' pier.webp is not a raster picture" in capsys.readouterr().out


def test_a_poster_that_is_not_a_picture_is_one_line_naming_it(
    capsys: pytest.CaptureFixture[str],
) -> None:
    deck = "meta: {title: Demo}\nslides:\n  - pattern: demo\n    title: Watch\n"
    deck += "    poster: frame.png\n"

    code, files = run(deck, **{"frame.png": b"not a picture"})

    assert code == 1
    assert files.binary == {}
    assert (
        capsys.readouterr()
        .err.strip()
        .endswith("slide 1 (demo): 'poster' frame.png is not a picture")
    )


def test_a_trend_draws_each_series_as_a_native_line_through_its_points() -> None:
    deck = """meta: {title: Trend}
slides:
  - pattern: trend
    title: Up
    x: [Q1, Q2, Q3]
    series: [{name: Sales, values: [1, 2, 4]}]
    target: {value: 3}
"""
    code, files = run(deck)

    assert code == 0
    (slide,) = Presentation(io.BytesIO(files.binary[OUT])).slides
    line: Any = next(s for s in slide.shapes if s.name == "Series 1")
    assert line.shape_type == MSO_SHAPE_TYPE.FREEFORM
    assert {"Axis", "Target", "Target label", "X 1", "X 3"} <= {
        s.name for s in slide.shapes
    }


def test_a_cycle_sets_its_words_and_its_ring_in_equal_halves() -> None:
    deck = """meta: {title: Cycle}
slides:
  - pattern: cycle
    title: Round
    focus: 2
    nodes:
      - {name: One, detail: First.}
      - {name: Two, detail: Second.}
      - {name: Three, detail: Third.}
      - {name: Four, detail: Fourth.}
"""
    code, files = run(deck)

    assert code == 0
    (slide,) = Presentation(io.BytesIO(files.binary[OUT])).slides
    shapes = {s.name: s for s in slide.shapes}
    words, ring = columns(CONTENT, 2)
    assert (shapes["Title"].left, shapes["Title"].width) == (words.x, words.w)
    top = shapes["Node 1"]
    assert top.left + top.width // 2 == ring.x + ring.w // 2
    assert min(shapes[f"Node {n}"].left for n in range(1, 5)) >= ring.x


def colour_of(shape: Any) -> str:
    return f"#{shape.text_frame.paragraphs[0].runs[0].font.color.rgb}"


def test_the_trend_example_names_each_line_at_its_end_as_live_text() -> None:
    example = Path(__file__).resolve().parents[2] / "src/layouts/trend/example.yaml"
    code, files = run(example.read_text(encoding="utf-8"))

    assert code == 0
    (slide,) = Presentation(io.BytesIO(files.binary[OUT])).slides
    shapes: dict[str, Any] = {s.name: s for s in slide.shapes}
    look = look_of(resolve_tokens(STYLES.get("neutral-light")))
    first, second = shapes["Series 1 name"], shapes["Series 2 name"]
    assert first.has_text_frame and first.shape_type == MSO_SHAPE_TYPE.TEXT_BOX
    assert text_of(first) == "Self-service requests · 72.5%"
    assert colour_of(first) == look.colour("--accent-text").upper()
    assert text_of(second) == "Manual tickets · 27.5%"
    assert colour_of(second) == look.colour("--muted").upper()
    # Each label sits right of the plot, by the end of its line: the higher line's higher.
    line = shapes["Series 1"]
    assert first.left >= line.left + line.width
    assert first.top < second.top
    assert shapes["Axis"].width < SLIDE_WIDTH * 0.7  # the plot leaves room for them
    assert [s.name for s in slide.shapes].count("Series 1 name") == 1
    assert {"Target label", "Event label"} <= shapes.keys()


def test_a_trend_with_a_name_past_the_limit_draws_the_legend_instead() -> None:
    deck = """meta: {title: Trend}
slides:
  - pattern: trend
    title: Up
    x: [Q1, Q2, Q3]
    series:
      - {name: Sales, values: [1, 2, 4], focal: true}
      - {name: Returns counted across every region, values: [3, 2, 1]}
"""
    code, files = run(deck)

    assert code == 0
    (slide,) = Presentation(io.BytesIO(files.binary[OUT])).slides
    shapes: dict[str, Any] = {s.name: s for s in slide.shapes}
    assert text_of(shapes["Series 1 name"]) == "Sales"
    assert text_of(shapes["Series 2 name"]) == "Returns counted across every region"
    # The legend row sits above the plot, which keeps its full width.
    assert shapes["Series 1 name"].top < shapes["Series 1"].top
    assert shapes["Axis"].width > SLIDE_WIDTH * 0.8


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


def test_files_create_bytes_and_tell_whether_a_path_exists(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "out.pptx"
    assert not FILES.exists(path)

    FILES.create_bytes(path, b"PK")

    assert FILES.exists(path) and FILES.read_bytes(path) == b"PK"
    with pytest.raises(FileExistsError):
        FILES.create_bytes(path, b"other")
    assert FILES.read_bytes(path) == b"PK"


class _SavedMeanwhile(FakeFiles):
    """A file saved at the output path after the export checked it and before it wrote."""

    def exists(self, path: Path) -> bool:
        return False if path == OUT else super().exists(path)

    def create_bytes(self, path: Path, data: bytes) -> None:
        raise FileExistsError(path)


def test_a_file_saved_during_the_export_is_not_overwritten(
    capsys: pytest.CaptureFixture[str],
) -> None:
    fake = _SavedMeanwhile({DECK: COVER})
    args = ["pptx", str(DECK), "--style", "neutral-light", "-o", str(OUT)]

    assert main(args, fake) == 1
    assert fake.binary == {}
    assert capsys.readouterr().err.strip() == (
        f"{OUT}: already exists; pptx never overwrites a file"
    )


# Without --style the export follows the build's order: meta.style, then the start_style
# setting, then the registry's default; the setting may name a brand pack's style.


def accent_of(data: bytes) -> str:
    """The colour of the cover's kicker: the style's --accent-text."""
    (slide,) = Presentation(io.BytesIO(data)).slides
    kicker: Any = next(s for s in slide.shapes if s.name == "Kicker")
    return f"#{kicker.text_frame.paragraphs[0].runs[0].font.color.rgb}"


def test_without_style_the_start_style_setting_names_the_style() -> None:
    fake = FakeFiles({DECK: COVER})
    args = ["pptx", str(DECK), "-o", str(OUT)]

    assert main(args, fake, Settings(start_style="atw-chart-room")) == 0
    look = look_of(resolve_tokens(STYLES.get("atw-chart-room")))
    assert accent_of(fake.binary[OUT]) == look.colour("--accent-text").upper()


def test_without_style_or_setting_the_registry_default_is_drawn() -> None:
    fake = FakeFiles({DECK: COVER})

    assert main(["pptx", str(DECK), "-o", str(OUT)], fake, Settings()) == 0
    look = look_of(resolve_tokens(STYLES.get(STYLES.default)))
    assert accent_of(fake.binary[OUT]) == look.colour("--accent-text").upper()


def test_an_unknown_start_style_writes_nothing_even_with_a_style(
    capsys: pytest.CaptureFixture[str],
) -> None:
    fake = FakeFiles({DECK: COVER})
    args = ["pptx", str(DECK), "--style", "neutral-light", "-o", str(OUT)]

    assert main(args, fake, Settings(start_style="nope")) == 1
    assert fake.binary == {}
    assert capsys.readouterr().err.strip() == (
        f"start_style 'nope' is unknown; known styles: {', '.join(STYLES.names())}"
    )


def test_the_setting_may_name_a_style_of_a_brand_pack(tmp_path: Path) -> None:
    pack = write_pack(tmp_path / "packs")
    fake = FakeFiles({DECK: COVER})
    config = Settings(brand_packs=[pack], start_style="fernhollow-dark")

    assert main(["pptx", str(DECK), "-o", str(OUT)], fake, config) == 0
    assert accent_of(fake.binary[OUT]) == DARK["--accent-text"].upper()
