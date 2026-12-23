"""The hook layout (#33, #50): the thesis with what its variant names beside or under it —
split (the default) one tension number, artifact a short terminal session, full-bleed the
thesis alone. The terminal is the partial the terminal layout draws too
(src/layouts/_terminal.html). One row per variant, each holding the markup that sets it apart;
the hook's contract rules are unit rows of ``RULES`` (tests/app/test_layout_rules.py). Checked
on the built HTML text (ADR-012)."""

import pytest
import yaml
from building import OUT, build_text, sections

pytestmark = pytest.mark.integration

METRIC = {"value": "9 s", "label": "to first result", "compare": "was 4 min"}
ARTIFACT = {"window": "live", "lines": [{"cmd": "make demo"}, {"out": "ready"}]}
# Per variant: the slide's fields, the markup its section holds and the markup it does not.
VARIANTS: dict[str, tuple[dict[str, object], list[str], list[str]]] = {
    "split": (
        {"metric": METRIC, "artifact": ARTIFACT},
        ['<div class="hook hook-split hook-side">', '<p class="hook-value">9 s</p>'],
        ["term-body"],
    ),
    "artifact": (
        {"variant": "artifact", "artifact": {"lines": [{"cmd": "run"}]}},
        [
            '<div class="hook hook-artifact">',
            '<span class="term-window">terminal</span>',
        ],
        ["hook-metric"],
    ),
    "full-bleed": (
        {"variant": "full-bleed", "metric": METRIC, "artifact": ARTIFACT},
        ['<div class="hook hook-full-bleed">'],
        ["hook-metric", "term-body"],
    ),
}


def _build(**fields: object) -> tuple[str, str]:
    slide = {"pattern": "hook", "headline": "Thesis", **fields}
    code, files = build_text(
        yaml.safe_dump({"meta": {"title": "T"}, "slides": [slide]})
    )
    assert code == 0
    page = files.writes[OUT]
    return sections(page)[0], page


@pytest.mark.parametrize(("fields", "shown", "absent"), VARIANTS.values(), ids=VARIANTS)
def test_each_hook_variant_draws_the_markup_that_sets_it_apart(
    fields: dict[str, object], shown: list[str], absent: list[str]
) -> None:
    section, _ = _build(**fields)

    for markup in shown:
        assert markup in section, markup
    for markup in absent:
        assert markup not in section, markup
