"""Chart geometry a template calls: the lines of a trend and a sparkline as SVG path data in one
fixed viewBox, and a number as text. Pure and deterministic: no I/O and no style token, so the
same slide always builds the same markup whichever style the page starts in (ADR-005), and the
chart is in the page text, not drawn by the page script (ADR-012)."""

from collections.abc import Sequence
from dataclasses import dataclass

WIDTH, HEIGHT = 1000, 400
VIEWBOX = f"0 0 {WIDTH} {HEIGHT}"
# The plot leaves a margin above the highest value and below the lowest, for the stroke.
TOP, BOTTOM = 20, 390


@dataclass(frozen=True)
class Chart:
    """What a template draws: the viewBox, one path per line, the baseline, and the y of the
    target and the x of the event when given (``None`` otherwise)."""

    view: str
    paths: tuple[str, ...]
    baseline: str
    target_y: str | None = None
    event_x: str | None = None


def _at(value: float) -> str:
    return f"{value:.1f}"


def chart(
    series: Sequence[Sequence[float]],
    count: int,
    zero: bool = False,
    target: float | None = None,
    event: int | None = None,
) -> Chart:
    """The lines of ``series`` over ``count`` points spread evenly from left to right, on one
    scale that holds every value and the ``target``; with ``zero`` the scale also holds 0.
    ``event`` is the position (from 0) of a point to mark."""
    values = [v for line in series for v in line]
    if target is not None:
        values.append(target)
    if zero:
        values.append(0)
    low, high = min(values), max(values)
    span = (high - low) or 1
    step = WIDTH / ((count - 1) or 1)

    def y(value: float) -> str:
        return _at(BOTTOM - (value - low) / span * (BOTTOM - TOP))

    paths = tuple(
        " ".join(
            f"{'M' if i == 0 else 'L'}{_at(i * step)},{y(v)}"
            for i, v in enumerate(line)
        )
        for line in series
    )
    return Chart(
        view=VIEWBOX,
        paths=paths,
        baseline=_at(BOTTOM),
        target_y=None if target is None else y(target),
        event_x=None if event is None else _at(event * step),
    )


def number(value: float, decimals: int | None = None) -> str:
    """``value`` with ``decimals`` places, or as written when ``decimals`` is ``None``."""
    if decimals is None:
        return f"{value:.15g}"
    return f"{value:.{decimals}f}"
