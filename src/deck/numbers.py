"""The text a number field shows, defined once: the deck check counts it against a layout's
``fit``, the page and the PowerPoint drawings print it, and a trend line's end label and how
the end labels are moved apart. Pure."""

from collections.abc import Sequence


def figure(value: float, decimals: int | None = None) -> str:
    """``value`` with ``decimals`` places, or as written when ``decimals`` is ``None``."""
    if decimals is None:
        return f"{value:.15g}"
    return f"{value:.{decimals}f}"


def shown_number(
    value: float,
    decimals: int | None = None,
    prefix: str | None = None,
    suffix: str | None = None,
) -> str:
    """The number as a slide shows it: its prefix, its figure and its suffix."""
    return f"{prefix or ''}{figure(value, decimals)}{suffix or ''}"


# The longest series name a trend writes at the end of its line; past it, the legend names the
# lines instead. One rule for the page and the PowerPoint drawing.
END_NAME_MAX = 24


def end_label(name: str, shown: str) -> str:
    """A line's end label: its name and its last value as shown (``Sales · 72.5%``)."""
    return f"{name} · {shown}"


def names_fit(names: Sequence[str]) -> bool:
    """Whether every series name is short enough to stand at the end of its line."""
    return all(len(name) <= END_NAME_MAX for name in names)


def spread(
    centres: Sequence[float], gap: float, low: float, high: float
) -> list[float] | None:
    """End-label ``centres`` moved apart so no two are closer than ``gap``, in the order given
    (a smaller value is higher up), any pushed past ``high`` pulled back up; ``None`` when they
    no longer all fit between ``low`` and ``high``. One rule for the page and the PowerPoint
    drawing."""
    order = sorted(range(len(centres)), key=lambda i: centres[i])
    moved = [centres[i] for i in order]
    for k in range(1, len(moved)):
        moved[k] = max(moved[k], moved[k - 1] + gap)
    if moved and moved[-1] > high:
        moved[-1] = high
        for k in range(len(moved) - 2, -1, -1):
            moved[k] = min(moved[k], moved[k + 1] - gap)
    if moved and moved[0] < low:
        return None
    out = [0.0] * len(centres)
    for k, i in enumerate(order):
        out[i] = moved[k]
    return out
