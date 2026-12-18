"""The type scale (#77): a slide is one 16:9 box whose every text is a role of ``TEXT_ROLES``, so
it looks the same on a laptop and a projector. The page stylesheet reads the window once, in the
slide unit ``--u``; the page sets ``--t-<role>`` from ``TEXT_ROLES``; every font size of a layout,
a partial and the page stylesheet is one of those roles. A slide title is then 5.4% (the title
role) or, on a dense layout, 3.5% (the heading role) of the slide's width at any window by
construction. The one exception is the bignum number, sized to fit half the slide by an expression
whose only length is the slide unit. Checked on the CSS text and the built page, with no browser
(ADR-012); the window sizes themselves are checked by hand."""

import re
from pathlib import Path

import pytest
from building import OUT, build_text

from src.deck.layouts import LAYOUTS_DIR
from src.styles.contract import TEXT_ROLES

PAGE_CSS = LAYOUTS_DIR.parent / "html" / "deck.css"
LAYOUT_FILES = sorted(LAYOUTS_DIR.glob("**/*.html"), key=lambda p: p.name)
ROLE_SIZES = {f"var(--t-{role})" for role in TEXT_ROLES} | {"inherit"}
# What a font shorthand may hold before its size: a style, a variant, a weight.
FONT_KEYWORDS = {
    "normal",
    "italic",
    "oblique",
    "small-caps",
    "bold",
    "bolder",
    "lighter",
}
RULE = re.compile(r"([^{}]+)\{([^{}]*)\}")
FONT = re.compile(r"(?<![\w-])(font-size|font)\s*:\s*([^;}\"]+)")
VIEWPORT = re.compile(r"\d(?:vw|vh|vmin|vmax)\b")
# The bignum number's size: min/max/calc of unitless numbers, the slide unit and its length.
SLIDE_UNIT_ONLY = re.compile(
    r"(?:min\(|max\(|calc\(|var\(--u\)|var\(--chars\)|[\d.\s*/+,()-])+"
)


def _bignum_size(name: str, selector: str, value: str) -> bool:
    """Whether ``value`` is the one size that is not a role: the bignum number's, whose only
    length is the slide unit."""
    return (
        name == "bignum.html"
        and selector == ".bignum-num"
        and SLIDE_UNIT_ONLY.fullmatch(value) is not None
        and "var(--u)" in value
    )


def _size(prop: str, value: str) -> str:
    """The size a ``font-size`` or ``font`` declaration sets."""
    if prop == "font-size":
        return value
    for token in value.split():
        if token not in FONT_KEYWORDS and not re.fullmatch(r"\d{3}", token):
            return token.split("/")[0]
    return value


def font_size_findings(name: str, text: str) -> list[str]:
    """One line per font size in ``text`` that is not a text role: the file, the selector (or
    the style attribute) and the value. ``text`` is a stylesheet, or a layout whose CSS sits in
    its ``<style>`` blocks and its markup's style attributes."""
    blocks = (
        re.findall(r"<style>(.*?)</style>", text, re.DOTALL)
        if name.endswith(".html")
        else [text]
    )
    rules = [
        (" ".join(selector.split()), body)
        for block in blocks
        for selector, body in RULE.findall(
            re.sub(r"/\*.*?\*/", "", block, flags=re.DOTALL)
        )
    ]
    rules += [("style attribute", a) for a in re.findall(r'style="([^"]*)"', text)]
    return [
        f"{name}: {selector}: {value.strip()}"
        for selector, body in rules
        for prop, value in FONT.findall(body)
        if _size(prop, value.strip()) not in ROLE_SIZES
        and not _bignum_size(name, selector, value.strip())
    ]


def unit_findings(css: str) -> list[str]:
    """The page stylesheet defines ``--u`` once, and no other line reads the window."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    units = re.findall(r"^\s*--u\s*:.*$", css, re.MULTILINE)
    found = [] if len(units) == 1 else [f"--u is defined {len(units)} times"]
    return found + [
        f"reads the window: {line.strip()}"
        for line in css.splitlines()
        if VIEWPORT.search(line) and line not in units[:1]
    ]


@pytest.mark.parametrize("path", [*LAYOUT_FILES, PAGE_CSS], ids=lambda p: p.name)
def test_every_font_size_of_a_layout_and_the_page_is_a_text_role(path: Path) -> None:
    assert font_size_findings(path.name, path.read_text(encoding="utf-8")) == []


def test_the_page_stylesheet_reads_the_window_once_in_the_slide_unit() -> None:
    css = PAGE_CSS.read_text(encoding="utf-8")

    assert unit_findings(css) == []
    assert "--u: calc(min(100vw, 100vh * 16 / 9) / 100);" in css


BIGNUM_SIZE = "min(calc(26 * var(--u)), calc(40 * var(--u) / (var(--chars) * 0.62)))"
# A layout or stylesheet that sizes text of its own, and the finding it fails with.
FAILING = {
    "a size in rem": (
        "own.html",
        "<style>.own h2 { font-size: 2rem; }</style>",
        "own.html: .own h2: 2rem",
    ),
    "a clamp with a fixed maximum": (
        "own.html",
        "<style>.own p { font-size: clamp(1rem, 3vw, 2rem); }</style>",
        "own.html: .own p: clamp(1rem, 3vw, 2rem)",
    ),
    "a size in em in a font shorthand": (
        "own.html",
        "<style>.own i { font: 500 0.85em/1.3 var(--font-mono); }</style>",
        "own.html: .own i: 500 0.85em/1.3 var(--font-mono)",
    ),
    "a role the contract does not name": (
        "own.css",
        ".own { font-size: var(--t-huge); }",
        "own.css: .own: var(--t-huge)",
    ),
    "the bignum size outside the bignum number": (
        "own.html",
        f"<style>.own p {{ font-size: {BIGNUM_SIZE}; }}</style>",
        f"own.html: .own p: {BIGNUM_SIZE}",
    ),
    "a bignum size with a pixel floor": (
        "bignum.html",
        "<style>.bignum-num { font-size: max(40px, calc(26 * var(--u))); }</style>",
        "bignum.html: .bignum-num: max(40px, calc(26 * var(--u)))",
    ),
    "a bignum size that reads the window": (
        "bignum.html",
        "<style>.bignum-num { font-size: min(26vw, calc(26 * var(--u))); }</style>",
        "bignum.html: .bignum-num: min(26vw, calc(26 * var(--u)))",
    ),
    "a size in the markup": (
        "own.html",
        '<p style="font-size: 3vw">x</p>',
        "own.html: style attribute: 3vw",
    ),
}


@pytest.mark.parametrize(("name", "text", "finding"), FAILING.values(), ids=FAILING)
def test_a_layout_with_a_font_size_of_its_own_fails_naming_it(
    name: str, text: str, finding: str
) -> None:
    assert font_size_findings(name, text) == [finding]


def test_a_second_slide_unit_or_another_window_read_fails() -> None:
    css = PAGE_CSS.read_text(encoding="utf-8")

    assert unit_findings(css + ":root {\n  --u: 1vw;\n}\n") == [
        "--u is defined 2 times",
        "reads the window: --u: 1vw;",
    ]
    assert unit_findings(css + ".slide {\n  height: 100vh;\n}\n") == [
        "reads the window: height: 100vh;"
    ]


def test_the_built_page_sets_every_role_from_the_slide_unit_with_no_maximum() -> None:
    example = (LAYOUTS_DIR / "cards" / "example.yaml").read_text(encoding="utf-8")
    code, files = build_text(example)
    assert code == 0
    page = files.writes[OUT]

    for name, role in TEXT_ROLES.items():
        assert page.count(f"--t-{name}:") == 1
        assert (
            f"--t-{name}: max({role.floor}px, calc({role.share:g} * var(--u)));" in page
        )
    # The title is 5.4% of the slide's width at any window of 640px or more.
    assert "--t-title: max(35px, calc(5.4 * var(--u)));" in page
    sizes = [_size(p, v.strip()) for p, v in FONT.findall(page)]
    assert sizes
    assert {s for s in sizes if not _bignum_size("bignum.html", ".bignum-num", s)} <= (
        ROLE_SIZES
    )


def built(layout: str) -> str:
    example = (LAYOUTS_DIR / layout / "example.yaml").read_text(encoding="utf-8")
    code, files = build_text(example)
    assert code == 0
    return files.writes[OUT]


def test_a_dense_slide_sets_its_title_as_a_heading_and_a_sparse_one_as_a_title() -> (
    None
):
    cards, stats = built("cards"), built("stats")

    assert '<header class="head head--heading">' in cards
    assert "head--title" not in cards
    assert '<header class="head head--title">' in stats
    assert 'head--heading"' not in stats
    for page in (cards, stats):
        assert ".head h2 { font-size: var(--t-title);" in page
        assert ".head--heading h2 { font-size: var(--t-heading); }" in page
    assert TEXT_ROLES["heading"].share == 3.5
    assert TEXT_ROLES["title"].share == 5.4
