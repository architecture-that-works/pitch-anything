"""The copy of a rendered page that a browser reads for the PowerPoint export: the page with a
script ahead of its own. The page `pitch build` writes never holds it, so the reading script and
the fit script it calls are loaded here and are no part of ``PageAssets``."""

from pathlib import Path

from src.files import Reader

_READING = Path(__file__).parent / "page_reading.js"
_FIT = Path(__file__).parent / "text_fit.js"
# Where the page's own scripts start (src/html/shell.html).
_PAGE_SCRIPTS = '<script type="application/json" id="deck-styles">'


def load_fit_script(reader: Reader) -> str:
    """The one judgement of unfit texts, for a script that is put after it."""
    return reader.read_text(_FIT)


def load_reading_script(reader: Reader) -> str:
    """The reading script, the fit script it calls ahead of it."""
    return load_fit_script(reader) + reader.read_text(_READING)


def reading_copy(page: str, script: str) -> str:
    """``page`` with ``script`` ahead of its own scripts."""
    at = page.index(_PAGE_SCRIPTS)
    return f"{page[:at]}<script>\n{script}</script>\n{page[at:]}"
