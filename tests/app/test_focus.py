"""The step in focus on the cycle and the pipeline (#95): an optional ``focus`` (1-based, 1 when
left out, checked by the ``within:`` rule) marks exactly one part. The cycle sets its heading
and the open step's detail in one half and the ring in the other, the focus step's arc lit in
the accent over the track ring; a click moves the arc with the detail, without a script. The
pipeline lights the focus stage (a dot filled with the accent, its number in the paper colour,
its name in the text colour) and dims the others in the muted token, still one build step per
stage. Every pair drawn is a contract contrast pair that passes in every built-in style.
Checked on the built HTML text (ADR-012)."""

import re
import shutil
from pathlib import Path
from typing import Any

import pytest
from building import build_deck, example, sections

from src.deck.layouts import LAYOUTS_DIR
from src.deck.library import LIBRARY_DIR

pytestmark = pytest.mark.system

CYCLE = (LAYOUTS_DIR / "cycle" / "cycle.html").read_text(encoding="utf-8")
PIPELINE = (LAYOUTS_DIR / "pipeline" / "pipeline.html").read_text(encoding="utf-8")
# Each layout and the list its focus counts in.
PARTS = {"cycle": "nodes", "pipeline": "stages"}
# A layout's or entry's own text files; anything else beside them is a file a slide names.
TEXT_SUFFIXES = {".html", ".yaml", ".py"}


def build(tmp_path: Path, deck: dict[str, Any]) -> tuple[int, str]:
    # The files the examples name (a poster) sit beside the deck, as in the layout's folder,
    # and the files the library's entries name, as beside the default deck.
    for file in LAYOUTS_DIR.glob("*/*"):
        if file.is_file() and file.suffix not in TEXT_SUFFIXES:
            shutil.copy(file, tmp_path / file.name)
    for file in LIBRARY_DIR.glob("*/*"):
        if file.is_file() and file.suffix not in TEXT_SUFFIXES:
            (tmp_path / file.parent.name).mkdir(exist_ok=True)
            shutil.copy(file, tmp_path / file.parent.name / file.name)
    return build_deck(tmp_path, deck)


def _slide(name: str, **changes: Any) -> dict[str, Any]:
    """The example slide of layout ``name`` with ``changes``; a ``None`` drops the key."""
    slide = {**example(name)["slides"][0], **changes}
    return {k: v for k, v in slide.items() if v is not None}


def _section(name: str, tmp_path: Path, **changes: Any) -> str:
    deck = {**example(name), "slides": [_slide(name, **changes)]}
    code, page = build(tmp_path, deck)
    assert code == 0
    return sections(page)[0]


def _focused(name: str, section: str) -> list[int]:
    """The 1-based positions of the parts lit on a built slide."""
    if name == "cycle":
        radios = re.findall(r'<input type="radio"[^>]*>', section)
        return [i for i, r in enumerate(radios, 1) if r.endswith(" checked>")]
    stages = re.findall(r'<li class="(pipeline-stage[^"]*)"', section)
    return [i for i, c in enumerate(stages, 1) if "pipeline-stage--focus" in c]


@pytest.mark.parametrize("name", sorted(PARTS))
def test_the_example_marks_exactly_one_part_in_focus_at_its_focus(
    name: str, tmp_path: Path
) -> None:
    focus = example(name)["slides"][0]["focus"]

    assert _focused(name, _section(name, tmp_path)) == [focus]


@pytest.mark.parametrize("name", sorted(PARTS))
def test_without_a_focus_the_first_part_is_in_focus(name: str, tmp_path: Path) -> None:
    assert _focused(name, _section(name, tmp_path, focus=None)) == [1]


@pytest.mark.parametrize("name", sorted(PARTS))
@pytest.mark.parametrize("beyond", [0, 1])
def test_a_focus_outside_the_parts_is_an_out_of_range_finding(
    name: str, beyond: int, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    parts = PARTS[name]
    count = len(_slide(name)[parts])
    focus = 0 if beyond == 0 else count + 1
    deck = {**example(name), "slides": [_slide(name, focus=focus)]}

    code, _ = build(tmp_path, deck)

    assert code == 1
    assert (
        f"'focus' must be a position in '{parts}', 1 to {count}"
        in capsys.readouterr().err
    )


def test_the_cycle_sets_its_text_in_one_half_and_the_ring_in_the_other(
    tmp_path: Path,
) -> None:
    section = _section("cycle", tmp_path)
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


def test_the_pipeline_lights_the_focus_stage_and_dims_the_others(
    tmp_path: Path,
) -> None:
    section = _section("pipeline", tmp_path)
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
