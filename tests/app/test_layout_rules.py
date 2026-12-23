"""The rules of a layout's contract, checked without a build: a change to the layout's example
slide, held in memory, is run through the strict deck check (src/deck/check.py,
``check_deck``), which reports one finding naming the slide, the layout and the field. A
layout's rule rows move here from ``BREAKS`` (tests/app/test_layouts.py), one layout at a time;
the hook's came first."""

from typing import Any

import pytest
from building import changed, single

from src.deck.check import check_deck
from src.deck.layouts import load_layouts, models
from src.files import FileSystem

pytestmark = pytest.mark.unit

LAYOUTS = models(load_layouts(FileSystem()))
# Per layout, the changes to its example slide that its contract refuses: the path changed
# (``cards.1.tag``, positions from 0), the value put there (``None``: the field is left out),
# the one message the check then reports and the field that finding names.
RULES: dict[str, dict[str, tuple[str, Any, str, str]]] = {
    "hook": {
        "missing headline": (
            "headline",
            None,
            "'headline' is required",
            "headline",
        ),
        "unknown variant": (
            "variant",
            "poster",
            "'variant' must be one of full-bleed, split, artifact",
            "variant",
        ),
        "an image": ("image", "hero.png", "unknown field 'image'", "image"),
        "a line both command and output": (
            "artifact",
            {"lines": [{"cmd": "make", "out": "done"}]},
            "'artifact.lines[1]' must hold exactly one of cmd, out",
            "artifact.lines[1]",
        ),
    },
}


@pytest.mark.parametrize(
    ("name", "row"),
    [(name, row) for name, rows in RULES.items() for row in rows.values()],
    ids=[f"{name}: {case}" for name, rows in RULES.items() for case in rows],
)
def test_a_slide_that_breaks_its_layout_is_one_finding_naming_slide_layout_and_field(
    name: str, row: tuple[str, Any, str, str]
) -> None:
    path, value, message, field = row
    slide = changed(single(name)["slides"][0], path, value)

    findings = check_deck(single(name, slide), LAYOUTS)

    assert len(findings) == 1
    (finding,) = findings
    assert finding.slide == 1
    assert finding.message.startswith(f"slide 1 ({name}): {message}")
    assert finding.field == field
