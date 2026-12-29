"""The copy of a rendered page that a browser reads for the PowerPoint export: the page with a
script ahead of its own, made of the reading (page_reading.js) and the images it asks for
(page_rasters.js). The page `pitch build` writes never holds it, so the reading script is loaded
here and is no part of ``PageAssets``."""

from pathlib import Path

from src.files import Reader

# In the order they load: the reading calls the rasters.
_SCRIPTS = ("page_rasters.js", "page_reading.js")
# Where the page's own scripts start (src/html/shell.html).
_PAGE_SCRIPTS = '<script type="application/json" id="deck-styles">'


def load_reading_script(reader: Reader) -> str:
    folder = Path(__file__).parent
    return "\n".join(reader.read_text(folder / name) for name in _SCRIPTS)


def reading_copy(page: str, script: str) -> str:
    """``page`` with ``script`` ahead of its own scripts."""
    at = page.index(_PAGE_SCRIPTS)
    return f"{page[:at]}<script>\n{script}</script>\n{page[at:]}"
