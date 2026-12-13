"""Text measured before it is placed, with no browser and no PowerPoint (ADR-012): greedy word
wrap on a font's conservative metrics (src/styles/contract.py ``FONT_METRICS``). Every character
is taken as wide as the widest of its class, so a text measured to fit never overflows in Office;
the price is the occasional text reported that would just have fitted. Standard library, pure."""

from src.styles.contract import FontMetrics

EMU_PER_PT = 12700
# Characters at least as wide as a capital in a sans-serif face.
_WIDE = frozenset("mwMW@%&")


def advance(char: str, metrics: FontMetrics) -> float:
    """The advance of ``char``, per em, as the metrics bound it."""
    return metrics.widest if char.isupper() or char in _WIDE else metrics.average


def width(text: str, metrics: FontMetrics, size_pt: float) -> float:
    """The width of ``text`` on one line, in EMU."""
    return sum(advance(c, metrics) for c in text) * size_pt * EMU_PER_PT


def count_lines(text: str, metrics: FontMetrics, size_pt: float, box_emu: int) -> int:
    """The lines ``text`` takes in a box ``box_emu`` wide: each paragraph (a line of ``text``)
    wrapped greedily at spaces, a word wider than the box broken between characters."""
    return sum(
        _paragraph_lines(paragraph, metrics, size_pt, box_emu)
        for paragraph in text.split("\n")
    )


def _paragraph_lines(
    paragraph: str, metrics: FontMetrics, size_pt: float, box_emu: int
) -> int:
    lines, used = 1, 0.0
    space = width(" ", metrics, size_pt)
    for word in paragraph.split():
        need = width(word, metrics, size_pt)
        if used and used + space + need <= box_emu:
            used += space + need
            continue
        if used:
            lines += 1
        used = 0.0
        if need <= box_emu:
            used = need
            continue
        # A word wider than the box breaks between characters, onto as many lines as it needs.
        for char in word:
            step = width(char, metrics, size_pt)
            if used and used + step > box_emu:
                lines += 1
                used = 0.0
            used += step
    return lines


def line_height(metrics: FontMetrics, size_pt: float) -> int:
    """The height of one line, in EMU."""
    return round(metrics.line * size_pt * EMU_PER_PT)


def measure(text: str, metrics: FontMetrics, size_pt: float, box_width_emu: int) -> int:
    """The height ``text`` takes, in EMU, set at ``size_pt`` in a box ``box_width_emu`` wide."""
    lines = count_lines(text, metrics, size_pt, box_width_emu)
    return lines * line_height(metrics, size_pt)
