"""The text a number field shows, defined once: the deck check counts it against a layout's
``fit``, the page and the PowerPoint drawings print it. Pure."""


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
