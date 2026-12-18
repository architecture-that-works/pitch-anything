"""The canvas layout (#55): text, shapes, placeholders and arrows (#95) placed by a percent box,
drawn in list order. An arrow runs along its box's middle line in a stroke token, drawn as a
native connector in the .pptx; a shape may carry its label inside it. A shape's fill and stroke name a colour token whose contrast the style contract already
checks for that role, so the sketch reads in every style; any other name is a bad value. An
empty placeholder shows its role's label on an open slide only. Checked on the built HTML text
(ADR-012), and on
the .pptx read back with python-pptx."""

import io
import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from building import OUT, build_text, sections
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

from src.cli import main
from src.deck.check import check_deck
from src.deck.contract import split_contract
from src.deck.layouts import LAYOUTS_DIR, load_layouts, models
from src.deck.loader import read_deck, to_deck
from src.files import FileSystem
from src.powerpoint.export import export
from src.styles.contract import CONTRAST_PAIRS, OPTIONAL_TOKENS, TOKENS
from src.styles.registry import load_styles
from src.styles.tokens import resolve_tokens

TEMPLATE = (LAYOUTS_DIR / "canvas" / "canvas.html").read_text(encoding="utf-8")
BOX = {"x": 10, "y": 20, "w": 30, "h": 40}
LABELS = {"title": "Title", "subtitle": "Subtitle", "body": "Body", "quote": "Quote"}


def _values(key: str) -> list[str]:
    contract, _ = split_contract("canvas", TEMPLATE)
    elements = next(f for f in contract.fields if f["name"] == "elements")
    return elements["items"][key]["values"]


def _run(*elements: dict[str, Any], status: str | None = None) -> tuple[int, str]:
    """Build one canvas slide of ``elements``: the exit code and the page (empty on failure)."""
    slide: dict[str, Any] = {"pattern": "canvas", "elements": list(elements)}
    if status:
        slide["status"] = status
    code, files = build_text(
        yaml.safe_dump({"meta": {"title": "T"}, "slides": [slide]})
    )
    return code, files.writes.get(OUT, "")


def _section(*elements: dict[str, Any], status: str | None = None) -> str:
    code, page = _run(*elements, status=status)
    assert code == 0
    return sections(page)[0]


@pytest.mark.parametrize("key", ["fill", "stroke"])
def test_every_fill_and_stroke_name_is_a_colour_token_of_the_style_contract(
    key: str,
) -> None:
    tokens = {**TOKENS, **OPTIONAL_TOKENS}
    for name in _values(key):
        assert tokens.get(f"--{name}") == "color", (key, name)


def test_a_shape_reads_its_fill_and_stroke_as_the_tokens_of_those_names() -> None:
    section = _section(
        {
            "kind": "shape",
            "shape": "ellipse",
            "fill": "kind-2-fill",
            "stroke": "kind-2",
            **BOX,
        }
    )

    assert "canvas-shape--ellipse" in section
    assert (
        'style="left: 10%; top: 20%; width: 30%; height: 40%; z-index: 1; '
        'background: var(--kind-2-fill); border-color: var(--kind-2)"'
    ) in section


@pytest.mark.parametrize("key", ["fill", "stroke"])
def test_a_colour_outside_the_token_names_fails_naming_the_field_path(
    key: str, capsys: pytest.CaptureFixture[str]
) -> None:
    text = {"kind": "text", "text": "A", **BOX}
    code, page = _run(text, text, {"kind": "shape", key: "red", **BOX})

    assert (code, page) == (1, "")
    assert capsys.readouterr().err.startswith(
        f"deck.yaml: slide 1 (canvas): 'elements[3].{key}' must be one of "
        + ", ".join(_values(key))
    )


def test_elements_are_drawn_in_list_order_a_later_one_on_top() -> None:
    section = _section(
        *({"kind": "text", "text": f"Item {i}", **BOX} for i in range(1, 4))
    )

    found = re.findall(r"z-index: (\d+)\">Item (\d)<", section)
    assert found == [("1", "1"), ("2", "2"), ("3", "3")]


def test_a_placeholder_with_text_takes_its_role_s_type_size() -> None:
    section = _section({"kind": "placeholder", "role": "quote", "text": "Said", **BOX})

    assert 'class="canvas-el canvas-text canvas-role--quote"' in section
    assert ">Said</p>" in section


@pytest.mark.parametrize("status", ["draft", "review"])
def test_an_empty_placeholder_shows_its_role_s_label_on_an_open_slide(
    status: str,
) -> None:
    section = _section(
        *({"kind": "placeholder", "role": role, **BOX} for role in LABELS),
        status=status,
    )

    for i, label in enumerate(LABELS.values(), start=1):
        assert f'z-index: {i}">{label}</p>' in section


@pytest.mark.parametrize("status", [None, "final"])
def test_an_empty_placeholder_shows_nothing_on_a_closed_slide(
    status: str | None,
) -> None:
    section = _section(
        *({"kind": "placeholder", "role": role, **BOX} for role in LABELS),
        status=status,
    )

    assert "canvas-empty" not in section
    for label in LABELS.values():
        assert f">{label}</p>" not in section


def test_the_canvas_declares_no_word_budget() -> None:
    assert models(load_layouts(FileSystem()))["canvas"].word_budget is None


EXAMPLE = LAYOUTS_DIR / "canvas" / "example.yaml"
ARROW = {"kind": "arrow", "x": 10, "y": 20, "w": 30, "h": 10}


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


def test_an_arrow_builds_as_a_line_in_the_muted_token_pointing_right_by_default() -> (
    None
):
    section = _section(ARROW)

    assert 'class="canvas-el canvas-arrow canvas-arrow--right"' in section
    assert "z-index: 1; color: var(--muted)" in section


@pytest.mark.parametrize("to", ["right", "left", "down", "up"])
def test_an_arrow_points_the_way_its_to_key_says_in_its_stroke_token(to: str) -> None:
    section = _section({**ARROW, "to": to, "stroke": "accent"})

    assert f"canvas-arrow--{to}" in section
    assert "color: var(--accent)" in section
    assert re.search(rf"\.canvas-arrow--{to}::after \{{", TEMPLATE)


def test_an_arrow_without_its_width_is_a_missing_field_finding(
    capsys: pytest.CaptureFixture[str],
) -> None:
    arrow = {k: v for k, v in ARROW.items() if k != "w"}
    code, page = _run(arrow)

    assert (code, page) == (1, "")
    assert "'elements[1].w' is required" in capsys.readouterr().err


@pytest.mark.parametrize("key", ["x", "y", "w", "h"])
def test_the_deck_check_reports_an_arrow_missing_any_box_key(key: str) -> None:
    arrow = {k: v for k, v in ARROW.items() if k != key}

    findings = check_deck(_deck(arrow), models(load_layouts(FileSystem())))

    assert any(f"'elements[1].{key}' is required" in str(f) for f in findings)


@pytest.mark.parametrize("stroke", [None, "accent", "kind-2"])
def test_every_arrow_colour_is_a_stroke_token_paired_against_the_background(
    stroke: str | None,
) -> None:
    pairs = {(fg, bg) for fg, bg, _ in CONTRAST_PAIRS}
    for name in [*_values("stroke"), "muted"]:
        assert (f"--{name}", "--bg") in pairs, name
    arrow = {**ARROW, **({"stroke": stroke} if stroke else {})}
    assert f"color: var(--{stroke or 'muted'})" in _section(arrow)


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


def test_a_shape_carries_its_label_inside_it_in_the_body_role_and_text_token() -> None:
    shape = {"kind": "shape", "fill": "card", "text": "Inside", **BOX}

    section = _section(shape)

    assert re.search(
        r'class="canvas-el canvas-shape[^>]*><p class="canvas-label">Inside</p></div>',
        section,
    )
    assert re.search(
        r"\.canvas-label \{[^}]*var\(--t-body\)[^}]*color: var\(--text\)", TEMPLATE
    )
    pairs = {(fg, bg) for fg, bg, _ in CONTRAST_PAIRS}
    for fill in _values("fill"):
        assert ("--text", f"--{fill}") in pairs, fill


def test_a_shape_s_label_exports_as_a_text_named_after_its_element() -> None:
    shapes, findings = _shapes(_deck({"kind": "shape", "text": "Inside", **BOX}))

    assert findings == []
    (label,) = [s for s in shapes if s.name == "Element 1 text"]
    assert label.text_frame.text == "Inside"


def test_the_example_joins_three_labelled_shapes_with_two_arrows(
    tmp_path: Path,
) -> None:
    out = tmp_path / "canvas.html"
    assert main(["build", str(EXAMPLE), "-o", str(out)]) == 0
    section = sections(out.read_text(encoding="utf-8"))[0]

    assert section.count("canvas-shape--") == 3
    assert section.count("canvas-label") == 3
    assert section.count("canvas-arrow--") == 2


def test_pitch_pptx_exports_the_example_with_its_two_arrows(tmp_path: Path) -> None:
    out = tmp_path / "canvas.pptx"

    assert main(["pptx", str(EXAMPLE), "-o", str(out)]) == 0
    shapes = list(Presentation(str(out)).slides[0].shapes)
    lines = [s for s in shapes if s.shape_type == MSO_SHAPE_TYPE.LINE]
    assert len(lines) == 2
    assert (
        sum(s.name.endswith(" text") and s.name != "Element 7 text" for s in shapes)
        == 3
    )


@pytest.mark.parametrize("style", sorted(STYLES.styles))
def test_the_example_exports_without_a_finding_in_every_built_in_style(
    style: str,
) -> None:
    shapes, findings = _shapes(read_deck(FileSystem(), EXAMPLE), style)

    assert findings == []
    assert sum(s.shape_type == MSO_SHAPE_TYPE.LINE for s in shapes) == 2
