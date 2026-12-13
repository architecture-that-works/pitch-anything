"""What the drawings share: the slide's margins, the heading most layouts open with (kicker,
title, a line under it), a card, and splitting a box into columns or rows. Geometry only, in
EMU; colours are token names and sizes are text roles."""

from collections.abc import Sequence
from typing import Any

from src.powerpoint.canvas import SLIDE_HEIGHT, SLIDE_WIDTH, Align, Box
from src.powerpoint.paint import Field, Painter, Text, field_of

MARGIN = 640_080  # 0.7 in
GAP = 182_880  # 0.2 in
PAD = 137_160  # 0.15 in, inside a card
CONTENT = Box(MARGIN, MARGIN, SLIDE_WIDTH - 2 * MARGIN, SLIDE_HEIGHT - 2 * MARGIN)
# The colour tokens of the kinds of text.
KICKER, TITLE, TEXT, MUTED = "--accent-text", "--title", "--text", "--muted"


def value(item: Any, key: str) -> Any:
    """The field ``key`` of a slide or a list item; None when it is left out."""
    if isinstance(item, dict):
        return item.get(key)
    return getattr(item, key, None)


def text(
    where: Field,
    content: Any,
    role: str,
    colour: str,
    align: Align = "left",
) -> Text | None:
    """The text of a field, or None when the deck leaves the field out."""
    if content is None or content == "":
        return None
    return Text(where, str(content), role, colour, align)


def field_text(
    item: Any, key: str, role: str, colour: str, align: Align = "left"
) -> Text | None:
    """The text of the slide's own field ``key``."""
    return text(field_of(key), value(item, key), role, colour, align)


def title(slide: Any, key: str = "title", role: str = "title") -> Text | None:
    """The field that fills the slide's title placeholder."""
    content = value(slide, key)
    if content is None:
        return None
    return Text(field_of(key), str(content), role, TITLE, title=True)


def heading(p: Painter, slide: Any, box: Box = CONTENT, lede: str = "body") -> Box:
    """The kicker, the title (in the title placeholder) and the line under it from the top of
    ``box``; the room left below them. A slide without a title leaves no placeholder."""
    if value(slide, "title") is None:
        p.canvas.no_title()
    used = p.stack(
        [
            field_text(slide, "kicker", "kicker", KICKER),
            title(slide),
            field_text(slide, lede, "lede", MUTED),
        ],
        Box(box.x, box.y, box.w, box.h // 2),
        GAP // 2,
    )
    top = box.y + used + (GAP * 2 if used else 0)
    return Box(box.x, top, box.w, box.bottom - top)


def columns(box: Box, n: int, gap: int = GAP) -> list[Box]:
    """``box`` split into ``n`` columns of equal width, ``gap`` apart."""
    w = (box.w - gap * (n - 1)) // n
    return [Box(box.x + i * (w + gap), box.y, w, box.h) for i in range(n)]


def rows(box: Box, n: int, gap: int = GAP) -> list[Box]:
    """``box`` split into ``n`` rows of equal height, ``gap`` apart."""
    h = (box.h - gap * (n - 1)) // n
    return [Box(box.x, box.y + i * (h + gap), box.w, h) for i in range(n)]


def grid(box: Box, n: int, gap: int = GAP) -> list[Box]:
    """``n`` cells: one row of up to three, else two rows of half (rounded up) each."""
    per_row = n if n <= 3 else (n + 1) // 2
    lines = rows(box, (n + per_row - 1) // per_row, gap)
    return [cell for line in lines for cell in columns(line, per_row, gap)][:n]


def inset(box: Box, pad: int = PAD) -> Box:
    return Box(box.x + pad, box.y + pad, box.w - 2 * pad, box.h - 2 * pad)


def card(p: Painter, where: Field, box: Box, items: Sequence[Text | None]) -> None:
    """A card named for its item, filled and edged in the card tokens, holding ``items``."""
    p.shape(where.name, box, "--card", "--card-border", "rounded")
    p.stack(items, inset(box), GAP // 2)
