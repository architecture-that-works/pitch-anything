"""The journey without a build: the tracker reads its colours from five tracker tokens set
from style tokens, and the journey deck passes the generated schema."""

import re

import pytest
from jsonschema import Draft202012Validator
from test_talk_journey import four_stations

from src.deck.layouts import LAYOUTS_DIR, load_layouts, models
from src.deck.schema import build_deck_schema
from src.files import FileSystem

pytestmark = pytest.mark.unit


PAGE_CSS = LAYOUTS_DIR.parent / "html" / "deck.css"


def test_the_tracker_reads_its_colours_from_five_tracker_tokens_set_from_style_tokens() -> (
    None
):
    css = PAGE_CSS.read_text(encoding="utf-8")
    tokens = dict(re.findall(r"^\s*(--tracker-[\w-]+):\s*([^;]+);", css, re.MULTILINE))

    assert sorted(tokens) == [
        "--tracker-current-fill",
        "--tracker-current-outline",
        "--tracker-label",
        "--tracker-passed-fill",
        "--tracker-upcoming-outline",
    ]
    assert all(v.startswith("var(--") for v in tokens.values())
    tracker_rules = re.findall(r"\.tracker[^{]*\{([^}]*)\}", css)
    colours = re.findall(
        r"(?:color|background|border)[^:]*:\s*([^;]+);", "".join(tracker_rules)
    )
    assert colours and all("var(--tracker-" in c or "var(" not in c for c in colours)


def test_the_journey_deck_passes_the_generated_schema() -> None:
    """Over the unit budget (1.5 s of its own): it generates the whole deck schema and
    validates a whole deck against it."""
    schema = build_deck_schema(models(load_layouts(FileSystem())))

    assert list(Draft202012Validator(schema).iter_errors(four_stations())) == []
    first = schema["properties"]["slides"]["items"]["oneOf"][0]["allOf"][0]["then"]
    assert first["properties"]["station"]["anyOf"][0]["type"] == ["string", "number"]
