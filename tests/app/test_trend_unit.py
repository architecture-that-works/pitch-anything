"""The trend's colours: the axis, grid and end labels take theirs from a token, each text
pair passing in each built-in style."""

import re

import pytest
from test_trend import TREND

from src.files import FileSystem
from src.styles.contract import CONTRAST_PAIRS
from src.styles.contrast import check_contrast
from src.styles.registry import load_styles

pytestmark = pytest.mark.unit


TEMPLATE = TREND / "trend.html"

BUILT_IN = {"atw-deep-water", "atw-chart-room", "neutral-dark", "neutral-light"}


def _colours() -> dict[str, str]:
    css = TEMPLATE.read_text(encoding="utf-8").split("<style>")[1]
    rules = re.findall(r"([^{}]+)\{([^}]*)\}", css)
    return {
        selector.strip().split("\n")[-1].strip(): declaration
        for selector, declaration in rules
    }


# Requirement 4: every colour a style token, every text pair passing in each built-in style.


def test_axis_grid_and_end_labels_take_their_colour_from_a_token() -> None:
    rules = _colours()

    text = {
        ".trend-tick": "--muted",
        ".trend-end": "--muted",
        ".trend-end.focal": "--accent-text",
    }
    for selector, token in text.items():
        assert re.search(rf"(?<!-)color: var\({token}\)", rules[selector]), selector
        assert (token, "--bg", 4.5) in CONTRAST_PAIRS
    assert "stroke: var(--track)" in rules[".trend-grid"]
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgb", "".join(rules.values()))
    styles = load_styles(FileSystem())
    assert BUILT_IN <= set(styles.names())
    for name in BUILT_IN:
        assert check_contrast(styles.get(name)) == []
