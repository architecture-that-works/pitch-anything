"""Emphasis on the page (issue #92): ``*word*`` in the accent and ``**word**`` strong in a title,
a statement or a quote, read from the one grammar (src/deck/emphasis.py); the asterisks never
print, every other text stays escaped, and a field without emphasis is left as written. One
deck built in memory, checked on its HTML (ADR-012); the grammar and the PowerPoint runs are in
``test_emphasis_unit.py``."""

import pytest
from building import OUT, build_text, sections

pytestmark = pytest.mark.integration

DECK = """\
meta:
  title: A *moving* talk
slides:
  - pattern: statement
    text: Motion that *means* something.
  - pattern: closing
    title: <b>Bold</b> is **text** and *this* is not
  - pattern: chapter
    title: A *new* part
  - pattern: quote
    text: It was *finally* fast.
    cite: Alex *Doe*
"""


def test_the_page_marks_emphasis_without_asterisks_and_escapes_the_rest() -> None:
    code, files = build_text(DECK)
    page = files.writes[OUT]
    statement, closing, chapter, quote = sections(page)

    assert code == 0
    assert "<title>A moving talk</title>" in page
    assert "Motion that <em>means</em> something." in statement
    assert "*" not in statement
    assert (
        "&lt;b&gt;Bold&lt;/b&gt; is <strong>text</strong> and <em>this</em> is not"
    ) in closing
    assert "<b>" not in closing
    assert 'data-title="&lt;b&gt;Bold&lt;/b&gt; is text and this is not"' in closing
    assert "<h2 data-slide-title>A <em>new</em> part</h2>" in chapter
    assert 'data-title="A new part"' in chapter
    assert (
        "<blockquote data-slide-title>It was <em>finally</em> fast.</blockquote>"
        in quote
    )
    # A field the layout does not emphasise keeps its asterisks.
    assert '<span class="quote-cite">Alex *Doe*</span>' in quote
