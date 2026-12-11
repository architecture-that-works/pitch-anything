"""The contrast check (ADR-008): WCAG 2.x relative luminance on ``#rrggbb`` values. Pure."""

from dataclasses import dataclass

from src.brand.contract import CONTRAST_PAIRS, SCRIM, Scrim, Style


@dataclass(frozen=True)
class ContrastFailure:
    fg: str
    bg: str
    ratio: float
    required: float

    def __str__(self) -> str:
        return (
            f"{self.fg} on {self.bg} is {self.ratio:.2f}:1, needs {self.required:g}:1"
        )


def _channel(value: int) -> float:
    c = value / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rgb(hex_colour: str) -> tuple[int, int, int]:
    """The red, green and blue channels (0-255) of a ``#rrggbb`` colour."""
    r, g, b = (int(hex_colour[i : i + 2], 16) for i in (1, 3, 5))
    return r, g, b


def luminance(hex_colour: str) -> float:
    r, g, b = rgb(hex_colour)
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def contrast_ratio(fg: str, bg: str) -> float:
    high, low = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def check_contrast(style: Style) -> list[ContrastFailure]:
    """Every contract pair of ``style`` that falls below its required ratio."""
    failures = []
    for fg, bg, required in CONTRAST_PAIRS:
        ratio = contrast_ratio(style.tokens[fg], style.tokens[bg])
        if ratio < required:
            failures.append(ContrastFailure(fg, bg, ratio, required))
    return failures


def over(backing: str, alpha: float, below: str) -> str:
    """``backing`` at opacity ``alpha`` composited onto ``below``, as ``#rrggbb``."""
    top, under = rgb(backing), rgb(below)
    mixed = (
        round(alpha * t + (1 - alpha) * u) for t, u in zip(top, under, strict=True)
    )
    return "#" + "".join(f"{c:02X}" for c in mixed)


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
