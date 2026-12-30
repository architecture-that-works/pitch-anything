"""The layouts that switch without a script (#54, #95): one radio and label per item, the one in
focus checked (the first when the slide sets no ``focus``), each named by the slide's index,
never its style or text, and one panel marker per item. Checked on the built HTML text (ADR-012)."""

import re

import pytest
from building import OUT, build_at, sections, single
from markupsafe import escape
from test_layouts import _slide, shown_by

from src.deck.layouts import LAYOUTS_DIR

pytestmark = pytest.mark.integration

# Each switching layout and the list that holds its items.
SWITCHING = {"tabs": "tabs", "cycle": "nodes"}


@pytest.mark.parametrize("name", sorted(SWITCHING))
def test_a_switching_layout_holds_one_radio_per_item_named_by_the_slide_index(
    name: str,
) -> None:
    deck = single(name)
    items = deck["slides"][0][SWITCHING[name]]
    focus = deck["slides"][0].get("focus", 1)
    # Second in the deck: the ids follow the slide's index, never its style or text.
    deck = {**deck, "slides": [{"pattern": "statement", "text": "First"}, _slide(name)]}

    code, files = build_at(LAYOUTS_DIR / name / "example.yaml", deck)

    assert code == 0
    page = files.writes[OUT]
    section = sections(page)[1]
    radios = re.findall(r"<input type=\"radio\"[^>]*>", section)
    assert len(radios) == len(items)
    assert section.count("<label ") == len(items)
    # One marker per panel, without a value: which one is open is the checked radio's to say.
    assert len(re.findall(r"<div [^>]*\bdata-panel>", section)) == len(items)
    for i, radio in enumerate(radios, start=1):
        assert 'name="slide-2-choice"' in radio
        assert f'id="slide-2-choice-{i}"' in radio
        assert f'for="slide-2-choice-{i}"' in section
        assert radio.endswith(" checked>") == (i == focus)
    assert re.search(rf"\.{name}-radio:nth-of-type\(1\):checked ~ ", page)
    for text in shown_by(name):
        assert str(escape(text)) in section, text
