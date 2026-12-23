"""The rules of every layout's contract, checked without a build (ADR-006): a change to the
layout's example slide, held in memory, is run through the strict deck check
(src/deck/check.py, ``check_deck``), which reports one finding naming the slide, the layout
and the field. Each example passes the check as it is written, and a slide naming no known
layout is one finding listing them all. A layout's rendering is tested in
test_layout_rendering*.py, its folder, tokens and word counts in test_layouts_unit.py."""

from typing import Any

import pytest
from building import CANVAS_ARROW, changed, example

from src.deck.check import check_deck
from src.deck.layouts import load_layouts, models
from src.files import FileSystem

pytestmark = pytest.mark.unit

LAYOUTS = models(load_layouts(FileSystem()))
KNOWN = sorted(LAYOUTS)
EXAMPLES = {name: example(name) for name in KNOWN}
POINT = {"label": "A point", "line": "Watch it."}
# Per layout, the changes to its example slide that its contract refuses: the path changed
# (``cards.1.tag``, positions from 0; ``meta.<key>`` changes the deck's meta), the value put
# there (``None``: the field is left out), the one message the check then reports and the
# field that finding names. A class is one rule of one layout.
RULES: dict[str, dict[str, tuple[str, Any, str, str]]] = {
    "agenda": {
        "too few items": (
            "points",
            ["Only one"],
            "'points' must have 2 to 6 items",
            "points",
        ),
        "integer as text": ("current", "two", "'current' must be integer", "current"),
    },
    "bignum": {
        "missing value": ("value", None, "'value' is required", "value"),
        "missing label": ("label", None, "'label' is required", "label"),
        "value as text": ("value", "three", "'value' must be number", "value"),
        "negative decimals": (
            "decimals",
            -1,
            "'decimals' must be at least 0",
            "decimals",
        ),
    },
    "bricks": {
        "missing title": ("title", None, "'title' is required", "title"),
        "missing list": ("bricks", None, "'bricks' is required", "bricks"),
        "missing ring": (
            "bricks.0.ring",
            None,
            "'bricks[1].ring' is required",
            "bricks[1].ring",
        ),
        "a link": (
            "bricks.0.link",
            "https://example.org",
            "unknown key 'link' in 'bricks[1]'",
            "bricks[1]",
        ),
        "over its budget": (
            "bricks.0.use",
            " ".join(["word"] * 100),
            "168 words; the budget is 120",
            "slide",
        ),
        "unknown ring": (
            "bricks.0.ring",
            "maybe",
            "'bricks[1].ring' must be one of adopt, trial, assess, hold",
            "bricks[1].ring",
        ),
    },
    "brief": {
        "too many asks": (
            "asks",
            ["a", "b", "c", "d", "e"],
            "'asks' must have 1 to 4 items",
            "asks",
        ),
        "due as a list": ("due", ["soon"], "'due' must be string", "due"),
    },
    "canvas": {
        "missing elements": ("elements", None, "'elements' is required", "elements"),
        "a box past the slide": (
            "elements.0.w",
            101,
            "'elements[1].w' must be at most 100",
            "elements[1].w",
        ),
        "an arrow without its width": (
            "elements.0",
            {k: v for k, v in CANVAS_ARROW.items() if k != "w"},
            "'elements[1].w' is required",
            "elements[1].w",
        ),
        "a fill that is no token": (
            "elements.1.fill",
            "red",
            (
                "'elements[2].fill' must be one of bg, surface, card, inset, "
                "kind-1-fill, kind-2-fill, kind-3-fill, kind-4-fill"
            ),
            "elements[2].fill",
        ),
        "a connector shape": (
            "elements.1.shape",
            "arrow",
            "'elements[2].shape' must be one of rect, round, ellipse",
            "elements[2].shape",
        ),
    },
    "cards": {
        "unknown record key": (
            "cards.1.colour",
            "red",
            "unknown key 'colour' in 'cards[2]'",
            "cards[2]",
        ),
    },
    "chapter": {
        "missing title": ("title", None, "'title' is required", "title"),
    },
    "checklist": {
        "missing title": ("title", None, "'title' is required", "title"),
        "missing list": ("checks", None, "'checks' is required", "checks"),
        "a label of its own": (
            "meter_label",
            "Done",
            "unknown field 'meter_label'",
            "meter_label",
        ),
    },
    # The guard of an unsafe link: a script scheme and an upper-case one are both refused.
    "closing": {
        "script link": (
            "links.0.url",
            "javascript:alert(1)",
            "'links[1].url' must be a link starting with http://, https://, mailto: or #",
            "links[1].url",
        ),
        "upper-case scheme": (
            "links.0.url",
            "HTTPS://example.org",
            "'links[1].url' must be a link starting with http://, https://, mailto: or #",
            "links[1].url",
        ),
    },
    "compare": {
        "missing list": ("rows", None, "'rows' is required", "rows"),
    },
    "cover": {
        "missing title": ("title", None, "'title' is required", "title"),
    },
    "cycle": {
        "missing title": ("title", None, "'title' is required", "title"),
        "missing list": ("nodes", None, "'nodes' is required", "nodes"),
        "missing node detail": (
            "nodes.0.detail",
            "",
            "'nodes[1].detail' is required",
            "nodes[1].detail",
        ),
    },
    "decision": {
        "missing ask": ("ask", None, "'ask' is required", "ask"),
        "one option": (
            "options",
            [{"name": "Only"}],
            "'options' must have 2 to 3 items",
            "options",
        ),
    },
    "demo": {
        "no poster": ("poster", None, "'poster' is required", "poster"),
        "fifth point": (
            "points",
            [POINT] * 5,
            "'points' must have at most 4 items",
            "points",
        ),
        "unknown point key": (
            "points.0.when",
            "0:10",
            "unknown key 'when' in 'points[1]'",
            "points[1]",
        ),
    },
    "execsummary": {
        "missing title": ("title", None, "'title' is required", "title"),
        "missing ask": ("ask", None, "'ask' is required", "ask"),
        "the common owner as the decider": (
            "decider",
            ["The board"],
            "'decider' must be string",
            "decider",
        ),
        "over its budget": (
            "situation",
            " ".join(["word"] * 90),
            "159 words; the budget is 90",
            "slide",
        ),
    },
    "hook": {
        "missing headline": (
            "headline",
            None,
            "'headline' is required",
            "headline",
        ),
        "unknown variant": (
            "variant",
            "poster",
            "'variant' must be one of full-bleed, split, artifact",
            "variant",
        ),
        "an image": ("image", "hero.png", "unknown field 'image'", "image"),
        "a line both command and output": (
            "artifact",
            {"lines": [{"cmd": "make", "out": "done"}]},
            "'artifact.lines[1]' must hold exactly one of cmd, out",
            "artifact.lines[1]",
        ),
    },
    "issuetree": {
        "missing root": ("root", None, "'root' is required", "root"),
        "one branch": (
            "branches",
            [{"name": "Only"}],
            "'branches' must have 2 to 4 items",
            "branches",
        ),
    },
    # The journey's slide fields are all optional; what it needs is the stations in meta.
    "journey": {
        "missing stations": (
            "meta.journey",
            None,
            "the 'journey' layout needs 'journey' in meta",
            "pattern",
        ),
    },
    "layers": {
        "sixth row": (
            "rows",
            [{"label": str(i)} for i in range(6)],
            "'rows' must have 2 to 5 items",
            "rows",
        ),
        "sixth column": (
            "columns",
            [{"head": str(i)} for i in range(6)],
            "'columns' must have 2 to 5 items",
            "columns",
        ),
        "fourth bar": (
            "bars",
            [{"name": "B", "after": 1}] * 4,
            "'bars' must have at most 3 items",
            "bars",
        ),
        "fourth zone": (
            "zones",
            [{"label": "Z", "rows": [1, 1], "columns": [1, 1]}] * 4,
            "'zones' must have at most 3 items",
            "zones",
        ),
        "fifth kind": (
            "kinds",
            ["A", "B", "C", "D", "E"],
            "'kinds' must have at most 4 items",
            "kinds",
        ),
        "seventh chip": (
            "cells.1.0.chips",
            ["a", "b", "c", "d", "e", "f", "g"],
            "'cells[2][1].chips' must have 1 to 6 items",
            "cells[2][1].chips",
        ),
        "undeclared kind": (
            "cells.2.0.kind",
            "Rented",
            "kind 'Rented' in 'cells[3][1].kind' is not in 'kinds'",
            "cells[3][1].kind",
        ),
        "short row": (
            "cells.0",
            [None, None],
            "'cells[1]' must hold 3 entries, one per item of 'columns'",
            "cells[1]",
        ),
        "span past the end": (
            "cells.1.1.span",
            3,
            "'cells[2][2].span' must end within the 3 columns",
            "cells[2][2].span",
        ),
        "span over text": (
            "cells.1.2",
            {"text": "Taken"},
            "'cells[2][3]' must be empty: the span of 'cells[2][2]' covers it",
            "cells[2][3]",
        ),
        "bar after no row": (
            "bars.0.after",
            5,
            "'bars[1].after' must be a position in 'rows', 1 to 4",
            "bars[1].after",
        ),
        "zone outside the grid": (
            "zones.0.columns",
            [2, 4],
            "'zones[1].columns' must be a range [from, to] in 'columns', 1 to 3",
            "zones[1].columns",
        ),
        "text and chips": (
            "cells.0.0.chips",
            ["Cart"],
            "'cells[1][1]' must hold exactly one of text, chips",
            "cells[1][1]",
        ),
        "empty text": (
            "cells.0.0.text",
            "",
            "'cells[1][1]' must hold exactly one of text, chips",
            "cells[1][1]",
        ),
        "a fifth emphasis step": (
            "cells.0.0.highlight",
            True,
            "unknown key 'highlight' in 'cells[1][1]'",
            "cells[1][1]",
        ),
        "axis on no side": (
            "axis.along",
            "diagonal",
            "'axis.along' must be one of rows, columns",
            "axis.along",
        ),
        "over its budget": (
            "cells.0.0.text",
            " ".join(["word"] * 100),
            "157 words; the budget is 120",
            "slide",
        ),
    },
    "objections": {
        "missing title": ("title", None, "'title' is required", "title"),
        "missing list": ("items", None, "'items' is required", "items"),
        "missing answer": (
            "items.0.answer",
            "",
            "'items[1].answer' is required",
            "items[1].answer",
        ),
    },
    "options": {
        "missing title": ("title", None, "'title' is required", "title"),
        "missing trade-off": (
            "trade_off",
            None,
            "'trade_off' is required",
            "trade_off",
        ),
        "a mark that is no status": (
            "cells.0.0.mark",
            "great",
            "'cells[1][1].mark' must be one of positive, warning, danger",
            "cells[1][1].mark",
        ),
        "short row": (
            "cells.0",
            [None, None],
            "'cells[1]' must hold 3 entries, one per item of 'options'",
            "cells[1]",
        ),
    },
    "pipeline": {
        "missing title": ("title", None, "'title' is required", "title"),
        "missing list": ("stages", None, "'stages' is required", "stages"),
        "missing stage detail": (
            "stages.0.detail",
            "",
            "'stages[1].detail' is required",
            "stages[1].detail",
        ),
    },
    "profile": {
        "missing name": ("name", None, "'name' is required", "name"),
        "missing role": ("role", None, "'role' is required", "role"),
        "fourth proof": (
            "proof",
            [{"value": 1, "label": "x"}] * 4,
            "'proof' must have at most 3 items",
            "proof",
        ),
    },
    "question": {
        "missing question": ("question", None, "'question' is required", "question"),
    },
    "quote": {
        "undeclared field": ("title", "Said", "unknown field 'title'", "title"),
    },
    "roadmap": {
        "missing title": ("title", None, "'title' is required", "title"),
        "missing list": ("items", None, "'items' is required", "items"),
        "undeclared lane": (
            "items.0.lane",
            "Someday",
            "lane 'Someday' in 'items[1].lane' is not in 'lanes'",
            "items[1].lane",
        ),
    },
    "scorecard": {
        "missing title": ("title", None, "'title' is required", "title"),
        "missing list": ("metrics", None, "'metrics' is required", "metrics"),
        "unknown direction": (
            "metrics.0.direction",
            "flat",
            "'metrics[1].direction' must be one of up, down",
            "metrics[1].direction",
        ),
        "unknown health": (
            "metrics.0.health",
            "fine",
            "'metrics[1].health' must be one of on-track, at-risk, off-track",
            "metrics[1].health",
        ),
        "the common status as health": (
            "metrics.0.status",
            "final",
            "unknown key 'status' in 'metrics[1]'",
            "metrics[1]",
        ),
    },
    "scr": {
        "missing title": ("title", None, "'title' is required", "title"),
        "missing trigger": ("trigger", None, "'trigger' is required", "trigger"),
        "missing panel line": (
            "action.head",
            "",
            "'action.head' is required",
            "action.head",
        ),
    },
    "split": {
        "too many items": (
            "bullets",
            ["a", "b", "c", "d", "e", "f"],
            "'bullets' must have at most 5 items",
            "bullets",
        ),
        "unknown visual kind": (
            "visual.kind",
            "video",
            "'visual.kind' must be one of code, stat, image",
            "visual.kind",
        ),
        "image without a picture": (
            "visual",
            {"kind": "image", "caption": "A picture"},
            "'visual.src' is required",
            "visual.src",
        ),
    },
    "statement": {
        "missing text": ("text", None, "'text' is required", "text"),
    },
    "stats": {
        "wrong kind in a record": (
            "stats.0.value",
            True,
            "'stats[1].value' must be number",
            "stats[1].value",
        ),
    },
    "tabs": {
        "missing title": ("title", None, "'title' is required", "title"),
        "missing list": ("tabs", None, "'tabs' is required", "tabs"),
        "missing tab label": (
            "tabs.0.label",
            "",
            "'tabs[1].label' is required",
            "tabs[1].label",
        ),
    },
    "terminal": {
        "missing lines": ("lines", None, "'lines' is required", "lines"),
        "missing title": ("title", None, "'title' is required", "title"),
        "a line both command and output": (
            "lines.0.out",
            "built",
            "'lines[1]' must hold exactly one of cmd, out",
            "lines[1]",
        ),
        "a comment line": (
            "lines.0.comment",
            "note",
            "unknown key 'comment' in 'lines[1]'",
            "lines[1]",
        ),
        "a window title": ("window", "build box", "unknown field 'window'", "window"),
    },
    "timeline": {
        "missing record key": (
            "events.0.title",
            "",
            "'events[1].title' is required",
            "events[1].title",
        ),
    },
    "trend": {
        "missing title": ("title", None, "'title' is required", "title"),
        "missing axis": ("x", None, "'x' is required", "x"),
        "event off the axis": (
            "event.at",
            "Q9",
            "at 'Q9' in 'event.at' is not in 'x'",
            "event.at",
        ),
        "a value short": (
            "series.1.values",
            [1, 2, 3, 4, 5, 6],
            "'series[2].values' must hold 7 entries, one per item of 'x'",
            "series[2].values",
        ),
        "fifth line": (
            "series",
            [{"name": "L", "values": [1] * 7}] * 5,
            "'series' must have 1 to 4 items",
            "series",
        ),
        "target without its value": (
            "target",
            {"label": "Goal"},
            "'target.value' is required",
            "target.value",
        ),
        "text among the values": (
            "series.0.values",
            [1, "two"],
            "'series[1].values[2]' must be number",
            "series[1].values[2]",
        ),
    },
}


@pytest.mark.parametrize("name", KNOWN)
def test_the_example_of_each_layout_passes_the_check_with_no_finding(name: str) -> None:
    assert check_deck(EXAMPLES[name], LAYOUTS) == []


@pytest.mark.parametrize(
    ("name", "row"),
    [(name, row) for name, rows in RULES.items() for row in rows.values()],
    ids=[f"{name}: {case}" for name, rows in RULES.items() for case in rows],
)
def test_a_slide_that_breaks_its_layout_is_one_finding_naming_slide_layout_and_field(
    name: str, row: tuple[str, Any, str, str]
) -> None:
    path, value, message, field = row
    where = path if path.startswith("meta.") else f"slides.0.{path}"

    findings = check_deck(changed(EXAMPLES[name], where, value), LAYOUTS)

    assert len(findings) == 1
    (finding,) = findings
    assert finding.slide == 1
    assert finding.message == f"slide 1 ({name}): {message}"
    assert finding.field == field


def test_every_layout_has_at_least_one_rule_row() -> None:
    assert sorted(RULES) == KNOWN


def test_a_slide_naming_no_known_layout_is_one_finding_listing_the_layouts() -> None:
    deck = {"meta": {"title": "T"}, "slides": [{"pattern": "gallery", "title": "T"}]}

    (finding,) = check_deck(deck, LAYOUTS)

    assert finding.slide == 1
    assert finding.field == "pattern"
    assert finding.message == (
        "slide 1: unknown pattern 'gallery'; known patterns: " + ", ".join(KNOWN)
    )
