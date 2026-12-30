"""Focus decided without a build: the cycle ring lit in the accent, the lit arc turned by a
checked step without a script, and every pair the focus draws passing contrast in each
built-in style."""

import re

import pytest
from test_focus import CYCLE

from src.files import FileSystem
from src.styles.contract import CONTRAST_PAIRS
from src.styles.contrast import check_contrast
from src.styles.registry import load_styles

pytestmark = pytest.mark.unit


def test_the_cycle_ring_is_the_track_with_the_focus_arc_lit_in_the_accent() -> None:
    assert '<circle class="cycle-track"' in CYCLE and '<path class="cycle-arc"' in CYCLE
    assert re.search(
        r"\.cycle-track \{ stroke: var\(--track\); stroke-width: 2px; \}", CYCLE
    )
    assert re.search(
        r"\.cycle-arc \{ stroke: var\(--accent\); stroke-width: 4px; ", CYCLE
    )
    assert "gradient" not in CYCLE


@pytest.mark.parametrize("step", range(2, 7))
def test_checking_a_step_turns_the_lit_arc_to_it_without_a_script(step: int) -> None:
    rule = (
        rf"\.cycle-radio:nth-of-type\({step}\):checked ~ \.cycle-stage "
        rf"\.cycle-arc \{{ transform: rotate\(calc\({step - 1}turn / var\(--n\)\)\); \}}"
    )

    assert re.search(rule, CYCLE)


# Every foreground and surface the focus draws: the lit dot's number, the lit and dimmed
# names and numbers, the lit arc and the canvas's default arrow.
DRAWN = [
    ("--bg", "--accent"),
    ("--text", "--bg"),
    ("--muted", "--bg"),
    ("--accent", "--bg"),
]


@pytest.mark.parametrize("pair", DRAWN, ids="-on-".join)
def test_every_pair_the_focus_draws_is_a_contrast_pair(pair: tuple[str, str]) -> None:
    assert pair in {(fg, bg) for fg, bg, _ in CONTRAST_PAIRS}


@pytest.mark.parametrize("style", sorted(load_styles(FileSystem()).styles))
def test_every_built_in_style_passes_the_contrast_of_the_pairs_drawn(
    style: str,
) -> None:
    failures = check_contrast(load_styles(FileSystem()).get(style))

    assert [(f.fg, f.bg) for f in failures if (f.fg, f.bg) in DRAWN] == []
