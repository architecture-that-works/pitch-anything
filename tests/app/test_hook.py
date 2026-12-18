"""The hook layout (#33, #50): the thesis with what its variant names beside or under it —
split (the default) one tension number, artifact a short terminal session, full-bleed the
thesis alone. The terminal is the partial the terminal layout draws too
(src/layouts/_terminal.html). Checked on the built HTML text (ADR-012)."""

import pytest
import yaml
from building import OUT, build_text, sections

METRIC = {"value": "9 s", "label": "to first result", "compare": "was 4 min"}
ARTIFACT = {"window": "live", "lines": [{"cmd": "make demo"}, {"out": "ready"}]}


def _build(**fields: object) -> tuple[str, str]:
    slide = {"pattern": "hook", "headline": "Thesis", **fields}
    code, files = build_text(
        yaml.safe_dump({"meta": {"title": "T"}, "slides": [slide]})
    )
    assert code == 0
    page = files.writes[OUT]
    return sections(page)[0], page


def test_a_hook_without_a_variant_is_split_and_shows_its_number_beside_the_thesis() -> (
    None
):
    section, _ = _build(metric=METRIC, artifact=ARTIFACT)

    assert '<div class="hook hook-split hook-side">' in section
    assert '<p class="hook-value">9 s</p>' in section
    assert '<p class="hook-label">to first result</p>' in section
    assert '<p class="hook-compare">was 4 min</p>' in section
    assert "term-body" not in section


def test_a_split_hook_without_a_number_lets_the_thesis_take_the_whole_slide() -> None:
    section, _ = _build(variant="split")

    assert '<div class="hook hook-split">' in section
    assert "hook-metric" not in section


def test_an_artifact_hook_shows_the_terminal_partial_under_the_thesis_with_its_css() -> (
    None
):
    section, page = _build(variant="artifact", metric=METRIC, artifact=ARTIFACT)

    assert '<div class="hook hook-artifact">' in section
    assert '<span class="term-window">live</span>' in section
    assert '<span class="term-prompt">$</span> make demo</p>' in section
    assert (
        '<p class="term-line term-out" data-entrance="after" data-type="0">ready</p>'
    ) in section
    assert "hook-metric" not in section
    assert page.count(".term {") == 1


def test_a_terminal_without_a_window_name_is_called_terminal() -> None:
    section, _ = _build(variant="artifact", artifact={"lines": [{"cmd": "run"}]})

    assert '<span class="term-window">terminal</span>' in section


@pytest.mark.parametrize("variant", ["full-bleed", "split", "artifact"])
def test_terminal_text_is_escaped_not_drawn_as_markup(variant: str) -> None:
    lines = [{"cmd": "<b>x</b>"}]
    section, _ = _build(variant=variant, artifact={"lines": lines})

    assert "<b>x</b>" not in section


def test_a_full_bleed_hook_is_the_thesis_alone() -> None:
    section, _ = _build(variant="full-bleed", metric=METRIC, artifact=ARTIFACT)

    assert '<div class="hook hook-full-bleed">' in section
    assert "hook-metric" not in section
    assert "term-body" not in section
    assert '<span class="mark' not in section
