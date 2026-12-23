"""The default deck exported into a temporary folder keeps the four finished layouts'
drawings."""

from pathlib import Path

import pytest

from src.cli import main
from src.deck.library import DEFAULT_DECK
from src.powerpoint.drawings import items, words
from src.powerpoint.export import DRAWINGS

pytestmark = pytest.mark.system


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
