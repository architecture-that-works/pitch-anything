"""The pattern-choice rule: which layout a PowerPoint slide lands on, and the deck slides it
becomes. A slide is classed by what it holds (title, subtitle and body text frames, pictures,
whether it is the first or the last) and the first row of ``RULES`` that fits it wins; a slide
no row fits, or holding a shape with text a deck cannot place, takes the fallback. Text is
placed verbatim and in reading order; text longer than a layout's list holds continues on
slides of the same title and layout. Pure. The rule is documented in docs/guide.md."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from src.ingest.powerpoint import SourceSlide

# The most items a layout's list holds (split.bullets, compare.rows); longer text continues.
BULLETS = 5
ROWS = 4
# The most words of the one line a closing slide may carry under its title.
SHORT_LINE = 12
FALLBACK = "split"

Slide = dict[str, Any]


@dataclass(frozen=True)
class Shape:
    """What a slide holds, as the rule reads it. ``title`` is None unless the slide has one
    title frame of one paragraph; ``picture`` is the file name of its first loose picture."""

    title: str | None
    subtitle: tuple[str, ...]
    bodies: tuple[tuple[str, ...], ...]
    pictures: int
    picture: str | None
    first: bool
    last: bool
    blocked: bool


def shape_of(slide: SourceSlide, first: bool, last: bool, picture: str | None) -> Shape:
    titles = [b.paragraphs for b in slide.blocks if b.role == "title"]
    subtitles = [b.paragraphs for b in slide.blocks if b.role == "subtitle"]
    return Shape(
        title=titles[0][0] if len(titles) == 1 and len(titles[0]) == 1 else None,
        subtitle=subtitles[0] if len(subtitles) == 1 else (),
        bodies=tuple(b.paragraphs for b in slide.blocks if b.role == "body"),
        pictures=len(slide.pictures),
        picture=picture,
        first=first,
        last=last,
        blocked=len(subtitles) > 1
        or any(u.text and not u.furniture for u in slide.unplaced),
    )


def _cover(s: Shape) -> list[Slide]:
    byline = {"byline": s.subtitle[1]} if len(s.subtitle) > 1 else {}
    subtitle = {"subtitle": s.subtitle[0]} if s.subtitle else {}
    return [{"pattern": "cover", "title": s.title, **subtitle, **byline}]


def _closing_line(s: Shape) -> list[str]:
    return [*s.subtitle, *(line for body in s.bodies for line in body)]


def _closing(s: Shape) -> list[Slide]:
    line = _closing_line(s)
    return [
        {"pattern": "closing", "title": s.title, **({"sub": line[0]} if line else {})}
    ]


def _picture(s: Shape) -> list[Slide]:
    body = s.bodies[0] if s.bodies else ()
    visual: dict[str, str] = {"kind": "image", "src": s.picture or ""}
    if len(body) == 1:
        return [
            {
                "pattern": "split",
                "title": s.title,
                "visual": {**visual, "caption": body[0]},
            }
        ]
    return _split(s.title or "", list(body), visual)


def _bullets(s: Shape) -> list[Slide]:
    return _split(s.title or "", list(s.bodies[0]))


def _compare(s: Shape) -> list[Slide]:
    left, right = s.bodies
    rows = [{"left": a, "right": b} for a, b in zip(left[1:], right[1:], strict=True)]
    head = {"pattern": "compare", "title": s.title, "left_label": left[0]}
    return [
        {**head, "right_label": right[0], "rows": rows[i : i + ROWS]}
        for i in range(0, len(rows), ROWS)
    ]


def _fallback(s: Shape, lines: list[str], number: int) -> list[Slide]:
    """Every text as bullets under the first line, and the first picture as its visual."""
    title, *rest = lines or [f"Slide {number}"]
    visual = {"kind": "image", "src": s.picture} if s.picture else None
    return _split(title, rest, visual)


def _split(
    title: str, lines: list[str], visual: dict[str, str] | None = None
) -> list[Slide]:
    """A split slide, continued on more of the same title while the lines run over."""
    slides: list[Slide] = []
    for i in range(0, max(len(lines), 1), BULLETS):
        slide: Slide = {"pattern": "split", "title": title}
        if lines[i : i + BULLETS]:
            slide["bullets"] = lines[i : i + BULLETS]
        if visual and not slides:
            slide["visual"] = visual
        slides.append(slide)
    return slides


@dataclass(frozen=True)
class Rule:
    pattern: str
    holds: str
    fits: Callable[[Shape], bool]
    place: Callable[[Shape], list[Slide]]


def _only_title(s: Shape) -> bool:
    return s.title is not None and not s.blocked


# The pattern-choice rule, in the order it is tried (docs/guide.md, Import a PowerPoint file).
RULES: tuple[Rule, ...] = (
    Rule(
        "cover",
        "first slide: a title and a subtitle of at most two lines",
        lambda s: _only_title(s) and s.first and not (s.bodies or s.pictures)
        and len(s.subtitle) <= 2,
        _cover,
    ),
    Rule(
        "closing",
        "last slide: a title and at most one short line",
        lambda s: _only_title(s) and s.last and not s.pictures
        and len(line := _closing_line(s)) <= 1
        and all(len(t.split()) <= SHORT_LINE for t in line),
        _closing,
    ),
    Rule(
        "split",
        "a title and one picture, with at most one body (one line: its caption)",
        lambda s: _only_title(s) and s.pictures == 1 and not s.subtitle
        and len(s.bodies) <= 1,
        _picture,
    ),
    Rule(
        "split",
        "a title and one body: its lines are the bullets",
        lambda s: _only_title(s) and not (s.pictures or s.subtitle) and len(s.bodies) == 1,
        _bullets,
    ),
    Rule(
        "compare",
        "a title and two bodies of the same length: the first line of each is its column's "
        "label, the lines after it are paired row by row",
        lambda s: _only_title(s) and not (s.pictures or s.subtitle) and len(s.bodies) == 2
        and len(s.bodies[0]) == len(s.bodies[1]) >= 2,
        _compare,
    ),
)  # fmt: skip


def place(shape: Shape, lines: list[str], number: int) -> tuple[list[Slide], bool]:
    """The deck slides a source slide becomes, and whether it took the fallback. ``lines``
    is all its text in reading order, for the fallback."""
    for rule in RULES:
        if rule.fits(shape):
            return rule.place(shape), False
    return _fallback(shape, lines, number), True
