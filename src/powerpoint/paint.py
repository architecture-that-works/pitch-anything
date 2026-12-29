"""What every drawing places through: a text set at the largest size of its role that fits its
box, or else a fit finding; native shapes in token colours; and the stable name of each, made
from the layout's field names (``Title``, ``Kicker``, ``Card 2 body``), the same in every style.
A drawing names fields, text roles and tokens; never a colour, a font or a size."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from src.deck.emphasis import Span
from src.deck.structure import DeckMeta
from src.powerpoint.canvas import Box, Canvas, Head, Kind
from src.powerpoint.look import Look
from src.powerpoint.measure import measure
from src.powerpoint.text_frame import Align, Ink

# The step a text's size is lowered by, from its role's size to its smallest.
_STEP = 1.0
# The colour token of an accent span.
_ACCENT = "--accent-text"


@dataclass(frozen=True)
class FitFinding:
    """A text that does not fit its box at its role's smallest size, in points."""

    field: str
    size: float

    def message(self, slide: int, layout: str) -> str:
        return (
            f"slide {slide} ({layout}): field '{self.field}' does not fit its box "
            f"at {self.size:g}pt"
        )


@dataclass(frozen=True)
class Field:
    """A field of the layout: the name of the shape that shows it, and its path in the deck,
    items counted from 1 (``cards[2].body``)."""

    name: str
    path: str


# The list fields whose item is not named by dropping a final ``s``.
_SINGULAR = {"branches": "branch", "criteria": "criterion", "series": "series"}


def _words(key: str) -> str:
    return key.replace("_", " ")


def field_of(key: str, n: int | None = None, sub: str | None = None) -> Field:
    """``kicker`` is ``Kicker``; item 2 of ``cards`` is ``Card 2``, its ``body`` ``Card 2
    body``; ``sub`` of a map field (``visual``, ``code``) is ``Visual code``."""
    if n is None:
        name = _words(key).capitalize()
        if sub is None:
            return Field(name, key)
        return Field(f"{name} {_words(sub)}", f"{key}.{sub}")
    single = _SINGULAR.get(key, key.removesuffix("s"))
    name = f"{_words(single).capitalize()} {n}"
    path = f"{key}[{n}]"
    if sub is None:
        return Field(name, path)
    return Field(f"{name} {_words(sub)}", f"{path}.{sub}")


@dataclass(frozen=True)
class Text:
    """One text to place: the field it shows, the text, its role and colour token. A text
    with emphasis carries its spans (src/deck/emphasis.py), and ``text`` is their plain text."""

    field: Field
    text: str
    role: str
    colour: str
    align: Align = "left"
    link: str | None = None
    title: bool = False
    spans: tuple[Span, ...] | None = None


@dataclass
class Painter:
    """One slide being drawn: the canvas, the style's look, the deck's meta, the pictures the
    deck supplies (by the path a field names), and the fit findings of every text placed so
    far."""

    canvas: Canvas
    look: Look
    meta: DeckMeta
    pictures: Mapping[str, bytes] = field(default_factory=dict)
    findings: list[FitFinding] = field(default_factory=list)

    def text(self, item: Text, box: Box) -> int:
        """Place ``item`` at the top of ``box`` at the largest size of its role that fits the
        box; the height it takes. A text that fits at no size is a finding and is placed at
        the role's smallest size, never cut off."""
        kind = self.look.type(item.role)
        size = kind.size
        height = measure(item.text, kind.font.metrics, size, box.w)
        while height > box.h and size - _STEP >= kind.min:
            size -= _STEP
            height = measure(item.text, kind.font.metrics, size, box.w)
        if height > box.h:
            size = kind.min
            height = measure(item.text, kind.font.metrics, size, box.w)
            self.findings.append(FitFinding(item.field.path, kind.min))
        colour = self.look.colour(item.colour)
        accent = self.look.colour(_ACCENT)
        ink = Ink(kind.font.name, size, kind.bold, colour, item.align, accent)
        placed = Box(box.x, box.y, box.w, height)
        spans = item.spans or (Span(item.text, "plain"),)
        if item.title:
            self.canvas.title(spans, placed, ink)
        else:
            self.canvas.text(item.field.name, spans, placed, ink, item.link)
        return height

    def fits(self, item: Text, box: Box) -> bool:
        """Whether ``item`` fits ``box`` at its role's smallest size: judged before placing,
        so a drawing can choose another arrangement; records no finding."""
        kind = self.look.type(item.role)
        return measure(item.text, kind.font.metrics, kind.min, box.w) <= box.h

    def stack(self, items: Sequence[Text | None], box: Box, gap: int) -> int:
        """Place the items (None skipped) from the top of ``box`` down, ``gap`` apart, each
        in what room the ones above it leave; the height they take together."""
        y = box.y
        for item in items:
            if item is None:
                continue
            if y > box.y:
                y += gap
            room = max(box.bottom - y, 0)
            y += self.text(item, Box(box.x, y, box.w, room))
        return y - box.y

    def shape(
        self,
        name: str,
        box: Box,
        fill: str | None,
        line: str | None,
        kind: Kind = "rect",
    ) -> None:
        """A native shape in the colours of the ``fill`` and ``line`` tokens."""
        self.canvas.shape(
            name,
            box,
            kind,
            None if fill is None else self.look.colour(fill),
            None if line is None else self.look.colour(line),
        )

    def rule(
        self,
        name: str,
        box: Box,
        colour: str,
        arrow: Head | None = None,
        dash: bool = False,
    ) -> None:
        self.canvas.rule(name, box, self.look.colour(colour), arrow, dash)

    def line(
        self, name: str, points: Sequence[tuple[int, int]], colour: str, width: float
    ) -> None:
        """A line through ``points`` in the colour of the ``colour`` token."""
        self.canvas.polyline(name, points, self.look.colour(colour), width)

    def dashed(self, name: str, box: Box, colour: str) -> None:
        self.canvas.dashed(name, box, self.look.colour(colour))
