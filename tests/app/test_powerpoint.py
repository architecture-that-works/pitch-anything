"""An editable PowerPoint file drawn from a deck (``pitch pptx``, src/powerpoint/, ADR-003): the
catalog (the library's default deck and its open brief, every layout at least once, each with
its drawing) exports in every built-in style, and reading the file back finds every title in its
title placeholder, every text, every note, native shapes with the same names in every style, and
colours and fonts only from the style's tokens. Text that does not fit, an existing file, an unknown style and a
layout without a drawing each write nothing and exit 1. The finished agenda, cards, compare and
tabs (#93) keep their rail, grid, arrows and pills in the drawing, and each of their examples
builds, checks and fits in every built-in style. No browser and no PowerPoint: the file
is read back with python-pptx (ADR-012)."""

import io
from pathlib import Path
from typing import Any

import pytest
from building import DECK, FakeFiles, build_text, example_text
from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE

from src.cli import main
from src.config import Settings
from src.files import FileSystem
from src.powerpoint.canvas import SLIDE_WIDTH
from src.powerpoint.drawings.frame import CONTENT, columns
from src.powerpoint.export import DRAWINGS
from src.powerpoint.look import look_of
from src.styles.contract import (
    TEXT_ROLES,
)
from src.styles.contrast import check_contrast
from src.styles.registry import load_styles
from src.styles.tokens import resolve_tokens

pytestmark = pytest.mark.integration

FILES = FileSystem()
STYLES = load_styles(FILES)
OUT = Path("/decks/deck.pptx")


def text_of(shape: Any) -> str:
    return shape.text_frame.text if shape.has_text_frame else ""


def texts(slide: Any) -> str:
    return "\n".join(text_of(shape) for shape in slide.shapes)


def notes_of(slide: Any) -> str:
    return slide.notes_slide.notes_text_frame.text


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


# The finish of agenda, cards, compare and tabs (#93) in the drawing.

BUILT_IN = ("atw-deep-water", "atw-chart-room", "neutral-dark", "neutral-light")
FINISHED = ("agenda", "cards", "compare", "tabs")


def drawn(deck_text: str, style: str = "neutral-light") -> dict[str, Any]:
    """The shapes of the one slide ``pitch pptx`` draws, by name."""
    files = FakeFiles({DECK: deck_text})
    assert main(["pptx", str(DECK), "--style", style, "-o", str(OUT)], files) == 0
    (slide,) = Presentation(io.BytesIO(files.binary[OUT])).slides
    return {shape.name: shape for shape in slide.shapes}


def colour(token: str, style: str = "neutral-light") -> str:
    return resolve_tokens(STYLES.get(style)).colour(token).lstrip("#").upper()


def text_colour(shape: Any) -> str:
    return str(shape.text_frame.paragraphs[0].runs[0].font.color.rgb)


def fill_of(shape: Any) -> str | None:
    return str(shape.fill.fore_color.rgb) if shape.fill.type == 1 else None


def test_the_agenda_drawing_has_a_rail_and_lights_the_current_part() -> None:
    shapes = drawn(example_text("agenda"))  # four points, current: 2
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
    deck = example_text("agenda").replace("    current: 2\n", "")

    shapes = drawn(deck)
    assert not any(name.endswith("marker") for name in shapes)
    assert {text_colour(shapes[f"Point {n}"]) for n in range(1, 5)} == {
        colour("--text")
    }


def test_four_cards_stand_two_by_two_in_the_drawing() -> None:
    shapes = drawn(example_text("cards"))
    cards = [shapes[f"Card {n}"] for n in range(1, 5)]
    assert len({card.top for card in cards}) == 2
    assert len({card.left for card in cards}) == 2
    assert cards[0].top == cards[1].top < cards[2].top == cards[3].top


def test_each_compare_row_is_drawn_as_two_boxes_and_one_arrow_the_right_lit() -> None:
    shapes = drawn(example_text("compare"))
    arrows = [name for name in shapes if name.endswith("arrow")]
    assert arrows == ["Row 1 arrow", "Row 2 arrow"]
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
    shapes = drawn(example_text("tabs"))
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

    shapes = drawn(deck)

    assert [f"Tab {n}" in shapes for n in range(1, 6)] == [True] * 5


@pytest.mark.parametrize("style", BUILT_IN)
@pytest.mark.parametrize("name", FINISHED)
def test_each_finished_example_builds_checks_and_fits_in_every_built_in_style(
    name: str, style: str, capsys: pytest.CaptureFixture[str]
) -> None:
    deck = example_text(name).replace("meta:\n", f"meta:\n  style: {style}\n", 1)

    code, _ = build_text(deck)
    assert code == 0
    assert check_contrast(STYLES.get(style)) == []
    assert drawn(deck, style)
    assert capsys.readouterr().err == ""
