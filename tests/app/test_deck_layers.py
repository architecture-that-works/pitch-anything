"""The layers layout (src/layouts/layers/layers.html, ADR-002, ADR-005): a platform map of
layers, lanes, shared bars, kinds, zones and steps builds to HTML in which each part sits at
its declared place under a stable role-and-position name, kinds take their colour from the
style's kind tokens, and every cell and chip counts as words. Checked on the built HTML text,
without a browser (ADR-012)."""

import re
from pathlib import Path
from typing import Any

import yaml

from src.cli import main
from src.deck.check import visible_words
from src.deck.contract import split_contract
from src.deck.layouts import LAYOUTS_DIR, load_layouts, models
from src.deck.loader import read_deck, to_deck
from src.files import FileSystem
from src.styles.contract import KIND_HUES

FIXTURES = Path(__file__).parent / "fixtures"
LAYERS = LAYOUTS_DIR / "layers" / "layers.html"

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
    source = tmp_path / "deck.yaml"
    deck = {"meta": {"title": "T"}, "slides": list(slides)}
    source.write_text(yaml.safe_dump(deck, sort_keys=False), encoding="utf-8")
    out = tmp_path / "deck.html"
    code = main(["build", str(source), "-o", str(out)])
    return code, out.read_text(encoding="utf-8") if out.exists() else ""


def part(page: str, name: str) -> str:
    """The whole element named ``name`` (its ``data-name``); no layers element holds another
    of its own tag."""
    pattern = rf'<(\w+)[^>]* data-name="{name}"[^>]*>.*?</\1>'
    match = re.search(pattern, page, re.DOTALL)
    assert match is not None, name
    return match.group(0)


def catalog_layers() -> dict[str, Any]:
    deck = read_deck(FileSystem(), FIXTURES / "catalog.yaml")
    return next(s for s in deck["slides"] if s["pattern"] == "layers")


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
    _, page = build(tmp_path, catalog_layers())

    assert part(page, "chip r2c1-3").endswith(">Payments</li>")
    assert part(page, "step r3c3").endswith(">3</span>")
    assert 'class="layers-cell"' in part(page, "cell r3c2")
    assert part(page, "rail row-4").count("layers-line") == 1
    head = part(page, "head col-2")
    assert "Sellers" in head and '<p class="layers-line">Small shops</p>' in head


def test_spans_bars_zones_and_the_axis_land_at_their_declared_places(
    tmp_path: Path,
) -> None:
    _, page = build(tmp_path, catalog_layers())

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


def test_every_cell_and_chip_counts_as_words_and_references_do_not() -> None:
    slide = catalog_layers()
    deck = {"meta": {"title": "T"}, "slides": [slide]}
    (model,) = to_deck(deck, models(load_layouts(FileSystem()))).slides
    texts = [slide["kicker"], slide["title"], *slide["kinds"], slide["axis"]["label"]]
    texts += [v for r in slide["rows"] for v in r.values()]
    texts += [v for c in slide["columns"] for v in c.values()]
    texts += [b["name"] for b in slide["bars"]] + [b["line"] for b in slide["bars"]]
    texts += [z["label"] for z in slide["zones"]]
    for row in slide["cells"]:
        for cell in filter(None, row):
            texts += [cell["text"]] if "text" in cell else cell["chips"]

    assert visible_words(model) == sum(len(t.split()) for t in texts)


def test_the_layout_declares_its_budget_and_as_many_kinds_as_there_are_kind_hues() -> (
    None
):
    declared, _ = split_contract("layers", LAYERS.read_text(encoding="utf-8"))
    kinds = next(f for f in declared.fields if f["name"] == "kinds")
    css = LAYERS.read_text(encoding="utf-8")

    assert declared.budget == 120
    assert kinds["max"] == len(KIND_HUES)
    for n in range(1, len(KIND_HUES) + 1):
        assert f".layers-cell.kind-{n} " in css and f".layers-swatch.kind-{n} " in css


def test_two_maps_in_one_deck_ship_the_layout_css_once(tmp_path: Path) -> None:
    code, page = build(tmp_path, catalog_layers(), TRACER)

    assert code == 0
    assert page.count('data-pattern="layers"') == 2
    assert page.count(".layers-grid {") == 1
