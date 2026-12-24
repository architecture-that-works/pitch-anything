"""How the documents' paragraphs are found, on text in memory: a paragraph is the same
whatever its wrapping, and fenced code, headings and table rules are no paragraph."""

import pytest
from test_docs_shape import paragraphs

pytestmark = pytest.mark.unit


def test_a_paragraph_is_found_outside_code_and_whatever_its_wrapping() -> None:
    text = "# Title\n\nOne  line\nwrapped.\n\n```\nnot this\n```\n\n|---|---|\n"

    assert paragraphs(text) == {"one line wrapped."}
