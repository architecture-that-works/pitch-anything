"""The shape of the user documents, kept by test: the interface page has exactly its six
headings in order, and no paragraph stands in both the interface page and the guide, so each
line of the contract has one home."""

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.system

ROOT = Path(__file__).parents[2]
INTERFACE = ROOT / "docs" / "interface.md"
GUIDE = ROOT / "docs" / "guide.md"
HEADINGS = ["Purpose", "Submit", "Retrieve", "When it fails", "Promise", "Extend"]
TABLE_RULE = re.compile(r"^\|[\s:|-]+\|$")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def paragraphs(text: str) -> set[str]:
    """Each blank-line paragraph outside fenced code, headings and table rules dropped,
    whitespace collapsed and lower-cased."""
    found: set[str] = set()
    block: list[str] = []
    fenced = False
    for line in [*text.splitlines(), ""]:
        stripped = line.strip()
        if stripped.startswith("```"):
            fenced = not fenced
            continue
        if fenced or stripped.startswith("#") or TABLE_RULE.match(stripped):
            continue
        if stripped:
            block.append(stripped)
        elif block:
            found.add(" ".join(" ".join(block).split()).lower())
            block = []
    return found


def test_the_interface_page_has_exactly_the_six_headings_in_order() -> None:
    lines = _read(INTERFACE).splitlines()
    headings = [line[3:].strip() for line in lines if line.startswith("## ")]

    assert headings == HEADINGS


def test_no_paragraph_appears_in_both_the_interface_page_and_the_guide() -> None:
    shared = paragraphs(_read(INTERFACE)) & paragraphs(_read(GUIDE))

    assert sorted(shared) == []


def test_a_paragraph_is_found_outside_code_and_whatever_its_wrapping() -> None:
    text = "# Title\n\nOne  line\nwrapped.\n\n```\nnot this\n```\n\n|---|---|\n"

    assert paragraphs(text) == {"one line wrapped."}
