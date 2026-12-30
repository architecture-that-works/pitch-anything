"""The step in focus on the cycle and the pipeline (#95): an optional ``focus`` (1-based, 1 when
left out, checked by the ``within:`` rule) marks exactly one part. The cycle sets its heading
and the open step's detail in one half and the ring in the other, the focus step's arc lit in
the accent over the track ring; a click moves the arc with the detail, without a script. The
pipeline lights the focus stage (a dot filled with the accent, its number in the paper colour,
its name in the text colour) and dims the others in the muted token, still one build step per
stage. Built in memory and checked on the HTML text (ADR-012); the contrast of what the focus
draws is in ``test_focus_unit.py``."""

import functools
import math
import re
from typing import Any

import pytest
import yaml
from building import OUT, build_text, changed, example, sections

from src.deck.layouts import LAYOUTS_DIR

pytestmark = pytest.mark.integration

CYCLE = (LAYOUTS_DIR / "cycle" / "cycle.html").read_text(encoding="utf-8")
PIPELINE = (LAYOUTS_DIR / "pipeline" / "pipeline.html").read_text(encoding="utf-8")
# Each layout and the list its focus counts in.
PARTS = {"cycle": "nodes", "pipeline": "stages"}
KEEP = "as in the example"


def _slide(name: str, focus: Any = KEEP) -> dict[str, Any]:
    """The example slide of layout ``name``, its focus set; ``None`` leaves it out."""
    slide = dict(example(name)["slides"][0])
    if focus is None:
        del slide["focus"]
    elif focus != KEEP:
        slide["focus"] = focus
    return slide


def _build(name: str, focus: Any = KEEP) -> tuple[int, str]:
    deck = {**example(name), "slides": [_slide(name, focus)]}
    code, files = build_text(yaml.safe_dump(deck, sort_keys=False))
    return code, files.writes.get(OUT, "")


@functools.cache
def _section(name: str) -> str:
    """The built slide of layout ``name``'s example."""
    code, page = _build(name)
    assert code == 0
    return sections(page)[0]


def _focused(name: str, section: str) -> list[int]:
    """The 1-based positions of the parts lit on a built slide."""
    if name == "cycle":
        radios = re.findall(r'<input type="radio"[^>]*>', section)
        return [i for i, r in enumerate(radios, 1) if r.endswith(" checked>")]
    stages = re.findall(r'<li class="(pipeline-stage[^"]*)"', section)
    return [i for i, c in enumerate(stages, 1) if "pipeline-stage--focus" in c]


def _count(name: str) -> int:
    return len(_slide(name)[PARTS[name]])


# Each layout and focus, and the parts lit, or the build refused with an out-of-range finding.
FOCUS = [
    pytest.param(name, focus, lit, id=f"{name}: {label}")
    for name in sorted(PARTS)
    for label, focus, lit in [
        ("the example's focus", KEEP, [example(name)["slides"][0]["focus"]]),
        ("no focus is the first part", None, [1]),
        ("0 is out of range", 0, None),
        ("one past the last is out of range", _count(name) + 1, None),
    ]
]


@pytest.mark.parametrize(("name", "focus", "lit"), FOCUS)
def test_exactly_one_part_is_in_focus_or_the_focus_is_an_out_of_range_finding(
    name: str, focus: Any, lit: list[int] | None, capsys: pytest.CaptureFixture[str]
) -> None:
    if focus == KEEP:
        assert _focused(name, _section(name)) == lit
        return
    code, page = _build(name, focus)

    if lit is not None:
        assert code == 0 and _focused(name, sections(page)[0]) == lit
        return
    assert code == 1
    message = f"'focus' must be a position in '{PARTS[name]}', 1 to {_count(name)}"
    assert message in capsys.readouterr().err


def test_the_cycle_sets_its_text_in_one_half_and_the_ring_in_the_other() -> None:
    section = _section("cycle")
    nodes = _slide("cycle")["nodes"]

    text, ring = (
        section.index('class="cycle-text"'),
        section.index('class="cycle-stage"'),
    )
    assert text < section.index("<h2") < section.index('class="cycle-details"') < ring
    for node in nodes:
        assert f'<p class="cycle-body">{node["detail"]}</p>' in section
    assert f'style="--n: {len(nodes)}"' in section
    for column in ("cycle-text", "cycle-stage"):
        assert re.search(rf"\.{column} \{{ flex: 1 1 0;", CYCLE), column


@pytest.mark.parametrize("count", [3, 4, 5, 6])
def test_the_arc_runs_from_the_top_of_the_ring_one_step_clockwise(count: int) -> None:
    nodes = [{"name": f"Step {i}", "detail": "One line."} for i in range(count)]
    deck = changed(example("cycle"), "slides.0.nodes", nodes)
    code, files = build_text(yaml.safe_dump(changed(deck, "slides.0.focus", 1)))
    assert code == 0

    (path,) = re.findall(
        r'<path class="cycle-arc" d="([^"]*)"', sections(files.writes[OUT])[0]
    )

    x, y, rx, ry, *flags, end_x, end_y = map(float, re.findall(r"[\d.]+", path))
    assert (x, y) == (50, pytest.approx(50 - rx)) and rx == ry
    assert flags == [0, 0, 1]  # upright, the short way round, clockwise
    turn = 2 * math.pi / count
    assert end_x == pytest.approx(50 + rx * math.sin(turn), abs=0.001)
    assert end_y == pytest.approx(50 - rx * math.cos(turn), abs=0.001)


def test_the_pipeline_lights_the_focus_stage_and_dims_the_others() -> None:
    section = _section("pipeline")
    stages = _slide("pipeline")["stages"]

    assert section.count("data-step") == len(stages)
    assert section.count("pipeline-stage--focus") == 1
    lit_dot = r"\.pipeline-stage--focus \.pipeline-dot \{ background: var\(--accent\); "
    lit_dot += r"border-color: var\(--accent\); color: var\(--bg\); \}"
    assert re.search(lit_dot, PIPELINE)
    assert re.search(
        r"\.pipeline-stage--focus \.pipeline-name \{ color: var\(--text\); \}", PIPELINE
    )
    dot = re.search(r"\.pipeline-dot \{([^}]*)\}", PIPELINE)
    name = re.search(r"\.pipeline-name \{([^}]*)\}", PIPELINE)
    assert dot and "border: 2px solid var(--muted)" in dot.group(1)
    assert "color: var(--muted)" in dot.group(1)
    assert name and "color: var(--muted)" in name.group(1)
