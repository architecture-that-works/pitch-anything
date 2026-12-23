"""Every layout's example (src/layouts/<name>/example.yaml, a deck of one slide, ADR-002) builds
once per output format in the registry's default style, through the one command line: the
page and the PowerPoint file, each with no finding and showing the slide's text. A broken
layout fails its own case in each format it affects. Each layout × format case stays under 0.3
seconds in CI's durations report.

Each built-in style builds the library's default deck in both formats with the default style's
slide markup (ADR-005): only the look changes. The default deck uses every layout but the brief,
so a layout broken in one style only is caught here unless it is the brief: that is the accepted
gap. Each style's token contract is a unit row of test_styles.py.

No browser: the page is read as HTML text and the PowerPoint file back with python-pptx
(ADR-003, ADR-012). A new layout adds its two cases by adding its folder; only a field its
example holds without showing it as text is written here (``NOT_SHOWN``)."""

import io
from pathlib import Path
from typing import Any

import pytest
from building import OUT, FakeFiles, build_at, example, sections
from markupsafe import escape
from pptx import Presentation
from test_build import slides
from test_powerpoint import texts
from test_powerpoint_unit import NOT_SHOWN as EXPORT_NOT_SHOWN
from test_powerpoint_unit import outline

from src.cli import main
from src.deck.layouts import LAYOUTS_DIR, load_layouts
from src.deck.library import DEFAULT_DECK
from src.deck.loader import read_deck
from src.files import FileSystem
from src.styles.registry import load_styles

pytestmark = pytest.mark.integration

KNOWN = sorted(load_layouts(FileSystem()))
FORMATS = ("page", "pptx")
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
PPTX_OUT = Path("/decks/build/deck.pptx")
# The examples whose text does not fit the PowerPoint drawing's boxes in any style (found when
# this table first exported every example): the case is expected to fail, strictly, until the
# example or the drawing is fixed; then the mark goes.
DOES_NOT_FIT_PPTX = {
    "bricks": "bricks[n].use and bricks[n].limit do not fit at 11pt",
    "options": "options[2].note does not fit at 9pt",
    "scorecard": "focus.owner does not fit at 9pt",
}


def case(name: str, fmt: str) -> Any:
    reason = DOES_NOT_FIT_PPTX.get(name) if fmt == "pptx" else None
    marks = [pytest.mark.xfail(strict=True, reason=reason)] if reason else []
    return pytest.param(name, fmt, id=f"{name}-{fmt}", marks=marks)


def shown(
    value: Any, hidden: set[str], key: str = "", numbers: bool = True
) -> list[str]:
    """The text a slide shows: every string, and number unless ``numbers`` is false, under its
    keys, minus the ``hidden`` ones. An empty place (null) shows nothing."""
    if key in hidden or isinstance(value, bool) or value is None:
        return []
    if isinstance(value, dict):
        return [t for k, v in value.items() for t in shown(v, hidden, k, numbers)]
    if isinstance(value, list):
        return [t for v in value for t in shown(v, hidden, key, numbers)]
    if not isinstance(value, str) and not numbers:
        return []
    return [f"{value:g}" if isinstance(value, float) else str(value)]


def build_page(path: Path, *flags: str) -> tuple[int, str]:
    files = FakeFiles({})
    code = main(["build", str(path), "-o", str(OUT), *flags], files)
    return code, files.writes.get(OUT, "")


def build_pptx(path: Path, *flags: str) -> tuple[int, Any]:
    files = FakeFiles({})
    code = main(["pptx", str(path), "-o", str(PPTX_OUT), *flags], files)
    data = files.binary.get(PPTX_OUT)
    return code, None if data is None else Presentation(io.BytesIO(data))


@pytest.mark.parametrize(("name", "fmt"), [case(n, f) for n in KNOWN for f in FORMATS])
def test_the_example_of_a_layout_builds_and_shows_its_text(
    name: str, fmt: str, capsys: pytest.CaptureFixture[str]
) -> None:
    source = LAYOUTS_DIR / name / "example.yaml"
    slide = example(name)["slides"][0]
    hidden = HIDDEN_KEYS | NOT_SHOWN.get(name, set())

    if fmt == "page":
        code, page = build_page(source)
        assert capsys.readouterr().err == ""
        assert code == 0
        (section,) = sections(page)
        assert f'data-pattern="{name}"' in section
        for text in shown(slide, hidden):
            assert str(escape(text)) in section, text
    else:
        # Numbers are drawn through shown_number, so only the strings are looked for.
        code, presentation = build_pptx(source)
        assert capsys.readouterr().err == ""
        assert code == 0
        (drawn,) = presentation.slides
        words = texts(drawn)
        for text in shown(slide, hidden | EXPORT_NOT_SHOWN, numbers=False):
            assert text in words, text


@pytest.fixture(scope="module")
def reference() -> tuple[str, list[list[tuple[str, str, int, int]]]]:
    """The default deck's slide markup in the registry's default style: the page's deck
    element and the PowerPoint file's outline, built once for every style case."""
    code, page = build_page(DEFAULT_DECK)
    assert code == 0
    code, presentation = build_pptx(DEFAULT_DECK)
    assert code == 0
    return slides(page), outline(presentation)


@pytest.mark.parametrize("style", load_styles(FileSystem()).names())
def test_a_built_in_style_builds_the_default_deck_with_the_default_markup(
    style: str,
    reference: tuple[str, list[list[tuple[str, str, int, int]]]],
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Two builds of the whole default deck, a page and a PowerPoint file: this case's own
    ceiling is 1.5 seconds in CI, above the 0.3 of a layout × format case. The default deck
    leaves out only the brief, the accepted gap."""
    deck = read_deck(FileSystem(), DEFAULT_DECK)

    page_code, files = build_at(
        DEFAULT_DECK, {**deck, "meta": {**deck["meta"], "style": style}}
    )
    pptx_code, presentation = build_pptx(DEFAULT_DECK, "--style", style)

    assert capsys.readouterr().err == ""
    assert (page_code, pptx_code) == (0, 0)
    page = files.writes[OUT]
    assert f'data-style="{style}"' in page.split(">")[1]
    assert slides(page) == reference[0]
    assert outline(presentation) == reference[1]
