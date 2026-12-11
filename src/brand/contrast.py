"""The contrast check (ADR-008): WCAG 2.x relative luminance on ``#rrggbb`` values. Pure."""

from dataclasses import dataclass

from src.brand.contract import CONTRAST_PAIRS, Style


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


def luminance(hex_colour: str) -> float:
    r, g, b = (int(hex_colour[i : i + 2], 16) for i in (1, 3, 5))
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
