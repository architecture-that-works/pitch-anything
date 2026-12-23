"""What a layout draws on the page, built into a temporary folder and checked on the built
HTML text, without a browser (ADR-012):

- layers (ADR-002, ADR-005): a platform map of layers, lanes, shared bars, kinds, zones and
  steps builds to HTML in which each part sits at its declared place under a stable
  role-and-position name, and kinds take their colour from the style's kind tokens;
- canvas: the example joins three labelled shapes with two arrows.

The cases built in memory are in test_layout_rendering.py."""

import re
from pathlib import Path
from typing import Any

import pytest
from building import CANVAS_EXAMPLE, build_deck, example, sections

from src.cli import main

pytestmark = pytest.mark.system

# The tracer bullet: two layers, two lanes, one kind, one empty cell.
TRACER: dict[str, Any] = {
    "pattern": "layers",
    "title": "A small map",
    "rows": [{"label": "Front"}, {"label": "Back"}],
    "columns": [{"head": "Lane A"}, {"head": "Lane B"}],
    "cells": [
        [{"text": "Portal", "kind": "Ours"}, None],
        [{"chips": ["Queue", "Store"]}, {"text": "Ledger"}],
    ],
    "kinds": ["Ours"],
}


def build(tmp_path: Path, *slides: dict[str, Any]) -> tuple[int, str]:
    return build_deck(tmp_path, {"meta": {"title": "T"}, "slides": list(slides)})


def part(page: str, name: str) -> str:
    """The whole element named ``name`` (its ``data-name``); no layers element holds another
    of its own tag."""
    pattern = rf'<(\w+)[^>]* data-name="{name}"[^>]*>.*?</\1>'
    match = re.search(pattern, page, re.DOTALL)
    assert match is not None, name
    return match.group(0)


def example_map() -> dict[str, Any]:
    """The layers layout's example slide."""
    return example("layers")["slides"][0]


def test_the_tracer_map_builds_with_its_kind_coloured_from_the_style_tokens(
    tmp_path: Path,
) -> None:
    code, page = build(tmp_path, TRACER)

    assert code == 0
    cell = part(page, "cell r1c1")
    assert 'class="layers-cell kind-1"' in cell and "Portal" in cell
    legend = part(page, "legend kind-1")
    assert 'class="layers-swatch kind-1"' in legend and "Ours" in legend
    assert re.search(r"--kind-1-fill: #[0-9A-F]{6};", page)
    assert ".layers-cell.kind-1 { border: 2px solid var(--kind-1); " in page
    assert "background: var(--kind-1-fill)" in page


def test_an_empty_cell_stays_empty_and_keeps_its_place(tmp_path: Path) -> None:
    _, page = build(tmp_path, TRACER)

    empty = part(page, "cell r1c2")

    assert 'class="layers-cell empty"' in empty
    assert "grid-row: 2; grid-column: 4 / span 1" in empty
    assert re.sub(r"<[^>]*>", "", empty).strip() == ""


def test_chips_steps_and_plain_cells_carry_their_names(tmp_path: Path) -> None:
    _, page = build(tmp_path, example_map())

    assert part(page, "chip r2c1-3").endswith(">Payments</li>")
    assert part(page, "step r3c3").endswith(">3</span>")
    assert 'class="layers-cell"' in part(page, "cell r3c2")
    assert part(page, "rail row-4").count("layers-line") == 1
    head = part(page, "head col-2")
    assert "Sellers" in head and '<p class="layers-line">Small shops</p>' in head


def test_spans_bars_zones_and_the_axis_land_at_their_declared_places(
    tmp_path: Path,
) -> None:
    _, page = build(tmp_path, example_map())

    # Grid lines: 1 the heads, 2-3 rows 1-2, 4 the bar after row 2, 5-6 rows 3-4;
    # grid columns: 1 a rows axis, 2 the rail, 3-5 the lanes.
    assert "grid-row: 3; grid-column: 4 / span 2" in part(page, "cell r2c2")
    assert 'data-name="cell r2c3"' not in page
    assert "grid-row: 6; grid-column: 3 / span 3" in part(page, "cell r4c1")
    assert "grid-row: 5; grid-column: 2" in part(page, "rail row-3")
    assert 'style="grid-row: 4"' in part(page, "bar 1")
    zone = part(page, "zone 1")
    assert "grid-row: 2 / 4; grid-column: 4 / 6" in zone
    assert "Seller zone" in zone
    assert 'class="layers-axis along-columns"' in part(page, "axis")


def test_two_bars_after_the_same_row_stack_in_their_order(tmp_path: Path) -> None:
    slide = {
        **TRACER,
        "bars": [
            {"name": "Last", "after": 2},
            {"name": "First", "after": 1},
            {"name": "Second", "after": 1},
        ],
        "zones": [{"label": "Z", "rows": [1, 2], "columns": [1, 1]}],
        "axis": {"label": "Deeper", "along": "rows"},
    }

    _, page = build(tmp_path, slide)

    assert 'style="grid-row: 3"' in part(page, "bar 2")
    assert 'style="grid-row: 4"' in part(page, "bar 3")
    assert "grid-row: 5;" in part(page, "rail row-2")
    assert 'style="grid-row: 6"' in part(page, "bar 1")
    assert "grid-row: 2 / 6; grid-column: 3 / 4" in part(page, "zone 1")
    assert 'style="grid-row: 2 / span 5"' in part(page, "axis")


def test_two_maps_in_one_deck_ship_the_layout_css_once(tmp_path: Path) -> None:
    code, page = build(tmp_path, example_map(), TRACER)

    assert code == 0
    assert page.count('data-pattern="layers"') == 2
    assert page.count(".layers-grid {") == 1


def test_the_example_joins_three_labelled_shapes_with_two_arrows(
    tmp_path: Path,
) -> None:
    out = tmp_path / "canvas.html"
    assert main(["build", str(CANVAS_EXAMPLE), "-o", str(out)]) == 0
    section = sections(out.read_text(encoding="utf-8"))[0]

    assert section.count("canvas-shape--") == 3
    assert section.count("canvas-label") == 3
    assert section.count("canvas-arrow--") == 2
