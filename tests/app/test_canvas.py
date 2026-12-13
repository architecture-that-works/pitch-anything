"""The canvas layout (#33): text, shapes and placeholders placed by hand, each by a percent box.
A shape names its fill and its stroke after a style token, so the sketch follows every style;
an empty placeholder shows what it asks for. Checked on the built HTML text (ADR-012)."""

import re

import yaml
from building import OUT, build_text, sections

from src.deck.contract import split_contract
from src.deck.layouts import LAYOUTS_DIR

TEMPLATE = (LAYOUTS_DIR / "canvas" / "canvas.html").read_text(encoding="utf-8")


def _choices(key: str) -> list[str]:
    contract, _ = split_contract("canvas", TEMPLATE)
    elements = next(f for f in contract.fields if f["name"] == "elements")
    return elements["items"][key]["values"]


def _build(*elements: dict) -> str:
    slide = {"pattern": "canvas", "title": "Sketch", "elements": list(elements)}
    code, files = build_text(
        yaml.safe_dump({"meta": {"title": "T"}, "slides": [slide]})
    )
    assert code == 0
    return sections(files.writes[OUT])[0]


def test_every_fill_and_stroke_a_shape_may_name_reads_the_token_of_that_name() -> None:
    for key, prop in (("fill", "background"), ("stroke", "border-color")):
        for value in _choices(key):
            if value == "none":
                continue
            rule = re.search(rf"\.{key}-{value} \{{([^}}]*)\}}", TEMPLATE)
            assert rule, (key, value)
            assert f"{prop}: var(--{value})" in rule[1], (key, value)


def test_a_line_shape_draws_in_its_stroke_colour_not_the_transparent_border() -> None:
    # The shape's own border is forced transparent; the line is its ::before, which must
    # read the colour the stroke class sets, or a line shape shows nothing in any style.
    rule = re.search(r"\.shape-line::before \{([^}]*)\}", TEMPLATE)
    assert rule
    assert "border-top: 2px solid currentColor" in rule[1]
    assert "inherit" not in rule[1]
    for value in _choices("stroke"):
        if value == "none":
            continue
        stroke = re.search(rf"\.stroke-{value} \{{([^}}]*)\}}", TEMPLATE)
        assert stroke and f"; color: var(--{value})" in stroke[1], value

    section = _build({"type": "shape", "shape": "line", "stroke": "accent",
                      "box": [10, 50, 30, 2]})  # fmt: skip
    assert "shape-line" in section and "stroke-accent" in section


def test_an_element_sits_at_its_percent_box_and_a_shape_carries_its_tokens() -> None:
    section = _build(
        {"type": "shape", "shape": "ellipse", "fill": "accent", "stroke": "danger",
         "dash": True, "label": "Store", "box": [10, 20, 30, 40]},
    )  # fmt: skip

    assert 'style="left: 10%; top: 20%; width: 30%; height: 40%"' in section
    assert "shape-ellipse fill-accent stroke-danger dash" in section
    assert '<span class="canvas-label">Store</span>' in section
    assert '<h2 class="canvas-title">Sketch</h2>' in section


def test_an_empty_placeholder_shows_its_prompt_and_a_filled_one_its_text() -> None:
    section = _build(
        {"type": "placeholder", "role": "title", "box": [0, 0, 10, 10]},
        {"type": "placeholder", "prompt": "Drop the chart here", "box": [0, 0, 10, 10]},
        {"type": "placeholder", "role": "quote", "text": "Said", "box": [0, 0, 10, 10]},
    )

    assert '<p class="canvas-prompt">Add a title</p>' in section
    assert '<p class="canvas-prompt">Drop the chart here</p>' in section
    assert 'class="canvas-text text-h2 align-left"' in section
