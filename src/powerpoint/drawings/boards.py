"""The drawings of the layouts that set panels or a list under a heading: scr (situation,
trigger, action), checklist, pipeline, objections, bricks and issuetree. Each opens with the
heading; the words the page prints beside a field (``Situation``, ``Adopt``) sit in a box named
``<field> label``."""

from typing import Any

from src.powerpoint.canvas import Box
from src.powerpoint.drawings.frame import (
    CONTENT,
    GAP,
    KICKER,
    MUTED,
    TEXT,
    TITLE,
    card,
    columns,
    field_text,
    heading,
    inset,
    label,
    rows,
    text,
    value,
)
from src.powerpoint.paint import Field, Painter, field_of

_DOT = 365_760  # a pipeline stage's dot and a check's tick, 0.4 in
_LEGEND = 274_320  # the one line of the rings' legend under the bricks, 0.3 in
# Each adoption ring: the word the page shows and the colour token it is shown in (bricks).
RING = {
    "adopt": ("Adopt", "--positive"),
    "trial": ("Trial", KICKER),
    "assess": ("Assess", "--warning"),
    "hold": ("Hold", "--danger"),
}
_RINGS = (
    "Ring · Adopt: the paved road · Trial: bounded pilots · Assess: sandbox only"
    " · Hold: no new work"
)


def scr(slide: Any, p: Painter) -> None:
    """Three panels in a row: where we stand, what changed, what we do; the action edged in
    the accent."""
    rest = heading(p, slide)
    panels = ("situation", "trigger", "action")
    for key, box in zip(panels, columns(rest, 3)):
        panel = value(slide, key)
        where = field_of(key)
        card(
            p,
            where,
            box,
            [
                label(where, key.capitalize(), KICKER),
                text(field_of(key, sub="head"), value(panel, "head"), "heading", TITLE),
                text(field_of(key, sub="body"), value(panel, "body"), "body", MUTED),
            ],
            "--accent" if key == "action" else "--card-border",
        )


def checklist(slide: Any, p: Painter) -> None:
    """The heading and a full meter on the left; each check, ticked, on the right."""
    side, list_ = columns(CONTENT, 2, GAP * 2)
    rest = heading(p, slide, side)
    checks = value(slide, "checks")
    count = f"Checked {len(checks)} of {len(checks)}"
    used = p.stack([label(Field("Meter", "checks"), count)], rest, 0)
    p.shape("Meter", Box(rest.x, rest.y + used + GAP // 2, rest.w, GAP // 2),
            "--accent", None, "rounded")  # fmt: skip
    for n, (check, row) in enumerate(zip(checks, rows(list_, len(checks))), 1):
        tick = Box(row.x, row.y, _DOT, _DOT)
        p.shape(field_of("checks", n, "tick").name, tick, "--accent", None, "oval")
        words = Box(row.x + _DOT + GAP, row.y, row.w - _DOT - GAP, row.h)
        p.stack(
            [
                text(field_of("checks", n, "text"), check.text, "lede", TEXT),
                text(
                    field_of("checks", n, "note"), value(check, "note"), "body", MUTED
                ),
            ],
            words,
            GAP // 4,
        )


def pipeline(slide: Any, p: Painter) -> None:
    """A rail across the slide, a numbered dot on it per stage, the stage below its dot."""
    rest = heading(p, slide)
    stages = value(slide, "stages")
    p.rule("Rail", Box(rest.x, rest.y + _DOT // 2, rest.w, 0), "--track")
    below = Box(rest.x, rest.y + _DOT + GAP, rest.w, rest.h - _DOT - GAP)
    for n, (stage, box) in enumerate(zip(stages, columns(below, len(stages))), 1):
        dot = Box(box.x, rest.y, _DOT, _DOT)
        where = field_of("stages", n)
        p.shape(f"{where.name} dot", dot, "--accent", None, "oval")
        number = Field(f"{where.name} number", where.path)
        p.stack([text(number, n, "label", "--bg", "center")], inset(dot, GAP // 4), 0)
        p.stack(
            [
                text(field_of("stages", n, "name"), stage.name, "heading", TITLE),
                text(field_of("stages", n, "detail"), stage.detail, "body", MUTED),
            ],
            box,
            GAP // 2,
        )


def objections(slide: Any, p: Painter) -> None:
    """Each fair challenge beside what we did about it, then the trade-off we chose."""
    rest = heading(p, slide)
    accepted = value(slide, "accepted")
    foot = rest.h // 5 if accepted else 0
    left, right = columns(Box(rest.x, rest.y, rest.w, rest.h - foot), 2, GAP * 2)
    head = p.stack([label(Field("Challenges", "items"), "The fair challenge")], left, 0)
    p.stack([label(Field("Answers", "items"), "What we did about it")], right, 0)
    top = rest.y + head + GAP
    items = value(slide, "items")
    lines = rows(Box(rest.x, top, rest.w, left.bottom - top), len(items))
    for n, (item, line) in enumerate(zip(items, lines), 1):
        p.stack(
            [text(field_of("items", n, "objection"), f"{n}. {item.objection}",
                  "heading", TITLE)],
            Box(left.x, line.y, left.w, line.h), 0,
        )  # fmt: skip
        p.stack(
            [
                text(field_of("items", n, "answer"), item.answer, "body", TEXT),
                text(
                    field_of("items", n, "evidence"),
                    value(item, "evidence"),
                    "label",
                    KICKER,
                ),
            ],
            Box(right.x, line.y, right.w, line.h),
            GAP // 4,
        )
    if accepted:
        where = field_of("accepted")
        box = Box(rest.x, rest.bottom - foot, rest.w, foot)
        p.stack(
            [label(where, "Trade-off we chose", KICKER),
             field_text(slide, "accepted", "body", TEXT)],
            box, GAP // 4,
        )  # fmt: skip


def bricks(slide: Any, p: Painter) -> None:
    """A card per building block: its ring and id, name, what it is built on, what it is for
    and where it stops; the legend of the rings under them."""
    rest = heading(p, slide)
    items = value(slide, "bricks")
    per_row = 3 if len(items) > 4 else len(items)
    grid = Box(rest.x, rest.y, rest.w, rest.h - _LEGEND - GAP)
    lines = rows(grid, (len(items) + per_row - 1) // per_row)
    boxes = [box for line in lines for box in columns(line, per_row)]
    for n, (brick, box) in enumerate(zip(items, boxes), 1):
        _brick(p, n, brick, box)
    box = Box(rest.x, rest.bottom - _LEGEND, rest.w, _LEGEND)
    p.stack([label(Field("Rings", "bricks"), _RINGS)], box, 0)


def _brick(p: Painter, n: int, brick: Any, box: Box) -> None:
    """A brick's card: its ring and id side by side on the first line, then its name, what
    it is built on, what it is for and where it stops, close together so six fields fit a
    card of a two-row grid."""
    words, colour = RING[brick.ring]
    where = field_of("bricks", n)
    p.shape(where.name, box, "--card", "--card-border", "rounded")
    inner = inset(box)
    left, right = columns(Box(inner.x, inner.y, inner.w, inner.h // 2), 2)
    ring = Field(f"{where.name} ring", f"{where.path}.ring")
    used = max(
        p.stack([text(ring, words, "label", colour)], left, 0),
        p.stack([text(field_of("bricks", n, "id"), value(brick, "id"), "label",
                      MUTED, "right")], right, 0),
    )  # fmt: skip
    top = inner.y + used + (GAP // 4 if used else 0)
    p.stack(
        [
            text(field_of("bricks", n, "name"), brick.name, "heading", TITLE),
            text(field_of("bricks", n, "tech"), value(brick, "tech"), "label", MUTED),
            _line(n, brick, "use", "For"),
            _line(n, brick, "limit", "Limit"),
        ],
        Box(inner.x, top, inner.w, inner.bottom - top),
        GAP // 4,
    )  # fmt: skip


def _line(n: int, brick: Any, key: str, words: str) -> Any:
    content = value(brick, key)
    where = field_of("bricks", n, key)
    return None if content is None else text(where, f"{words}: {content}", "body", TEXT)


def issuetree(slide: Any, p: Painter) -> None:
    """The question at the root, a line from it to each branch, each branch's causes beside
    it; the branch the talk is about edged in the accent."""
    rest = heading(p, slide)
    branches = value(slide, "branches")
    width = rest.w // 4
    root = Box(rest.x, rest.y + rest.h // 3, width, rest.h // 3)
    card(p, Field("Root box", "root"), root,
         [field_text(slide, "root", "heading", TITLE)], "--accent")  # fmt: skip
    nodes = Box(root.right + GAP * 3, rest.y, width, rest.h)
    leaves_x = nodes.right + GAP
    for n, (branch, box) in enumerate(zip(branches, rows(nodes, len(branches))), 1):
        where = field_of("branches", n)
        middle = box.y + box.h // 2
        start = root.y + root.h // 2
        p.rule(f"{where.name} link",
               Box(root.right, start, nodes.x - root.right, middle - start), "--track")  # fmt: skip
        focus = bool(value(branch, "focus"))
        card(
            p,
            where,
            box,
            [text(field_of("branches", n, "name"), branch.name, "heading", TITLE)],
            "--accent" if focus else "--card-border",
        )
        leaves = "\n".join(value(branch, "leaves") or [])
        p.stack(
            [text(field_of("branches", n, "leaves"), leaves, "body", MUTED)],
            Box(leaves_x, box.y + GAP // 2, rest.right - leaves_x, box.h - GAP // 2),
            0,
        )
