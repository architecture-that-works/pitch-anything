"""The one definition of a deck (ADR-006): its fields per level, the typed model, its error."""

from dataclasses import dataclass


class DeckError(Exception):
    """A deck that cannot be built; the message names the deck file and the failing field."""


@dataclass(frozen=True)
class Fields:
    """The keys allowed at one level of the deck: those it must have and those it may have."""

    required: frozenset[str]
    optional: frozenset[str] = frozenset()

    @property
    def allowed(self) -> frozenset[str]:
        return self.required | self.optional


DECK_FIELDS = Fields(required=frozenset({"meta", "slides"}))
META_FIELDS = Fields(required=frozenset({"title"}), optional=frozenset({"style"}))
# Every field of a slide is a string except `pattern`, which selects one of these layouts.
PATTERN_FIELDS: dict[str, Fields] = {
    "cover": Fields(
        required=frozenset({"title"}),
        optional=frozenset({"kicker", "subtitle", "byline"}),
    ),
}
KNOWN_PATTERNS = tuple(sorted(PATTERN_FIELDS))


@dataclass(frozen=True)
class Meta:
    title: str
    style: str  # the starting style, a name from the brand registry


@dataclass(frozen=True)
class CoverSlide:
    title: str
    kicker: str | None = None
    subtitle: str | None = None
    byline: str | None = None
    pattern: str = "cover"


@dataclass(frozen=True)
class Deck:
    meta: Meta
    slides: tuple[CoverSlide, ...]
