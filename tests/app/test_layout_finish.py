"""The finish of the agenda, cards, compare and tabs layouts, restored from the 0.9.1 pack (issue
#93), on the page and in the PowerPoint export: the agenda's rail and its lit and done parts,
four cards two by two, compare rows as two boxes and one arrow with the right side lit, and the
tabs as pills with the chosen one filled above a full-width panel. Each example builds, passes
the contrast check and fits the PowerPoint file in every built-in style."""

import io
import re
from pathlib import Path
from typing import Any

import pytest
from building import DECK, FakeFiles, build_text, sections
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE

from src.cli import main
from src.deck.layouts import LAYOUTS_DIR
from src.deck.library import DEFAULT_DECK
from src.files import FileSystem
from src.powerpoint.drawings import items, words
from src.powerpoint.drawings.frame import CONTENT
from src.powerpoint.export import DRAWINGS
from src.styles.contrast import check_contrast
from src.styles.registry import load_styles
from src.styles.tokens import resolve_tokens

STYLES = load_styles(FileSystem())
BUILT_IN = ("atw-deep-water", "atw-chart-room", "neutral-dark", "neutral-light")
FINISHED = ("agenda", "cards", "compare", "tabs")
OUT = Path("/decks/deck.pptx")


def example_text(name: str) -> str:
    return (LAYOUTS_DIR / name / "example.yaml").read_text(encoding="utf-8")


def page_of(deck_text: str) -> str:
    """The one slide of a deck held in memory, built into the page."""
    code, files = build_text(deck_text)
    assert code == 0
    (section,) = sections(files.writes[Path("/decks/build/deck.html")])
    return section


def layout_css(name: str) -> str:
    text = (LAYOUTS_DIR / name / f"{name}.html").read_text(encoding="utf-8")
    return text.split("<style>")[1].split("</style>")[0]


def rule(css: str, selector: str) -> str:
    """The declarations of the last CSS rule one of whose selectors ends with ``selector``:
    a layout writes a part's own rule after the rule it shares with another part."""
    found = [
        body
        for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)
        if any(s.strip().endswith(selector) for s in selectors.split(","))
    ]
    assert found, selector
    return found[-1]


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


# 1. Agenda: a rail down the left of the list; the current part lit, the parts before it dimmed.


def test_the_agenda_has_a_rail_and_lights_the_current_part_dimming_those_before_it() -> (
    None
):
    page = page_of(example_text("agenda"))  # four points, current: 2
    parts = re.findall(r"<li [^>]*>", page)
    assert len(parts) == 4
    assert 'class="done"' in parts[0] and "aria-current" not in parts[0]
    assert 'class="now" aria-current="step"' in parts[1]
    assert all("class=" not in part for part in parts[2:])
    css = layout_css("agenda")
    assert "border-left: 2px solid var(--track);" in rule(css, ".agenda-list")
    assert "color: var(--text);" in rule(css, ".agenda-list li")
    assert "color: var(--muted);" in rule(css, ".agenda-list li.done")
    assert "color: var(--accent-text);" in rule(css, ".agenda-list li.now::before")
    assert "background: var(--accent);" in rule(css, ".agenda-list li.now::after")

    shapes = drawn(example_text("agenda"))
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


def test_an_agenda_without_current_lights_and_dims_nothing() -> None:
    deck = example_text("agenda").replace("    current: 2\n", "")

    assert "aria-current" not in page_of(deck)
    assert 'class="done"' not in page_of(deck)
    shapes = drawn(deck)
    assert not any(name.endswith("marker") for name in shapes)
    assert {text_colour(shapes[f"Point {n}"]) for n in range(1, 5)} == {
        colour("--text")
    }


# 2. Cards: four cards stand two by two under the title.


def test_four_cards_stand_two_by_two_on_the_page_and_in_the_drawing() -> None:
    page = page_of(example_text("cards"))
    assert page.count('<article class="card"') == 4
    assert 'class="cards-grid cols-2"' in page

    shapes = drawn(example_text("cards"))
    cards = [shapes[f"Card {n}"] for n in range(1, 5)]
    assert len({card.top for card in cards}) == 2
    assert len({card.left for card in cards}) == 2
    assert cards[0].top == cards[1].top < cards[2].top == cards[3].top


# 3. Compare: each row a pair of boxes with an arrow between them; the right side lit.


def test_each_compare_row_is_two_boxes_and_one_arrow_with_the_right_side_lit() -> None:
    page = page_of(example_text("compare"))
    rows = page.split("data-step")[1:]
    assert len(rows) == 2
    assert page.count('class="compare-arrow" aria-hidden="true"') == len(rows)
    for row in rows:
        row = row.split("</div>")[0]
        assert row.count("compare-arrow") == 1
        assert row.index("compare-left") < row.index("compare-arrow")
        assert row.index("compare-arrow") < row.index("compare-right")
    css = layout_css("compare")
    right = rule(css, ".compare-right")
    assert "background: var(--accent-fill);" in right
    assert "border: 1px solid var(--accent);" in right
    assert "color: var(--text);" in right
    left = rule(css, ".compare-left")
    assert "background: var(--card);" in left and "color: var(--muted);" in left
    assert "color: var(--accent);" in rule(css, ".compare-arrow")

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


# 4. Tabs: pills, the chosen one filled; the panel takes the width of the slide.


def test_the_tabs_are_pills_the_chosen_filled_and_the_panel_full_width() -> None:
    css = layout_css("tabs")
    assert "border-radius: 999px;" in rule(css, ".tabs-label")
    assert "color: var(--muted);" in rule(css, ".tabs-label")
    chosen = rule(css, ".tabs-label:nth-child(5)")
    assert "background: var(--accent);" in chosen and "color: var(--bg);" in chosen
    assert "max-width" not in rule(css, ".tabs-panel")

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


# 5. Every colour a token, every pair passing in all four built-in styles: each example builds,
# checks and fits in each style.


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


def test_the_default_deck_exports_with_the_four_layouts_keeping_their_drawings(
    tmp_path: Path,
) -> None:
    out = tmp_path / "deck.pptx"

    assert main(["pptx", str(DEFAULT_DECK), "-o", str(out)]) == 0
    assert out.stat().st_size > 0
    assert DRAWINGS["agenda"] is words.agenda
    assert {DRAWINGS[name] for name in ("cards", "compare", "tabs")} == {
        items.cards,
        items.compare,
        items.tabs,
    }
