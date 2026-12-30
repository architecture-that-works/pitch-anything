"""What a reading of the rendered page is made of: one list of items per slide, in the page's
paint order from back to front, their places and sizes in page pixels on a slide of 1600×900. An
opacity is final: the page's transparency of the item and of all it lies in is already in it.
Beside them are the texts that do not fit, as the page judges them (src/html/text_fit.js), and
the number of panels the page keeps closed.
``parse_reading`` (src/powerpoint/reading.py) makes them. Pure."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, get_args

from src.deck.structure import Deck
from src.powerpoint.picture_format import Crop
from src.powerpoint.shape_format import Fill, Line, Step
from src.powerpoint.text_frame import Align
from src.styles.contract import Gradient

WIDTH, HEIGHT = 1600, 900
TITLE = "Title"  # the name of a slide's title, and of nothing else


@dataclass(frozen=True)
class Place:
    """Where an item is on its slide: its box before it is turned, and the degrees it is
    turned clockwise about the box's centre."""

    x: float
    y: float
    w: float
    h: float
    rotation: float = 0


@dataclass(frozen=True)
class Run:
    """A run of text as the deck writes it; ``caps`` when the page shows it in capitals. A line
    feed is a break the author wrote and the page keeps, never one the browser made.
    ``gap`` is the page pixels that CSS margins add between this run and the next on its line."""

    text: str
    font: str
    size: float
    bold: bool
    colour: str
    spacing: float
    caps: bool
    italic: bool = False
    opacity: float = 1
    link: str | None = None
    gap: float = 0


@dataclass(frozen=True)
class TextBlock:
    """One paragraph; ``title`` when the layout marks it as the slide's title."""

    name: str
    place: Place
    align: Align
    line_height: float
    title: bool
    runs: tuple[Run, ...]


# The sides of a border, in the order CSS and ``ShapeItem.border`` have them.
SIDES = ("top", "right", "bottom", "left")


@dataclass(frozen=True)
class ShapeItem:
    """A box or an oval; a side without a border is None."""

    name: str
    place: Place
    fill: Fill | None
    border: tuple[Line | None, ...]
    radius: float
    oval: bool


@dataclass(frozen=True)
class PathItem:
    """A line or a curve, its points on the slide; its place is the box around them."""

    name: str
    place: Place
    steps: tuple[Step, ...]
    fill: Fill | None
    stroke: Line | None


@dataclass(frozen=True)
class PictureItem:
    """A picture of the deck by the ``field`` that names it: the place of the part seen, and
    what the page cuts off the whole. ``png`` is the whole as the browser made it, or None when
    the page shows the file as it is stored. Not ``decoded``: no picture to the browser."""

    name: str
    place: Place
    field: str
    crop: Crop
    opacity: float
    png: bytes | None
    decoded: bool = True


@dataclass(frozen=True)
class MarkItem:
    """A brand pack's mark in its ``slot``; ``png`` is None when the browser cannot decode it."""

    name: str
    place: Place
    slot: str
    opacity: float
    png: bytes | None


Item = TextBlock | ShapeItem | PathItem | PictureItem | MarkItem
Problem = Literal["outside its slide", "cut off by its box"]
PROBLEMS: tuple[Problem, ...] = get_args(Problem)


@dataclass(frozen=True)
class UnfitText:
    """A text the page does not show whole, its start as the page has it, and why."""

    text: str
    problem: Problem


@dataclass(frozen=True)
class SlideReading:
    """What a layout draws on one slide, back to front. A background of one colour has a
    single stop; ``backdrop`` is a JPEG of it with the layers the page paints over it, None
    without any. ``closed_panels`` counts the panels the page does not show, which are not among
    the items."""

    background: Gradient
    items: tuple[Item, ...]
    backdrop: bytes | None = None
    unfit_texts: tuple[UnfitText, ...] = ()
    closed_panels: int = 0


@dataclass(frozen=True)
class PageReading:
    slides: tuple[SlideReading, ...]


# A checked deck and the name of its style, read from its rendered page; or PageReadError.
PageReader = Callable[[Deck, str], PageReading]
