"""What a layout draws on the page, built from a deck held in memory and checked on the built
HTML text (ADR-012):

- trend (#33, #94): lines over time as one SVG, a value per point of x, every x label, a value
  axis of round ticks with light grid lines, each line's name and last value at its end (a
  legend only when those do not fit), an optional dashed target and a marked event;
- bignum: the shown number takes at most half the slide's width, as large as fits up to 26
  units and shrinking with its length down to its size at the contract's ``fit``;
- hook (#33, #50): one row per variant — split's number, artifact's terminal with its default
  window name, full-bleed's thesis alone;
- canvas (#55, #95): text, shapes, placeholders and arrows placed by a percent box in list
  order, fill and stroke read as tokens, an empty placeholder labelled on an open slide only;
- execsummary (#51): the decider shown, the slide's common owner kept as metadata;
- the finish of agenda, cards, compare and tabs (#93): the agenda's rail and its lit and done
  parts, four cards two by two, compare rows as two boxes and one arrow with the right side
  lit, and the tabs as pills with the chosen one filled above a full-width panel;
- the plain elements a script can measure (#179): one marked title per titled slide, and the
  bullets, dashes, agenda numbers, agenda bar and checklist strokes, none drawn by CSS alone;
- the native parts (#180): every line, arrow, dot and mark a layout draws is a plain element or
  inline SVG hidden from a screen reader, never generated content.

The same layouts' PowerPoint drawings are in test_powerpoint*.py, their contract rules in
test_layout_rules.py, and the cases that build into a temporary folder in
test_layout_rendering_system.py."""

import functools
import html
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml
from building import (
    CANVAS_ARROW,
    CANVAS_BOX,
    OUT,
    build_at,
    build_text,
    changed,
    example,
    example_text,
    sections,
)
from test_layout_rendering_unit import FIT, rule, size_in_units
from test_status_marks import execsummary
from test_style_tokens import canvas_values

from src.deck.emphasis import plain
from src.deck.layouts import LAYOUTS_DIR, load_layouts
from src.files import FileSystem
from src.styles.contract import CONTRAST_PAIRS

pytestmark = pytest.mark.integration


# Trend: the line chart.

TREND_EXAMPLE = LAYOUTS_DIR / "trend" / "example.yaml"


def _trend(**fields: object) -> str:
    slide = {
        "pattern": "trend",
        "title": "Rising",
        "x": ["Jan", "Feb", "Mar"],
        "series": [{"name": "Users", "values": [10, 20, 40]}],
        **fields,
    }
    return _built({"meta": {"title": "T"}, "slides": [slide]})


def _built(deck: object) -> str:
    code, files = build_text(yaml.safe_dump(deck))
    assert code == 0
    return sections(files.writes[OUT])[0]


def _points(section: str) -> list[list[tuple[float, float]]]:
    lines = re.findall(r'<path class="trend-line[^"]*" d="([^"]*)"', section)
    pairs = [re.findall(r"([\d.]+),([\d.]+)", line) for line in lines]
    return [[(float(x), float(y)) for x, y in line] for line in pairs]


def _ticks(section: str) -> list[str]:
    return re.findall(r'<span class="trend-tick"[^>]*>([^<]*)</span>', section)


def _ends(section: str) -> list[tuple[str, str]]:
    return re.findall(r'<span class="trend-end( focal)?"[^>]*>([^<]*)</span>', section)


def test_a_line_has_one_point_per_x_from_the_left_edge_to_the_right() -> None:
    (line,) = _points(_trend())

    assert [x for x, _ in line] == [0.0, 500.0, 1000.0]
    ys = [y for _, y in line]
    assert ys == sorted(ys, reverse=True)  # rising values climb the chart


def test_the_scale_widens_to_round_ticks_the_axis_at_zero_unless_told_otherwise() -> (
    None
):
    zero = _trend(series=[{"name": "Users", "values": [10, 20, 45]}])
    fitted = _trend(series=[{"name": "Users", "values": [12, 20, 38]}], zero=False)

    # 0 to 45 widens to 0 · 20 · 40 · 60: the highest value no longer reaches the top.
    assert _ticks(zero) == ["0", "20", "40", "60"]
    assert _points(zero)[0][-1][1] == round(390 - 45 / 60 * 370, 1)
    assert _ticks(fitted) == ["10", "20", "30", "40"]
    assert _points(fitted)[0][0][1] == round(390 - 2 / 30 * 370, 1)


def test_the_example_shows_its_lowest_and_highest_tick_and_a_grid_line_each() -> None:
    section = _built(yaml.safe_load(TREND_EXAMPLE.read_text(encoding="utf-8")))

    ticks = _ticks(section)
    assert ticks == ["0.0%", "25.0%", "50.0%", "75.0%", "100.0%"]
    grid = re.findall(
        r'<line class="trend-grid" x1="0" x2="1000" y1="([\d.]+)"', section
    )
    assert grid == ["390.0", "297.5", "205.0", "112.5", "20.0"]
    # Each tick label sits on its grid line: top as a share of the 400-high viewBox.
    tops = re.findall(r'class="trend-tick" style="top: ([\d.]+)%"', section)
    assert tops == [f"{float(y) / 4:.1f}" for y in grid]


def test_tick_labels_use_the_prefix_and_decimals_of_the_slide() -> None:
    section = _trend(prefix="€", decimals=1)

    assert _ticks(section) == ["€0.0", "€10.0", "€20.0", "€30.0", "€40.0"]


def test_the_example_names_each_line_at_its_end_without_a_legend() -> None:
    section = _built(yaml.safe_load(TREND_EXAMPLE.read_text(encoding="utf-8")))

    assert _ends(section) == [
        (" focal", "Self-service requests · 72.5%"),
        ("", "Manual tickets · 27.5%"),
    ]
    assert '<p class="trend-legend">' not in section
    assert ">Target · 80.0%</span>" in section
    assert ">Portal live</span>" in section


def test_a_single_line_gets_its_end_label_and_no_legend() -> None:
    section = _trend()

    assert _ends(section) == [(" focal", "Users · 40")]
    assert '<p class="trend-legend">' not in section


def test_a_name_past_the_limit_brings_the_legend_back_without_end_labels() -> None:
    series = [
        {"name": "Ours", "values": [1, 2, 3], "focal": True},
        {"name": "Theirs, counted across every region", "values": [3, 2, 1]},
    ]
    section = _trend(series=series)

    assert _ends(section) == []
    assert '<p class="trend-legend">' in section
    assert '<span class="trend-key focal">' in section


def test_target_and_event_are_drawn_and_named_with_the_value() -> None:
    section = _trend(
        target={"value": 50, "label": "Goal"},
        suffix="%",
        event={"at": "Feb", "label": "Launch"},
    )

    assert 'class="trend-target"' in section
    assert ">Goal · 50%</span>" in section
    assert '<line class="trend-event" x1="500.0" x2="500.0"' in section
    assert 'style="left: 50.0%">Launch</span>' in section
    assert "<td>40%</td>" in section


def test_only_the_focal_line_is_drawn_in_the_accent_when_there_are_several() -> None:
    series = [
        {"name": "Ours", "values": [1, 2, 3], "focal": True},
        {"name": "Theirs", "values": [3, 2, 1]},
    ]
    section = _trend(series=series)

    assert section.count('class="trend-line focal"') == 1
    assert _ends(section) == [(" focal", "Ours · 3"), ("", "Theirs · 1")]


def test_every_x_label_is_shown() -> None:
    section = _trend()

    labels = "<span>Jan</span><span>Feb</span><span>Mar</span>"
    assert f'<p class="trend-x">{labels}</p>' in section


def test_decimals_set_the_places_of_every_value_shown() -> None:
    section = _trend(decimals=1, prefix="€", target={"value": 45})

    assert "<td>€40.0</td>" in section
    assert ">€45.0</span>" in section
    assert _ends(section) == [(" focal", "Users · €40.0")]


# Bignum: the big number sized to half the slide.


def number_of(deck_text: str) -> str:
    code, files = build_text(deck_text)
    assert code == 0
    (section,) = sections(files.writes[OUT])
    match = re.search(r'<p class="bignum-num" ([^>]*)>([^<]*)</p>', section)
    assert match is not None
    return match[0]


def test_a_one_character_number_is_26_units_with_no_role_step() -> None:
    shown = number_of(
        "meta: {title: T}\nslides:\n  - pattern: bignum\n    value: 3\n    label: L\n"
    )

    assert 'style="--chars: 1"' in shown
    assert "data-size" not in shown
    assert shown.endswith(">3</p>")
    assert size_in_units(1) == pytest.approx(26)


def test_the_default_slide_carries_its_length_and_shrinks_to_fit() -> None:
    shown = number_of("meta: {title: T}\nslides:\n  - use: metrics/one-big-number\n")

    assert 'style="--chars: 9"' in shown
    assert shown.endswith(">2.5 weeks</p>")
    assert size_in_units(len("2.5 weeks")) == pytest.approx(7.17, abs=0.01)


def test_a_number_at_the_contract_fit_still_fits_half_the_slide() -> None:
    shown = number_of(
        "meta: {title: T}\nslides:\n  - pattern: bignum\n"
        f"    value: {'1' * FIT}\n    label: L\n"
    )

    assert f'style="--chars: {FIT}"' in shown
    assert size_in_units(FIT) == pytest.approx(6.45, abs=0.01)
    assert FIT * 0.62 * size_in_units(FIT) <= 40 + 1e-9
    # The floor is the size at the fit, so no shown length the check allows is wider.
    assert f"/ {FIT * 0.62:g})" in rule(".bignum-num")
    assert size_in_units(FIT + 5) == pytest.approx(size_in_units(FIT))


# Hook: one row per variant, each holding the markup that sets it apart. The terminal is the
# partial the terminal layout draws too (src/layouts/_terminal.html).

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


def _hook(**fields: object) -> tuple[str, str]:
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
    section, _ = _hook(**fields)

    for markup in shown:
        assert markup in section, markup
    for markup in absent:
        assert markup not in section, markup


# Canvas: elements placed by hand. A shape's fill and stroke name a colour token whose
# contrast the style contract already checks for that role, so the sketch reads in every
# style.

CANVAS = (LAYOUTS_DIR / "canvas" / "canvas.html").read_text(encoding="utf-8")
LABELS = {"title": "Title", "subtitle": "Subtitle", "body": "Body", "quote": "Quote"}


def _canvas(*elements: dict[str, Any], status: str | None = None) -> str:
    """One canvas slide of ``elements``, built: its section."""
    slide: dict[str, Any] = {"pattern": "canvas", "elements": list(elements)}
    if status:
        slide["status"] = status
    code, files = build_text(
        yaml.safe_dump({"meta": {"title": "T"}, "slides": [slide]})
    )
    assert code == 0
    return sections(files.writes[OUT])[0]


def test_a_shape_reads_its_fill_and_stroke_as_the_tokens_of_those_names() -> None:
    section = _canvas(
        {
            "kind": "shape",
            "shape": "ellipse",
            "fill": "kind-2-fill",
            "stroke": "kind-2",
            **CANVAS_BOX,
        }
    )

    assert "canvas-shape--ellipse" in section
    assert (
        'style="left: 10%; top: 20%; width: 30%; height: 40%; z-index: 1; '
        'background: var(--kind-2-fill); border-color: var(--kind-2)"'
    ) in section


def test_elements_are_drawn_in_list_order_a_later_one_on_top() -> None:
    section = _canvas(
        *({"kind": "text", "text": f"Item {i}", **CANVAS_BOX} for i in range(1, 4))
    )

    found = re.findall(r"z-index: (\d+)\">Item (\d)<", section)
    assert found == [("1", "1"), ("2", "2"), ("3", "3")]


def test_a_placeholder_with_text_takes_its_role_s_type_size() -> None:
    section = _canvas(
        {"kind": "placeholder", "role": "quote", "text": "Said", **CANVAS_BOX}
    )

    assert 'class="canvas-el canvas-text canvas-role--quote"' in section
    assert ">Said</p>" in section


@pytest.mark.parametrize("status", ["draft", "review"])
def test_an_empty_placeholder_shows_its_role_s_label_on_an_open_slide(
    status: str,
) -> None:
    section = _canvas(
        *({"kind": "placeholder", "role": role, **CANVAS_BOX} for role in LABELS),
        status=status,
    )

    for i, label in enumerate(LABELS.values(), start=1):
        assert f'z-index: {i}">{label}</p>' in section


@pytest.mark.parametrize("status", [None, "final"])
def test_an_empty_placeholder_shows_nothing_on_a_closed_slide(
    status: str | None,
) -> None:
    section = _canvas(
        *({"kind": "placeholder", "role": role, **CANVAS_BOX} for role in LABELS),
        status=status,
    )

    assert "canvas-empty" not in section
    for label in LABELS.values():
        assert f">{label}</p>" not in section


def test_an_arrow_builds_as_a_line_in_the_muted_token_pointing_right_by_default() -> (
    None
):
    section = _canvas(CANVAS_ARROW)

    assert 'class="canvas-el canvas-arrow canvas-arrow--right"' in section
    assert "z-index: 1; color: var(--muted)" in section
    assert f'points="{HEADS["right"]}"' in section


# The head's three corners in its 8 by 8 box, the tip on the side it points to.
HEADS = {
    "right": "0 0 8 4 0 8",
    "left": "8 0 0 4 8 8",
    "down": "0 0 8 0 4 8",
    "up": "0 8 8 8 4 0",
}


@pytest.mark.parametrize("to", HEADS)
def test_an_arrow_is_a_line_and_a_head_pointing_its_way_in_its_stroke_token(
    to: str,
) -> None:
    section = _canvas({**CANVAS_ARROW, "to": to, "stroke": "accent"})

    (arrow,) = re.findall(r'<div class="canvas-el canvas-arrow .*?</div>', section)
    assert f"canvas-arrow--{to}" in arrow and "color: var(--accent)" in arrow
    assert arrow.count('class="canvas-line"') == 1
    assert arrow.count('class="canvas-head"') == 1
    assert arrow.count(f'<polygon points="{HEADS[to]}"/>') == 1
    assert re.search(r"\n\.canvas-line \{[^}]*background: currentColor;", CANVAS)
    assert re.search(r"\n\.canvas-head \{[^}]*fill: currentColor;", CANVAS)


@pytest.mark.parametrize("stroke", [None, "accent", "kind-2"])
def test_every_arrow_colour_is_a_stroke_token_paired_against_the_background(
    stroke: str | None,
) -> None:
    pairs = {(fg, bg) for fg, bg, _ in CONTRAST_PAIRS}
    for name in [*canvas_values("stroke"), "muted"]:
        assert (f"--{name}", "--bg") in pairs, name
    arrow = {**CANVAS_ARROW, **({"stroke": stroke} if stroke else {})}
    assert f"color: var(--{stroke or 'muted'})" in _canvas(arrow)


def test_a_shape_carries_its_label_inside_it_in_the_body_role_and_text_token() -> None:
    shape = {"kind": "shape", "fill": "card", "text": "Inside", **CANVAS_BOX}

    section = _canvas(shape)

    assert re.search(
        r'class="canvas-el canvas-shape[^>]*><p class="canvas-label">Inside</p></div>',
        section,
    )
    assert re.search(
        r"\.canvas-label \{[^}]*var\(--t-body\)[^}]*color: var\(--text\)", CANVAS
    )
    pairs = {(fg, bg) for fg, bg, _ in CONTRAST_PAIRS}
    for fill in canvas_values("fill"):
        assert ("--text", f"--{fill}") in pairs, fill


# Execsummary: who decides is shown; the common owner stays metadata.


def test_a_slide_with_the_common_owner_and_a_decider_shows_only_the_decider() -> None:
    slide = execsummary(owner="Avery Content", decider="The review board")

    section = _built({"meta": {"title": "T"}, "slides": [{**slide, "status": "final"}]})

    assert "The review board" in section
    assert "Avery Content" not in section


# The finish of agenda, cards, compare and tabs, restored from the 0.9.1 pack (#93).


def page_of(deck_text: str) -> str:
    """The one slide of a deck held in memory, built into the page."""
    code, files = build_text(deck_text)
    assert code == 0
    (section,) = sections(files.writes[Path("/decks/build/deck.html")])
    return section


def layout_css(name: str) -> str:
    text = (LAYOUTS_DIR / name / f"{name}.html").read_text(encoding="utf-8")
    return text.split("<style>")[1].split("</style>")[0]


def finish_rule(css: str, selector: str) -> str:
    """The declarations of the last CSS rule one of whose selectors ends with ``selector``:
    a layout writes a part's own rule after the rule it shares with another part."""
    found = [
        body
        for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)
        if any(s.strip().endswith(selector) for s in selectors.split(","))
    ]
    assert found, selector
    return found[-1]


AGENDA_BAR = '<span class="agenda-bar" aria-hidden="true">'


def test_the_agenda_has_a_rail_and_lights_the_current_part_dimming_those_before_it() -> (
    None
):
    page = page_of(example_text("agenda"))  # four points, current: 2
    parts = re.findall(r"<li [^>]*>", page)
    assert len(parts) == 4
    assert 'class="done"' in parts[0] and "aria-current" not in parts[0]
    assert 'class="now" aria-current="step"' in parts[1]
    assert all("class=" not in part for part in parts[2:])
    css = layout_css("agenda")
    assert "border-left: 2px solid var(--track);" in finish_rule(css, ".agenda-list")
    assert "color: var(--text);" in finish_rule(css, ".agenda-list li")
    assert "color: var(--muted);" in finish_rule(css, ".agenda-list li.done")
    assert "color: var(--accent-text);" in finish_rule(
        css, ".agenda-list li.now .agenda-number"
    )
    assert "color: var(--muted);" in finish_rule(css, ".agenda-list .agenda-number")
    assert page.count(AGENDA_BAR) == 1
    assert AGENDA_BAR in page.split("<li ")[2]
    assert "background: var(--accent);" in finish_rule(css, ".agenda-bar")


def test_an_agenda_without_current_lights_and_dims_nothing() -> None:
    deck = example_text("agenda").replace("    current: 2\n", "")

    assert "aria-current" not in page_of(deck)
    assert 'class="done"' not in page_of(deck)
    assert AGENDA_BAR not in page_of(deck)


def test_four_cards_stand_two_by_two_on_the_page() -> None:
    page = page_of(example_text("cards"))
    assert page.count('<article class="card"') == 4
    assert 'class="cards-grid cols-2"' in page


def test_each_compare_row_is_two_boxes_and_one_arrow_with_the_right_side_lit() -> None:
    page = page_of(example_text("compare"))
    rows = page.split("data-step")[1:]
    assert len(rows) == 2
    assert page.count('class="compare-arrow" aria-hidden="true"') == len(rows)
    for row in rows:
        row = row.split("</div>")[0]
        assert row.count("compare-arrow") == 1
        assert row.index("compare-left") < row.index("compare-arrow")
        assert row.index("compare-arrow") < row.index("compare-right")
    css = layout_css("compare")
    right = finish_rule(css, ".compare-right")
    assert "background: var(--accent-fill);" in right
    assert "border: 1px solid var(--accent);" in right
    assert "color: var(--text);" in right
    left = finish_rule(css, ".compare-left")
    assert "background: var(--card);" in left and "color: var(--muted);" in left
    assert "color: var(--accent);" in finish_rule(css, ".compare-arrow")


def test_the_tabs_are_pills_the_chosen_filled_and_the_panel_full_width() -> None:
    css = layout_css("tabs")
    assert "border-radius: 999px;" in finish_rule(css, ".tabs-label")
    assert "color: var(--muted);" in finish_rule(css, ".tabs-label")
    chosen = finish_rule(css, ".tabs-label:nth-child(5)")
    assert "background: var(--accent);" in chosen and "color: var(--bg);" in chosen
    assert "max-width" not in finish_rule(css, ".tabs-panel")


# The native parts (#180): what a layout draws beside its text stands in the page.


def _journey(picture: str) -> str:
    return _built(changed(example("journey"), "meta.journey.picture", picture))


@pytest.mark.parametrize(
    ("slide", "part", "count"),
    [
        (lambda: _example_slide("issuetree"), "issuetree-link", 5),
        (lambda: _example_slide("scr"), "scr-chevron", 2),
        (lambda: _journey("line"), "journey-rail", 1),
        (lambda: _journey("line"), "journey-dot", 3),
        (lambda: _journey("nested"), "journey-rail", 0),
        (lambda: _journey("nested"), "journey-dot", 0),
        (lambda: _example_slide("pipeline").split("<ol")[0], "pipeline-rail", 1),
        (lambda: _example_slide("timeline").split("<ol")[0], "timeline-rail", 1),
        (lambda: _example_slide("layers"), "layers-axis-line", 1),
        (
            lambda: _built(changed(example("layers"), "slides.0.axis.along", "rows")),
            "layers-axis-line",
            1,
        ),
        (lambda: _example_slide("checklist"), "checklist-check", 4),
    ],
    ids=[
        "issuetree: a connector from the root and to each branch",
        "scr: a chevron after every panel but the last",
        "journey, line: the rail",
        "journey, line: a dot per station",
        "journey, nested: no rail",
        "journey, nested: no dots",
        "pipeline: the rail before the list, outside the build steps",
        "timeline: the rail before the list, outside the build steps",
        "layers: the axis along the columns",
        "layers: the axis along the rows",
        "checklist: a check mark per check",
    ],
)
def test_a_layout_holds_each_line_and_mark_it_draws(
    slide: Callable[[], str], part: str, count: int
) -> None:
    drawn = re.findall(rf'<(?:span|svg) class="{part}"[^>]*>', slide())

    assert len(drawn) == count
    assert all('aria-hidden="true"' in mark for mark in drawn)


def test_no_layout_draws_with_generated_content_or_a_mask() -> None:
    css = {p.name: p.read_text(encoding="utf-8") for p in LAYOUTS_DIR.rglob("*.html")}

    assert [n for n, text in css.items() if re.search(r"[ {]content:", text)] == []
    assert [n for n, text in css.items() if re.search(r"mask(-image)?:", text)] == []


# Motion marks (#34, #92, ADR-005): what a slide carries for the page to move — numbers that
# count up (on a stage slide), entries in sequence, build steps in the deck's order, the
# entrances of the opening and closing slides, a terminal typed in turn — with the final state
# as the built text. The page's script that reads them is not tested (ADR-012).

MOTION = """\
meta:
  title: Moving pitch
{meta}slides:
  - pattern: stats
    title: What we measured
{profile}    stats:
      - {{value: 40, suffix: "%", label: faster builds}}
      - {{value: 2.5, prefix: "~", suffix: s, label: to build a deck}}
  - pattern: timeline
    title: How we got here
    events:
      - {{when: "2024", title: First draft}}
      - {{when: "2025", title: Prototype}}
      - {{when: "2026", title: Rebuild}}
"""
STAGE = "    profile: stage-keynote\n"
OPENERS = """\
meta:
  title: Opening numbers
slides:
  - {pattern: bignum, profile: stage-keynote, value: 3, decimals: 1, prefix: "~", suffix: x,
     label: faster to the first user}
  - {pattern: bignum, value: 2.5, label: weeks to ship}
  - pattern: profile
    profile: stage-keynote
    name: Alex Doe
    role: Engineer
    proof:
      - {value: 120, suffix: "+", label: services moved}
"""
ENTRANCES = """\
meta:
  title: Entrances
slides:
  - {pattern: cover, title: Opening}
  - {pattern: statement, text: One line.}
  - {pattern: quote, text: Their words.}
  - {pattern: closing, title: The last word}
  - {pattern: chapter, title: A part}
  - {pattern: stats, title: Numbers, stats: [{value: 1, label: one}]}
"""
STEPS = r"(?s)<li data-step>.*?<h3>(.*?)</h3>"
PIPELINE = r'(?s)<li class="pipeline-stage[^"]*" data-step>.*?<p class="pipeline-name">(.*?)</p>'
ENTRANCE = r'data-entrance="(\w+)"'
TYPED = r'class="term-line term-(cmd|out)" data-entrance="(\w+)" data-type="(\d)"'


@functools.cache
def _motion_page(deck_text: str) -> tuple[str, ...]:
    code, files = build_text(deck_text)
    assert code == 0
    return tuple(sections(files.writes[OUT]))


def _example_slide(name: str) -> str:
    (section,) = _motion_page(example_text(name))
    return section


@pytest.mark.parametrize(
    ("slide", "mark", "marks"),
    [
        (
            lambda: _motion_page(MOTION.format(meta="", profile=STAGE))[0],
            r'<p class="stat-num"[^>]*>[^<]*</p>',
            [
                '<p class="stat-num" data-count="40" data-suffix="%">40%</p>',
                '<p class="stat-num" data-count="2.5" data-prefix="~" data-suffix="s">~2.5s</p>',
            ],
        ),
        (
            lambda: _motion_page(MOTION.format(meta="", profile=STAGE))[0],
            r'class="stat" data-enter="(\d)"',
            ["0", "1"],
        ),
        (
            lambda: _motion_page(MOTION.format(meta="", profile="    profile: exec-brief\n"))[0],
            r'data-profile="([\w-]+)"',
            ["exec-brief"],
        ),
        (
            lambda: _motion_page(MOTION.format(meta="  " + STAGE.lstrip(), profile=""))[0],
            r'data-profile="([\w-]+)"',
            ["stage-keynote"],
        ),
        (
            lambda: _motion_page(MOTION.format(meta="", profile=""))[0],
            r'data-profile="([\w-]+)"|data-count="(40)"',
            [("", "40")],
        ),
        (
            lambda: _motion_page(OPENERS)[0],
            r'data-profile="([\w-]+)"|(<p class="bignum-num"[^>]*>[^<]*</p>)',
            [
                ("stage-keynote", ""),
                ("", ('<p class="bignum-num" style="--chars: 5" data-count="3.0" '
                 'data-prefix="~" data-suffix="x">~3.0x</p>')),
            ],
        ),
        (
            lambda: _motion_page(OPENERS)[1],
            r'data-profile="([\w-]+)"|(<p class="bignum-num"[^>]*>[^<]*</p>)',
            [("", '<p class="bignum-num" style="--chars: 3" data-count="2.5">2.5</p>')],
        ),
        (
            lambda: _motion_page(OPENERS)[2],
            r'<b data-count[^>]*>[^<]*</b>',
            ['<b data-count="120" data-suffix="+">120+</b>'],
        ),
        (
            lambda: _motion_page(MOTION.format(meta="", profile=STAGE))[1],
            STEPS,
            ["First draft", "Prototype", "Rebuild"],
        ),
        (
            lambda: _example_slide("pipeline"),
            PIPELINE,
            [stage["name"] for stage in example("pipeline")["slides"][0]["stages"]],
        ),
        (
            lambda: _example_slide("objections"),
            r"<[^>]* data-step>",
            ['<div class="objections-a" data-step>'] * 2,
        ),
        (lambda: _example_slide("options"), r"<[^>]* data-step>[^<]*", ['<em class="options-badge" data-step>Recommended']),
        (
            lambda: _example_slide("checklist"),
            r"<span data-meter-count>([^<]*)</span>|(<[^>]* data-step>)",
            [("4 of 4", "")] + [("", '<li class="checklist-item" data-step>')] * 4,
        ),
        (lambda: _motion_page(ENTRANCES)[0], ENTRANCE, ["blur"]),
        (lambda: _motion_page(ENTRANCES)[1], ENTRANCE, ["blur"]),
        (lambda: _motion_page(ENTRANCES)[2], ENTRANCE, ["zoom"]),
        (lambda: _motion_page(ENTRANCES)[3], ENTRANCE, ["blur"]),
        (lambda: _motion_page(ENTRANCES)[4], ENTRANCE, []),
        (lambda: _motion_page(ENTRANCES)[5], ENTRANCE, []),
        (
            lambda: _example_slide("terminal"),
            TYPED,
            [("cmd", "type", "0"), ("out", "after", "0"), ("cmd", "type", "1"),
             ("out", "after", "1"), ("cmd", "type", "2"), ("out", "after", "2")],
        ),
    ],
    ids=[
        "stats numbers count up showing their final value",
        "stats enter in sequence",
        "the slide's profile gates the count-up",
        "else the deck's profile",
        "no profile still counts the number",
        "a bignum on a stage slide",
        "a bignum without decimals or profile",
        "a profile's proof counts up",
        "timeline events are steps in deck order",
        "pipeline stages are steps in deck order",
        "objection answers are steps",
        "the recommended option's badge is the one step",
        "each check is a step and the meter is full as built",
        "the cover's title blurs in",
        "the statement blurs in",
        "the quote's mark zooms",
        "the closing's title blurs in",
        "a chapter has no entrance",
        "stats have no entrance",
        "a terminal types each command then shows its output",
    ],
)  # fmt: skip
def test_a_slide_carries_the_motion_marks_of_its_layout(
    slide: Any, mark: str, marks: list[Any]
) -> None:
    assert re.findall(mark, slide()) == marks


# Plain elements (#179): what a script that measures the page finds without knowing a layout.

# The field a layout shows as its title, where it is not `title`.
TITLE_FIELD = {
    "statement": "text",
    "quote": "text",
    "bignum": "label",
    "question": "question",
    "hook": "headline",
    "profile": "name",
    "decision": "ask",
}


def _marked(section: str) -> list[str]:
    """The plain text of every element marked as the slide's title."""
    found = re.findall(r"(?s)<(\w+)[^>]* data-slide-title[^>]*>(.*?)</\1>", section)
    assert len(found) == section.count("data-slide-title")
    return [html.unescape(re.sub(r"<[^>]+>", "", inner)) for _, inner in found]


@pytest.mark.parametrize("name", sorted(load_layouts(FileSystem())))
def test_every_layout_marks_its_title_once(name: str) -> None:
    deck = example(name)
    code, files = build_at(LAYOUTS_DIR / name / "example.yaml", deck)
    assert code == 0
    (section,) = sections(files.writes[OUT])
    (slide,) = deck["slides"]
    if name == "canvas":
        title = next(e["text"] for e in slide["elements"] if e.get("role") == "title")
    else:
        title = plain(slide[TITLE_FIELD.get(name, "title")])

    assert _marked(section) == [title]


def _title_box(text: str | None = None) -> dict[str, Any]:
    words = {"text": text} if text else {}
    return {"kind": "placeholder", "role": "title", **words, **CANVAS_BOX}


@pytest.mark.parametrize(
    ("section", "titles"),
    [
        (
            lambda: _built(
                {
                    "meta": {"title": "T"},
                    "slides": [{"pattern": "agenda", "points": ["One", "Two"]}],
                }
            ),
            [],
        ),
        (lambda: _trend(title="A *new* & **bold** line"), ["A new & bold line"]),
        (lambda: _canvas(_title_box(), status="draft"), []),
        (lambda: _canvas(_title_box(), _title_box("Held"), status="draft"), ["Held"]),
        (lambda: _canvas(_title_box("First"), _title_box("Second")), ["First"]),
        (lambda: _canvas({"kind": "text", "text": "Words", **CANVAS_BOX}), []),
    ],
    ids=[
        "a slide without a title",
        "an emphasised title",
        "a canvas title still empty",
        "a canvas title after an empty one",
        "two canvas titles",
        "a canvas without a title placeholder",
    ],
)
def test_only_a_title_that_holds_words_is_marked(
    section: Any, titles: list[str]
) -> None:
    assert _marked(section()) == titles


def _example_fields(name: str) -> dict[str, Any]:
    (slide,) = example(name)["slides"]
    return slide


@pytest.mark.parametrize(
    ("name", "element", "expected"),
    [
        (
            "split",
            r'<li><span class="split-bullet">•</span>([^<]*)</li>',
            lambda s: s["bullets"],
        ),
        (
            "brief",
            r'<li><span class="brief-bullet">•</span>([^<]*)</li>',
            lambda s: s["asks"],
        ),
        (
            "issuetree",
            r'<li><span class="issuetree-dash">– </span>([^<]*)</li>',
            lambda s: [leaf for b in s["branches"] for leaf in b.get("leaves", [])],
        ),
        (
            "agenda",
            r'<li [^>]*><span class="agenda-number">(\d\d)</span>',
            lambda s: [f"{n:02}" for n in range(1, len(s["points"]) + 1)],
        ),
        (
            "agenda",
            r'<li ([^>]*)>(?:(?!</li>).)*<span class="agenda-bar" aria-hidden="true"></span></li>',
            lambda s: [f'data-enter="{s["current"] - 1}" class="now" aria-current="step"'],
        ),
        (
            "checklist",
            (
                r'<span class="checklist-tick" aria-hidden="true"><svg class="checklist-check"[^>]*><path [^>]*/></svg></span>'
                r'<div><p class="checklist-text">([^<]*)</p>'
            ),
            lambda s: [check["text"] for check in s["checks"]],
        ),
    ],
    ids=[
        "a bullet per split point",
        "a bullet per ask of a brief",
        "a dash per leaf of an issue tree",
        "the agenda's numbers in order",
        "one bar, in the agenda's current part",
        "a stroke per check, in its hidden ring",
    ],
)  # fmt: skip
def test_bullets_numbers_and_ticks_are_elements(
    name: str, element: str, expected: Any
) -> None:
    section = _example_slide(name)

    assert [html.unescape(t) for t in re.findall(element, section)] == expected(
        _example_fields(name)
    )
    assert not re.search(
        r"counter|::marker|\bli\b[^{}]*::(before|after)|checklist-tick::",
        layout_css(name),
    )
