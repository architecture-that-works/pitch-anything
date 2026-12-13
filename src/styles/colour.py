"""Colour maths on opaque ``#rrggbb`` values: WCAG 2.x relative luminance and contrast ratio,
and source-over compositing of a translucent surface onto an opaque backdrop. Standard library
only, pure."""


def _rgb(hex_colour: str) -> tuple[int, int, int]:
    r, g, b = (int(hex_colour[i : i + 2], 16) for i in (1, 3, 5))
    return r, g, b


def _channel(value: int) -> float:
    c = value / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hex_colour: str) -> float:
    r, g, b = _rgb(hex_colour)
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def contrast_ratio(fg: str, bg: str) -> float:
    high, low = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def over(fg: str, alpha: float, bg: str) -> str:
    """``fg`` at opacity ``alpha`` painted source-over onto opaque ``bg``, in sRGB, as the
    ``#RRGGBB`` a screen shows."""
    mixed = (int(alpha * f + (1 - alpha) * b + 0.5) for f, b in zip(_rgb(fg), _rgb(bg)))
    return "#" + "".join(f"{c:02X}" for c in mixed)


def rgb_alpha(hex_colour: str, alpha: float) -> str:
    """``hex_colour`` at opacity ``alpha`` as a CSS colour; opaque stays the plain hex."""
    if alpha >= 1:
        return hex_colour
    r, g, b = _rgb(hex_colour)
    return f"rgb({r} {g} {b} / {alpha:g})"
