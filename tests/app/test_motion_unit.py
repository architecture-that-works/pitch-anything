"""Motion read from the committed layouts and page stylesheet (ADR-005): which first layouts
declare build steps and entries in sequence, and the timing names defined once and read by
every animation. The marks a built slide carries are rows of test_layout_rendering.py; no test
reads or runs the page's script (ADR-012)."""

import re

import pytest
from test_layouts import FIRST_LAYOUTS

from src.deck.layouts import LAYOUTS_DIR

pytestmark = pytest.mark.unit

PAGE_CSS = LAYOUTS_DIR.parent / "html" / "deck.css"


LAYOUT_FILES = sorted(LAYOUTS_DIR.glob("**/*.html"), key=lambda p: p.name)

# The layouts the first talks were written with: which of them move is pinned below. A later
# layout declares its own motion in its own folder.
FIRST_FILES = [p for p in LAYOUT_FILES if p.stem in FIRST_LAYOUTS]


def motion_names() -> set[str]:
    root = re.search(r":root \{([^}]*)\}", PAGE_CSS.read_text(encoding="utf-8"))
    assert root is not None
    return set(re.findall(r"(--motion-[\w-]+):", root.group(1)))


def test_of_the_first_layouts_only_timeline_and_compare_declare_build_steps() -> None:
    stepped = [p.stem for p in FIRST_FILES if "data-step" in p.read_text("utf-8")]

    assert stepped == ["compare", "timeline"]


def test_of_the_first_layouts_only_stats_agenda_and_cards_enter_in_sequence() -> None:
    sequenced = [p.stem for p in FIRST_FILES if "data-enter" in p.read_text("utf-8")]

    assert sequenced == ["agenda", "cards", "stats"]


def test_each_entrance_kind_is_defined_once_in_the_page_sheet_from_the_timing_names() -> (
    None
):
    css = PAGE_CSS.read_text(encoding="utf-8")

    for kind, frames in (
        ("blur", "deck-blur"),
        ("zoom", "deck-zoom"),
        ("type", "deck-type"),
        ("after", "deck-enter"),
    ):
        assert css.count(f'[data-entrance="{kind}"]') == 1, kind
        rule = re.search(rf'\[data-entrance="{kind}"\] \{{([^}}]*)\}}', css)
        assert rule is not None
        assert f"animation: {frames} var(--motion-" in rule[1]
    for frames in ("deck-blur", "deck-zoom", "deck-type"):
        assert css.count(f"@keyframes {frames} ") == 1
    # The final state of each kind is the element's own style: its rule only animates.
    for rule in re.findall(r'\[data-entrance="\w+"\] \{([^}]*)\}', css):
        assert re.findall(r"^\s*([\w-]+):", rule, re.MULTILINE) in (
            ["animation"],
            ["animation", "animation-delay"],
        ), rule


def test_every_timing_name_is_defined_once_in_the_page_sheet() -> None:
    names = motion_names()
    css = PAGE_CSS.read_text(encoding="utf-8")

    assert names == {
        "--motion-enter",
        "--motion-stagger",
        "--motion-stagger-max",
        "--motion-step",
        "--motion-count",
        "--motion-ease",
        "--motion-blur",
        "--motion-zoom",
        "--motion-type",
        "--motion-type-gap",
        "--motion-type-ease",
    }
    for name in names:
        assert css.count(f"{name}:") == 1
        for layout in LAYOUT_FILES:
            assert f"{name}:" not in layout.read_text(encoding="utf-8")


def test_every_page_animation_and_transition_reads_the_timing_names() -> None:
    css = PAGE_CSS.read_text(encoding="utf-8")
    rules = re.findall(r"(?:animation|transition)(?:-delay)?: ([^;]+);", css)

    assert rules
    for value in rules:
        if value.startswith("none"):
            continue
        assert "var(--motion-" in value, value
        assert (
            re.search(r"\d(?:ms|s)\b|cubic-bezier|(?<![\w-])ease\b", value) is None
        ), value


def test_no_layout_sets_its_own_duration_easing_or_effect() -> None:
    motion = re.compile(
        r"\b(?:animation|transition)[\w-]*\s*:|@keyframes|cubic-bezier|\d(?:ms|s)\b"
    )
    for layout in LAYOUT_FILES:
        css = layout.read_text(encoding="utf-8").split("<style>")[-1]
        assert motion.search(css) is None, layout.name


def test_every_page_animation_and_transition_is_off_while_a_slide_address_opens() -> (
    None
):
    css = PAGE_CSS.read_text(encoding="utf-8")
    final = css[css.index("@media (prefers-reduced-motion: reduce), print") :]
    outside = re.sub(r"/\*.*?\*/", "", css.replace(final, ""), flags=re.DOTALL)
    scope = ":root:not([data-opening]) "
    rules = re.findall(r"([^{}]+)\{([^{}]*)\}", outside)

    moving = [
        sel.strip()
        for sel, body in rules
        if re.search(r"(?:animation|transition)(?:-delay)?: (?!none)", body)
    ]
    assert moving
    for selector in moving:
        assert all(part.strip().startswith(scope) for part in selector.split(",")), (
            selector
        )
    assert css.count("animation: none !important") == 1
    assert css.count("opacity: 1 !important") == 1
