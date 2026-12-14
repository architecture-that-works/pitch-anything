"""The canvas layout (#55): text, shapes and placeholders placed by a percent box, drawn in list
order. A shape's fill and stroke name a colour token whose contrast the style contract already
checks for that role, so the sketch reads in every style; any other name is a bad value. An
empty placeholder shows its role's label on an open slide only. Checked on the built HTML text
(ADR-012)."""

import re
from typing import Any

import pytest
import yaml
from building import OUT, build_text, sections

from src.deck.contract import split_contract
from src.deck.layouts import LAYOUTS_DIR, load_layouts, models
from src.files import FileSystem
from src.styles.contract import OPTIONAL_TOKENS, TOKENS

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
