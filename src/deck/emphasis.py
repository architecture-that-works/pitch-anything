"""The inline emphasis a title, a statement or a quote may hold, defined once: ``*word*`` is an
accent and ``**word**`` is strong. The page marks the spans up, the PowerPoint drawings write
one run per span and the plain-text uses of a title join them. Pure."""

import re
from typing import Literal, NamedTuple

Kind = Literal["plain", "accent", "strong"]

# A pair of markers around text that neither starts nor ends with a space; an asterisk with
# no partner, as in ``5 * 3``, is text as written.
_PAIR = re.compile(r"\*\*(?!\s)(.+?)(?<!\s)\*\*|\*(?![\s*])([^*]+?)(?<![\s*])\*")


class Span(NamedTuple):
    """A run of text and how it is set."""

    text: str
    kind: Kind


def emphasis(text: str) -> list[Span]:
    """``text`` as spans in order, its marker asterisks removed; a span may hold several
    words. Text with no pair is one plain span; empty text is none."""
    spans: list[Span] = []
    at = 0
    for match in _PAIR.finditer(text):
        if match.start() > at:
            spans.append(Span(text[at : match.start()], "plain"))
        strong, accent = match.group(1), match.group(2)
        spans.append(Span(strong, "strong") if strong else Span(accent, "accent"))
        at = match.end()
    if at < len(text):
        spans.append(Span(text[at:], "plain"))
    return spans


def plain(text: str) -> str:
    """``text`` with no marker asterisk: the words a title shows, without their emphasis."""
    return "".join(span.text for span in emphasis(text))
