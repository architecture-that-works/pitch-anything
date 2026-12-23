"""The canvas layout decided without a build: its colour names are contract tokens, it
declares no word budget, the deck check reports an arrow missing a box key, and the
PowerPoint export draws native connectors and labelled shapes in every built-in style."""

import io
from typing import Any

import pytest
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from test_canvas import ARROW, BOX, EXAMPLE, _values

from src.deck.check import check_deck
from src.deck.layouts import load_layouts, models
from src.deck.loader import read_deck, to_deck
from src.files import FileSystem
from src.powerpoint.export import export
from src.styles.contract import OPTIONAL_TOKENS, TOKENS
from src.styles.registry import load_styles
from src.styles.tokens import resolve_tokens

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("key", ["fill", "stroke"])
def test_every_fill_and_stroke_name_is_a_colour_token_of_the_style_contract(
    key: str,
) -> None:
    tokens = {**TOKENS, **OPTIONAL_TOKENS}
    for name in _values(key):
        assert tokens.get(f"--{name}") == "color", (key, name)


def test_the_canvas_declares_no_word_budget() -> None:
    assert models(load_layouts(FileSystem()))["canvas"].word_budget is None


def _deck(*elements: dict[str, Any]) -> dict[str, Any]:
    return {
        "meta": {"title": "T"},
        "slides": [{"pattern": "canvas", "elements": list(elements)}],
    }


STYLES = load_styles(FileSystem())


def _shapes(
    data: dict[str, Any], style: str = STYLES.default
) -> tuple[list[Any], list[Any]]:
    """The deck exported to .pptx in ``style``: the first slide's shapes and the fit
    findings."""
    files = FileSystem()
    deck = to_deck(data, models(load_layouts(files)))
    drawn = export(files, EXAMPLE, deck, resolve_tokens(STYLES.get(style)))
    assert drawn.data is not None
    return list(Presentation(io.BytesIO(drawn.data)).slides[0].shapes), drawn.findings


@pytest.mark.parametrize("key", ["x", "y", "w", "h"])
def test_the_deck_check_reports_an_arrow_missing_any_box_key(key: str) -> None:
    arrow = {k: v for k, v in ARROW.items() if k != key}

    findings = check_deck(_deck(arrow), models(load_layouts(FileSystem())))

    assert any(f"'elements[1].{key}' is required" in str(f) for f in findings)


def test_an_arrow_exports_as_a_native_connector_with_a_triangle_head() -> None:
    shapes, findings = _shapes(_deck(ARROW))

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
    shapes, _ = _shapes(_deck({**ARROW, "to": to}))

    (line,) = [s for s in shapes if s.name == "Element 1"]
    across = to in ("right", "left")
    begin, end = (line.begin_x, line.end_x) if across else (line.begin_y, line.end_y)
    assert (begin > end) == start_after_end
    assert (line.begin_y == line.end_y) == across


def test_a_shape_s_label_exports_as_a_text_named_after_its_element() -> None:
    shapes, findings = _shapes(_deck({"kind": "shape", "text": "Inside", **BOX}))

    assert findings == []
    (label,) = [s for s in shapes if s.name == "Element 1 text"]
    assert label.text_frame.text == "Inside"


@pytest.mark.parametrize("style", sorted(STYLES.styles))
def test_the_example_exports_without_a_finding_in_every_built_in_style(
    style: str,
) -> None:
    shapes, findings = _shapes(read_deck(FileSystem(), EXAMPLE), style)

    assert findings == []
    assert sum(s.shape_type == MSO_SHAPE_TYPE.LINE for s in shapes) == 2
