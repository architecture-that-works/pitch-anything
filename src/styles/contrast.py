"""The contrast check (ADR-008): WCAG 2.x relative luminance on the resolved tokens. A pair on
the slide background is judged at every stop of ``--bg-gradient``, as it is and at its lightest
and darkest backdrop point (the backdrop layers lighter, or darker, than the stop composited
source-over onto it), with a translucent card or inset composited source-over on top (the inset
onto the card first); a pair on ``--bar-gradient`` at every bar stop. Points between stops and
the pixels of the grain are not sampled. Pure."""

from dataclasses import dataclass

from src.styles.colour import contrast_ratio, over
from src.styles.contract import CONTRAST_PAIRS, Style
from src.styles.tokens import ResolvedTokens, backdrop_points, resolve_tokens

_ON_BACKGROUND = ("--bg", "--card", "--inset")


@dataclass(frozen=True)
class Point:
    """Where on a gradient a pair was judged: the stop number (from 1; None on a gradient of
    one colour) and its colour, and the backdrop layers composited onto that stop there."""

    gradient: str
    stop: int | None
    colour: str
    layers: tuple[str, ...] = ()


@dataclass(frozen=True)
class ContrastFailure:
    fg: str
    bg: str
    ratio: float
    required: float
    point: Point | None = None  # None when the surface is one flat colour

    def __str__(self) -> str:
        where = self.bg
        p = self.point
        if p is not None and p.stop is not None:
            at = f"{p.gradient} stop {p.stop} ({p.colour})"
            if self.bg == "--bg" or self.bg == p.gradient:
                where = at
            else:
                where = f"{self.bg} over {at}"
        if p is not None and p.layers:
            where += " with " + ", ".join(p.layers)
        return f"{self.fg} on {where} is {self.ratio:.2f}:1, needs {self.required:g}:1"


@dataclass(frozen=True)
class PairResult:
    """One pair judged at one point: what the audience sees there."""

    fg: str
    bg: str
    point: Point | None
    surface: str  # the composited #RRGGBB behind the text
    ratio: float
    required: float


def _backdrops(r: ResolvedTokens, surface: str) -> list[tuple[Point | None, str]]:
    """Each point the surface is judged at, and the opaque colour it shows there."""
    if surface not in (*_ON_BACKGROUND, "--bar-gradient"):
        return [(None, r.colour(surface))]
    name = "--bar-gradient" if surface == "--bar-gradient" else "--bg-gradient"
    stops = r.gradient(name).stops
    flat = len(set(stops)) == 1
    points = []
    for number, stop in enumerate(stops[:1] if flat else stops, start=1):
        lit = backdrop_points(r, stop) if surface in _ON_BACKGROUND else [((), stop)]
        for layers, shown in lit:
            if surface in ("--card", "--inset"):
                shown = over(r.colour("--card"), r.opacity("--card-opacity"), shown)
            if surface == "--inset":
                shown = over(r.colour("--inset"), r.opacity("--inset-opacity"), shown)
            at = None if flat else number
            point = None if at is None and not layers else Point(name, at, stop, layers)
            points.append((point, shown))
    return points


def evaluate(style: Style) -> list[PairResult]:
    """Every contract pair of ``style`` at every point it is judged at."""
    r = resolve_tokens(style)
    return [
        PairResult(fg, bg, point, shown, contrast_ratio(r.colour(fg), shown), required)
        for fg, bg, required in CONTRAST_PAIRS
        for point, shown in _backdrops(r, bg)
    ]


def check_contrast(style: Style) -> list[ContrastFailure]:
    """Every contract pair of ``style`` whose lowest ratio falls below its required ratio,
    named at the point where it is lowest."""
    worst: dict[tuple[str, str], PairResult] = {}
    for result in evaluate(style):
        key = (result.fg, result.bg)
        if key not in worst or result.ratio < worst[key].ratio:
            worst[key] = result
    return [
        ContrastFailure(w.fg, w.bg, w.ratio, w.required, w.point)
        for w in worst.values()
        if w.ratio < w.required
    ]
