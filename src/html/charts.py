"""Chart geometry a template calls: the lines of a trend and a sparkline as SVG path data in one
fixed viewBox, and for a trend its value axis and where each line's end label sits. Pure and
deterministic: no I/O and no style token, so the same slide always builds the same markup
whichever style the page starts in (ADR-005), and the chart is in the page text, not drawn by
the page script (ADR-012)."""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

from src.deck.numbers import names_fit

WIDTH, HEIGHT = 1000, 400
VIEWBOX = f"0 0 {WIDTH} {HEIGHT}"
# The plot leaves a margin above the highest value and below the lowest, for the stroke.
TOP, BOTTOM = 20, 390
# The round steps a value axis counts in, times a power of ten, and how many ticks it shows.
_STEPS = (1, 2, 2.5, 5)
_TICKS_MIN, _TICKS_MAX = 3, 5
# One line of an end label in viewBox units: a label line of the type scale (1.25 × 1.2 of the
# slide unit) over the plot's height (23.62 slide units for 400), rounded up.
END_GAP = 28


@dataclass(frozen=True)
class Chart:
    """What a template draws: the viewBox, one path per line, the baseline, and the y of the
    target and the x of the event when given (``None`` otherwise). With a value axis: its
    ``ticks`` as (value, y), lowest first; ``ends``, the y of each line's end label in series
    order, moved apart so none overlap; and ``ends_fit``, whether they all fit."""

    view: str
    paths: tuple[str, ...]
    baseline: str
    target_y: str | None = None
    event_x: str | None = None
    ticks: tuple[tuple[float, str], ...] = ()
    ends: tuple[str, ...] = ()
    ends_fit: bool = False


def _at(value: float) -> str:
    return f"{value:.1f}"


def _ticks(low: float, high: float) -> list[float]:
    """Three to five round values from at or below ``low`` to at or above ``high``: the
    smallest step of 1, 2, 2.5 or 5 × 10^n that needs no more than five."""
    if high == low:
        high = low + 1
    power = math.floor(math.log10(high - low))
    for exponent in range(power - 2, power + 3):
        for base in _STEPS:
            step = base * 10.0**exponent
            first = math.floor(low / step + 1e-9)
            last = math.ceil(high / step - 1e-9)
            if last - first + 1 <= _TICKS_MAX:
                last = max(last, first + _TICKS_MIN - 1)
                return [round(n * step, 10) + 0.0 for n in range(first, last + 1)]
    raise AssertionError("a step of ten times the span always fits")  # pragma: no cover


def _spread(ys: list[float]) -> tuple[list[float], bool]:
    """``ys`` moved apart so no two are closer than ``END_GAP``, in the order given, and
    whether they all stay within the plot's height."""
    order = sorted(range(len(ys)), key=lambda i: ys[i])
    moved = [ys[i] for i in order]
    for k in range(1, len(moved)):
        moved[k] = max(moved[k], moved[k - 1] + END_GAP)
    if moved and moved[-1] > HEIGHT:
        moved[-1] = HEIGHT
        for k in range(len(moved) - 2, -1, -1):
            moved[k] = min(moved[k], moved[k + 1] - END_GAP)
    fit = not moved or moved[0] >= 0
    out = [0.0] * len(ys)
    for k, i in enumerate(order):
        out[i] = moved[k]
    return out, fit


Bounds = tuple[float, float]


def _bounds(
    series: Sequence[Sequence[float]], zero: bool, target: float | None
) -> Bounds:
    """The lowest and highest of every value, the ``target`` and, with ``zero``, 0."""
    values = [v for line in series for v in line]
    if target is not None:
        values.append(target)
    if zero:
        values.append(0)
    return min(values), max(values)


def _y(value: float, bounds: Bounds) -> float:
    low, high = bounds
    return BOTTOM - (value - low) / ((high - low) or 1) * (BOTTOM - TOP)


def _draw(
    series: Sequence[Sequence[float]],
    count: int,
    bounds: Bounds,
    target: float | None,
    event: int | None,
) -> Chart:
    step = WIDTH / ((count - 1) or 1)
    paths = tuple(
        " ".join(
            f"{'M' if i == 0 else 'L'}{_at(i * step)},{_at(_y(v, bounds))}"
            for i, v in enumerate(line)
        )
        for line in series
    )
    return Chart(
        view=VIEWBOX,
        paths=paths,
        baseline=_at(BOTTOM),
        target_y=None if target is None else _at(_y(target, bounds)),
        event_x=None if event is None else _at(event * step),
    )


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
    return _draw(series, count, _bounds(series, zero, target), target, event)


def _of(item: Any, key: str) -> Any:
    return item[key] if isinstance(item, Mapping) else getattr(item, key)


def trend_chart(
    lines: Sequence[Any],
    count: int,
    zero: bool = False,
    target: float | None = None,
    event: int | None = None,
) -> Chart:
    """The chart of ``chart`` for a trend's ``lines`` (each with a ``name`` and its
    ``values``), with a value axis: the scale widens to three to five round ticks, the lowest
    at the bottom of the plot and the highest at its top, and each line gets an end label at
    its last point."""
    series = [list(_of(line, "values")) for line in lines]
    ticks = _ticks(*_bounds(series, zero, target))
    bounds = (ticks[0], ticks[-1])
    drawn = _draw(series, count, bounds, target, event)
    ends, fit = _spread([_y(line[-1], bounds) for line in series])
    return replace(
        drawn,
        ticks=tuple((t, _at(_y(t, bounds))) for t in ticks),
        ends=tuple(_at(e) for e in ends),
        ends_fit=fit and names_fit([_of(line, "name") for line in lines]),
    )
