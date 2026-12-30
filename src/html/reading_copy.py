"""The copy of a rendered page that a browser reads for the PowerPoint export: the page with a
script ahead of its own, made of the fit judgement (text_fit.js), the images the reading asks for
(page_rasters.js) and the reading (page_reading.js). The page `pitch build` writes never holds
it, so these scripts are loaded here and are no part of ``PageAssets``."""

from pathlib import Path

from src.files import Reader

_FOLDER = Path(__file__).parent
_FIT = "text_fit.js"
# In the order they load: the reading calls the other two.
_SCRIPTS = (_FIT, "page_rasters.js", "page_reading.js")
# Where the page's own scripts start (src/html/shell.html).
_PAGE_SCRIPTS = '<script type="application/json" id="deck-styles">'


def load_fit_script(reader: Reader) -> str:
    """The one judgement of unfit texts, for a script that is put after it."""
    return reader.read_text(_FOLDER / _FIT)


def load_reading_script(reader: Reader) -> str:
    """The reading script, the scripts it calls ahead of it."""
    return "\n".join(reader.read_text(_FOLDER / name) for name in _SCRIPTS)


def reading_copy(page: str, script: str) -> str:
    """``page`` with ``script`` ahead of its own scripts."""
    at = page.index(_PAGE_SCRIPTS)
    return f"{page[:at]}<script>\n{script}</script>\n{page[at:]}"
