"""What the layout tests share about every layout of a talk (src/layouts/, ADR-002): the first
layouts, which a later change may not lose, and the text an example's slide shows. It holds no
build and no test. Each example is built once per format in test_examples.py, which holds the
layouts found from their folders (``KNOWN``) and the fields a layout does not show as text
(``NOT_SHOWN``); the changes a layout's contract refuses are unit rows of ``RULES``
(test_layout_rules.py); the folder, token and word-count reads are in test_layouts_unit.py."""

from typing import Any

import pytest
from building import example
from test_examples import HIDDEN_KEYS, NOT_SHOWN, shown

pytestmark = pytest.mark.unit

# The layouts the first talks were written with: the floor a later change may not sink below.
FIRST_LAYOUTS = {
    "agenda", "brief", "cards", "chapter", "closing", "compare", "cover", "demo",
    "journey", "layers", "quote", "split", "statement", "stats", "timeline",
}  # fmt: skip


def shown_by(name: str) -> list[str]:
    """The text the example slide of layout ``name`` shows."""
    return shown(_slide(name), HIDDEN_KEYS | NOT_SHOWN.get(name, set()))


def _slide(name: str) -> dict[str, Any]:
    return example(name)["slides"][0]
