"""The contrast check (ADR-008): WCAG 2.x relative luminance on the resolved tokens. A pair on
the slide background is judged at every stop of ``--bg-gradient``, with a translucent card or
inset composited source-over onto that stop (the inset onto the card first); a pair on
``--bar-gradient`` at every bar stop. Points between stops are not sampled. Pure."""

from dataclasses import dataclass

from src.styles.colour import contrast_ratio, over
from src.styles.contract import CONTRAST_PAIRS, SCRIM, Scrim, Style
from src.styles.tokens import ResolvedTokens, resolve_tokens

_ON_BACKGROUND = ("--bg", "--card", "--inset")


@dataclass(frozen=True)
class Point:
    """Where on a gradient a pair was judged: the stop number (from 1) and its colour."""

    gradient: str
    stop: int
    colour: str


@dataclass(frozen=True)
class ContrastFailure:
    fg: str
    bg: str
    ratio: float
    required: float
    point: Point | None = None  # None when the surface is one flat colour

    def __str__(self) -> str:
        where = self.bg
        if self.point is not None:
            p = self.point
            at = f"{p.gradient} stop {p.stop} ({p.colour})"
            if self.bg == "--bg" or self.bg == p.gradient:
                where = at
            else:
                where = f"{self.bg} over {at}"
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
        shown = stop
        if surface in ("--card", "--inset"):
            shown = over(r.colour("--card"), r.opacity("--card-opacity"), shown)
        if surface == "--inset":
            shown = over(r.colour("--inset"), r.opacity("--inset-opacity"), shown)
        points.append((None if flat else Point(name, number, stop), shown))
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


# (what lies on the scrim, required ratio): the play mark is a mark, duration and note text.
_SCRIM_PARTS = (("play mark", 3.0), ("scrim text", 4.5))


def check_scrim(
    scrim: Scrim = SCRIM, posters: tuple[str, ...] = ("#FFFFFF", "#000000")
) -> list[ContrastFailure]:
    """Every mark on ``scrim`` that falls below its ratio on any of the ``posters``."""
    failures = []
    for poster in posters:
        backing = over(scrim.backing, scrim.alpha, poster)
        ratio = contrast_ratio(scrim.mark, backing)
        for part, required in _SCRIM_PARTS:
            if ratio < required:
                failures.append(
                    ContrastFailure(part, f"the scrim on {poster}", ratio, required)
                )
    return failures
