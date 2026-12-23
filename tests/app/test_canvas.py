"""The canvas layout (#55): text, shapes, placeholders and arrows (#95) placed by a percent box,
drawn in list order. An arrow runs along its box's middle line in a stroke token, drawn as a
native connector in the .pptx; a shape may carry its label inside it. A shape's fill and stroke name a colour token whose contrast the style contract already
checks for that role, so the sketch reads in every style; any other name is a bad value. An
empty placeholder shows its role's label on an open slide only. Checked on the built HTML text
(ADR-012), and on
the .pptx read back with python-pptx."""

import re
from typing import Any

import pytest
import yaml
from building import OUT, build_text, sections

from src.deck.contract import split_contract
from src.deck.layouts import LAYOUTS_DIR
from src.styles.contract import CONTRAST_PAIRS

pytestmark = pytest.mark.integration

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


EXAMPLE = LAYOUTS_DIR / "canvas" / "example.yaml"
ARROW = {"kind": "arrow", "x": 10, "y": 20, "w": 30, "h": 10}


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


@pytest.mark.parametrize("stroke", [None, "accent", "kind-2"])
def test_every_arrow_colour_is_a_stroke_token_paired_against_the_background(
    stroke: str | None,
) -> None:
    pairs = {(fg, bg) for fg, bg, _ in CONTRAST_PAIRS}
    for name in [*_values("stroke"), "muted"]:
        assert (f"--{name}", "--bg") in pairs, name
    arrow = {**ARROW, **({"stroke": stroke} if stroke else {})}
    assert f"color: var(--{stroke or 'muted'})" in _section(arrow)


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
