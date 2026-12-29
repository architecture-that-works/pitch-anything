"""The copy of a rendered page that a browser reads for the PowerPoint export: the page with a
script ahead of its own. The page `pitch build` writes never holds it, so the reading script is
loaded here and is no part of ``PageAssets``."""

from pathlib import Path

from src.files import Reader

_SCRIPT = Path(__file__).parent / "page_reading.js"
# Where the page's own scripts start (src/html/shell.html).
_PAGE_SCRIPTS = '<script type="application/json" id="deck-styles">'


def load_reading_script(reader: Reader) -> str:
    return reader.read_text(_SCRIPT)


def reading_copy(page: str, script: str) -> str:
    """``page`` with ``script`` ahead of its own scripts."""
    at = page.index(_PAGE_SCRIPTS)
    return f"{page[:at]}<script>\n{script}</script>\n{page[at:]}"
