"""The one command line and the page stylesheet, read as committed text: `pitch` is the one
script of pyproject.toml, and deck.css reads contract tokens only."""

import re
import tomllib
from pathlib import Path

import pytest
from test_build import ROOT

pytestmark = pytest.mark.unit


def test_the_pitch_command_is_the_one_command_line() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))

    assert project["project"]["scripts"] == {"pitch": "src.cli:main"}


def test_the_page_css_uses_contract_tokens_only() -> None:
    css = (Path(__file__).parents[2] / "src/html/deck.css").read_text(encoding="utf-8")

    assert re.search(r"#[0-9A-Fa-f]{3,8}\b", css) is None
    assert "rgb" not in css and "hsl" not in css
    for prop in ("color", "background", "font-family"):
        for value in re.findall(rf"(?<![-\w]){prop}: ([^;]+);", css):
            assert value.startswith("var(--"), (prop, value)
