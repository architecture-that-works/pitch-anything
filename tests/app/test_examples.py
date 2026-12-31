"""Every layout's example (src/layouts/<name>/example.yaml, a deck of one slide, ADR-002) builds
as a page in the registry's default style, through the one command line, with no finding and
showing the slide's text. A broken layout fails its own case, which stays under 0.3 seconds; how
CI measures the run is in tests/README.md § Time. Every example's PowerPoint file is one export of
the whole catalog, in test_powerpoint_catalog_system.py.

Each built-in style builds the library's default deck with the default style's slide markup
(ADR-005): only the look changes, and the PowerPoint file is made from that page. The default deck
uses every layout but the brief, so a layout broken in one style only is caught here unless it is
the brief: that is the accepted gap. Each style's token contract is a unit row of test_styles.py.

The page's shown text is looked for only in the slide's section body, after its opening tag, so
the title copied into ``data-title`` cannot hide a slide that stopped showing it.

No browser: the page is read as HTML text (ADR-012). A new layout adds its case by adding its
folder; only a field its example holds without showing it as text is written here
(``NOT_SHOWN``)."""

from pathlib import Path
from typing import Any

import pytest
from building import OUT, FakeFiles, build_at, example, sections
from markupsafe import escape
from test_build import slides

from src.cli import main
from src.deck.layouts import LAYOUTS_DIR, load_layouts
from src.deck.library import DEFAULT_DECK
from src.deck.loader import read_deck
from src.files import FileSystem
from src.styles.registry import load_styles

pytestmark = pytest.mark.integration

KNOWN = sorted(load_layouts(FileSystem()))
# Never shown on a slide: the layout's name and the speaker notes.
HIDDEN_KEYS = {"pattern", "notes"}
# What a layout's example holds without showing it as text: a choice that steers the layout,
# a link target, an index, a file.
NOT_SHOWN = {
    "agenda": {"current"},
    # The places the number is shown with, as in trend.
    "bignum": {"decimals"},
    # A brick's ring is shown as its word (Adopt), not as the raw value.
    "bricks": {"ring"},
    "canvas": {"kind", "x", "y", "w", "h", "shape", "fill", "stroke", "role", "to"},
    "closing": {"url"},
    # The step in focus is lit, not written.
    "cycle": {"focus"},
    "demo": {"poster"},
    "execsummary": {"signal"},
    "hook": {"variant"},
    "layers": {"kind"},
    "pipeline": {"focus"},
    "scorecard": {"direction", "health", "spark"},
    "split": {"kind"},
    "trend": {"decimals"},
}


def shown(value: Any, hidden: set[str], key: str = "") -> list[str]:
    """The text a slide shows: every string and number under its keys, minus the ``hidden``
    ones. An empty place (null) shows nothing."""
    if key in hidden or isinstance(value, bool) or value is None:
        return []
    if isinstance(value, dict):
        return [t for k, v in value.items() for t in shown(v, hidden, k)]
    if isinstance(value, list):
        return [t for v in value for t in shown(v, hidden, key)]
    return [f"{value:g}" if isinstance(value, float) else str(value)]


def build_page(path: Path, *flags: str) -> tuple[int, str]:
    files = FakeFiles({})
    code = main(["build", str(path), "-o", str(OUT), *flags], files)
    return code, files.writes.get(OUT, "")


@pytest.mark.parametrize("name", KNOWN)
def test_the_example_of_a_layout_builds_and_shows_its_text(
    name: str, capsys: pytest.CaptureFixture[str]
) -> None:
    slide = example(name)["slides"][0]

    code, page = build_page(LAYOUTS_DIR / name / "example.yaml")

    assert capsys.readouterr().err == ""
    assert code == 0
    (section,) = sections(page)
    opening, _, body = section.partition(">")
    assert f'data-pattern="{name}"' in opening
    for text in shown(slide, HIDDEN_KEYS | NOT_SHOWN.get(name, set())):
        assert str(escape(text)) in body, text


@pytest.fixture(scope="module")
def reference() -> str:
    """The default deck's slide markup in the registry's default style: the page's deck
    element, built once for every style case."""
    code, page = build_page(DEFAULT_DECK)
    assert code == 0
    return slides(page)


@pytest.mark.parametrize("style", load_styles(FileSystem()).names())
def test_a_built_in_style_builds_the_default_deck_with_the_default_markup(
    style: str, reference: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """The default deck leaves out only the brief, the accepted gap."""
    deck = read_deck(FileSystem(), DEFAULT_DECK)

    code, files = build_at(
        DEFAULT_DECK, {**deck, "meta": {**deck["meta"], "style": style}}
    )

    assert capsys.readouterr().err == ""
    assert code == 0
    page = files.writes[OUT]
    assert f'data-style="{style}"' in page.split(">")[1]
    assert slides(page) == reference
