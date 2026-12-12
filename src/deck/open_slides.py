"""Working marks (ADR-006): the one definition of an open slide, read by the mark rendering,
the final build and the owner list. Pure: no I/O."""

from dataclasses import dataclass

from src.deck.structure import Deck

BRIEF = "brief"
_OPEN_STATUSES = ("draft", "review")
NO_OWNER = "(no owner)"


@dataclass(frozen=True)
class OpenSlide:
    """A slide that is not final yet: a ``brief`` placeholder, or a draft or review slide."""

    number: int  # 1-based
    pattern: str
    id: str | None
    status: str | None
    owner: str | None
    reason: str  # 'brief', 'draft' or 'review'

    @property
    def label(self) -> str:
        """``slide N (<pattern>)``, the label the strict check uses for a slide."""
        return f"slide {self.number} ({self.pattern})"


def open_slides(deck: Deck) -> list[OpenSlide]:
    """Every open slide, in deck order. A ``brief`` is open whatever its status; any other
    slide is open when its status is ``draft`` or ``review``. No status counts as final."""
    found = []
    for number, slide in enumerate(deck.slides, start=1):
        if slide.pattern == BRIEF:
            reason = BRIEF
        elif slide.status in _OPEN_STATUSES:
            reason = slide.status
        else:
            continue
        found.append(
            OpenSlide(
                number=number,
                pattern=slide.pattern,
                id=slide.id,
                status=slide.status,
                owner=slide.owner or None,
                reason=reason,
            )
        )
    return found


def owner_lines(slides: list[OpenSlide]) -> list[str]:
    """One line per owner, sorted by name, each listing that owner's open slides:
    ``<owner>: slide N (<pattern>[, <id>]) <reason>, …``. Slides without an owner come last
    under ``(no owner)``; no open slide at all gives ``no open slides``."""
    if not slides:
        return ["no open slides"]
    by_owner: dict[str | None, list[OpenSlide]] = {}
    for slide in slides:
        by_owner.setdefault(slide.owner, []).append(slide)
    named = sorted(o for o in by_owner if o is not None)
    order: list[str | None] = [*named, *([None] if None in by_owner else [])]
    return [
        f"{owner or NO_OWNER}: " + ", ".join(_item(s) for s in by_owner[owner])
        for owner in order
    ]


def _item(slide: OpenSlide) -> str:
    name = f"{slide.pattern}, {slide.id}" if slide.id else slide.pattern
    return f"slide {slide.number} ({name}) {slide.reason}"
