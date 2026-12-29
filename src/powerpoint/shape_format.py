"""How a native shape is painted, through python-pptx: its fill, its line and its freeform
geometry, each value final and in points or EMU. It holds the one list of line styles and the one
list of path commands, which the page's reading is checked against (src/powerpoint/reading.py)."""

from collections.abc import Sequence
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Literal

from pptx.dml.fill import FillFormat
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.oxml.ns import qn
from pptx.util import Pt

from src.powerpoint.text_frame import add_child, set_colour
from src.styles.contract import Gradient

LineStyle = Literal["solid", "dashed", "dotted"]
LINE_STYLES: dict[LineStyle, MSO_LINE_DASH_STYLE | None] = {
    "solid": None,
    "dashed": MSO_LINE_DASH_STYLE.DASH,
    "dotted": MSO_LINE_DASH_STYLE.ROUND_DOT,
}
Command = Literal["move", "line", "cubic", "close"]
# Each path command: the element that writes it and how many points it takes.
COMMANDS: dict[Command, tuple[str, int]] = {
    "move": ("a:moveTo", 1),
    "line": ("a:lnTo", 1),
    "cubic": ("a:cubicBezTo", 3),
    "close": ("a:close", 0),
}


@dataclass(frozen=True)
class Stop:
    """A colour at ``at`` (0 to 1) along a gradient."""

    colour: str
    at: float
    opacity: float = 1


@dataclass(frozen=True)
class Fill:
    """One colour (a single stop), or a linear gradient at the CSS angle ``angle``."""

    stops: tuple[Stop, ...]
    angle: float = 180


@dataclass(frozen=True)
class Line:
    width: float
    colour: str
    opacity: float = 1
    style: LineStyle = "solid"


@dataclass(frozen=True)
class Step:
    """One command of a path and its points; a cubic's are its two controls and its end."""

    command: Command
    points: tuple[tuple[float, float], ...] = ()


def evenly_spaced(gradient: Gradient) -> Fill:
    """A style's gradient, whose stops carry no position; one colour when they are all it."""
    if len(set(gradient.stops)) == 1:
        return Fill((Stop(gradient.stops[0], 0),))
    last = len(gradient.stops) - 1
    stops = tuple(Stop(colour, n / last) for n, colour in enumerate(gradient.stops))
    return Fill(stops, gradient.angle)


def set_fill(native: FillFormat, fill: Fill | None) -> None:
    """Paint ``fill``; None is no fill. CSS measures an angle clockwise from pointing up
    (90deg is right), python-pptx counterclockwise from pointing right."""
    if fill is None:
        native.background()
        return
    if len(fill.stops) == 1:
        native.solid()
        set_colour(native.fore_color, fill.stops[0].colour, fill.stops[0].opacity)
        return
    native.gradient()
    gs_list = native.gradient_stops._gsLst  # pyright: ignore[reportAttributeAccessIssue]
    template = gs_list[0]
    for gs in list(gs_list):
        gs_list.remove(gs)
    for n, stop in enumerate(fill.stops):
        gs = deepcopy(template)
        gs.set("pos", str(round(100_000 * stop.at)))
        gs_list.append(gs)
        set_colour(native.gradient_stops[n].color, stop.colour, stop.opacity)
    clockwise = (fill.angle - 90) % 360
    native.gradient_angle = (360 - clockwise) % 360


def set_line(shape: Any, line: Line | None) -> None:
    """Draw the shape's outline, or a connector's line; None is no line."""
    if line is None:
        shape.line.fill.background()
        return
    set_colour(shape.line.color, line.colour, line.opacity)
    shape.line.width = Pt(line.width)
    dash = LINE_STYLES[line.style]
    if dash is not None:
        shape.line.dash_style = dash


def set_path(shape: Any, steps: Sequence[Step]) -> None:
    """Give an autoshape the custom geometry of ``steps``, in EMU on the slide; the shape is
    already at the path's own box."""
    preset = shape.element.spPr.find(qn("a:prstGeom"))
    geometry = preset.makeelement(qn("a:custGeom"), {})
    for name in ("a:avLst", "a:gdLst", "a:ahLst", "a:cxnLst"):
        add_child(geometry, name)
    add_child(geometry, "a:rect", l="0", t="0", r="r", b="b")
    paths = add_child(geometry, "a:pathLst")
    path = add_child(paths, "a:path", w=str(shape.width), h=str(shape.height))
    for step in steps:
        command = add_child(path, COMMANDS[step.command][0])
        for x, y in step.points:
            at = (round(x) - shape.left, round(y) - shape.top)
            add_child(command, "a:pt", x=str(at[0]), y=str(at[1]))
    preset.getparent().replace(preset, geometry)
