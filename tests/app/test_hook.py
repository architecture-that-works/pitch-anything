"""The hook layout (#33): the thesis alone, beside one tension number, or beside a terminal
that shows the thing running. The terminal is the partial the terminal layout draws too
(src/layouts/_terminal.html). Checked on the built HTML text (ADR-012)."""

import yaml
from building import OUT, build_text, sections


def _build(**fields: object) -> tuple[str, str]:
    slide = {"pattern": "hook", "headline": "Thesis", **fields}
    code, files = build_text(
        yaml.safe_dump({"meta": {"title": "T"}, "slides": [slide]})
    )
    assert code == 0
    page = files.writes[OUT]
    return sections(page)[0], page


def test_the_thesis_alone_takes_the_whole_slide() -> None:
    section, _ = _build()

    assert '<div class="hook">' in section
    assert "hook-aside" not in section


def test_a_terminal_beside_the_thesis_is_the_terminal_partial_with_its_css() -> None:
    lines = [{"cmd": "make demo"}, {"out": "ready"}]
    section, page = _build(artifact={"window": "live", "lines": lines})

    assert '<div class="hook hook-side">' in section
    assert '<span class="term-window">live</span>' in section
    assert '<span class="term-prompt">$</span> make demo</p>' in section
    assert '<p class="term-line term-out">ready</p>' in section
    assert page.count(".term {") == 1


def test_a_number_and_a_terminal_both_show() -> None:
    section, _ = _build(
        metric={"value": "9 s", "label": "to first result"},
        artifact={"lines": [{"cmd": "run"}]},
    )

    assert '<p class="hook-value">9 s</p>' in section
    assert '<span class="term-window">terminal</span>' in section
