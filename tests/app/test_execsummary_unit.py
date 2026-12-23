"""The execsummary layout's loaded contract: a word budget of 90."""

import pytest

from src.deck.layouts import load_layouts, models
from src.files import FileSystem

pytestmark = pytest.mark.unit


def test_the_loaded_execsummary_layout_carries_a_word_budget_of_90() -> None:
    assert models(load_layouts(FileSystem()))["execsummary"].word_budget == 90
