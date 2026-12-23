"""The layers map decided without a build: every cell and chip counts as words and
references do not, and the layout declares its budget and one kind per kind hue."""

import pytest
from test_layers import HERE, example_map

from src.deck.check import visible_words
from src.deck.contract import split_contract
from src.deck.layouts import load_layouts, models
from src.deck.loader import to_deck
from src.files import FileSystem
from src.styles.contract import KIND_HUES

pytestmark = pytest.mark.unit


LAYERS = HERE / "layers.html"


def test_every_cell_and_chip_counts_as_words_and_references_do_not() -> None:
    slide = example_map()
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
