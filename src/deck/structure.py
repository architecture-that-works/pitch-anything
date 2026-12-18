"""The one definition of a deck's structure (ADR-006): the shared field types, the deck meta
and common slide models, and the type table layout contracts are read through. Pure."""

from dataclasses import dataclass
from types import UnionType
from typing import Annotated, Any, ClassVar, Literal, Union, get_args, get_origin

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    Strict,
    StrictBool,
    StrictInt,
    WithJsonSchema,
    field_validator,
)


class DeckError(Exception):
    """A deck that cannot be read; the message names the deck file and the cause."""


class DefinitionError(Exception):
    """A structure definition that cannot load, such as a layout contract that is malformed
    or redeclares a common slide field."""


def _scalar_text(value: Any) -> Any:
    """A YAML number is text too (``title: 2026``); a bool is left to fail as a string."""
    if isinstance(value, int | float) and not isinstance(value, bool):
        return str(value)
    return value


_TEXT_SCHEMA: dict[str, Any] = {"type": ["string", "number"]}

# A string field: accepts str, int and float, never bool, and holds the value as str.
Text = Annotated[str, BeforeValidator(_scalar_text), WithJsonSchema(_TEXT_SCHEMA)]
# A required string field: empty text counts as missing.
RequiredText = Annotated[
    str,
    BeforeValidator(_scalar_text),
    Field(min_length=1),
    WithJsonSchema({**_TEXT_SCHEMA, "minLength": 1}),
]
Number = Annotated[float, Strict()]

_SCHEMES = ("http://", "https://", "mailto:", "#")


def _safe_link(value: str) -> str:
    """A link the page may follow: never a ``javascript:`` or other script-running target."""
    if not value.startswith(_SCHEMES):
        raise ValueError("a link starting with http://, https://, mailto: or #")
    return value


# Marks text that is a link target: rendered into an href, never shown as words.
LINK = "link"
Url = Annotated[
    str,
    BeforeValidator(_scalar_text),
    AfterValidator(_safe_link),
    LINK,
    WithJsonSchema({"type": "string", "pattern": "^(https?://|mailto:|#)"}),
]

# Marks text that names an item of another field (a contract key with ``in``): a reference,
# shown through the item it names, never counted as words of its own.
REF = "ref"

Purpose = Literal[
    "hook",
    "keynote",
    "story",
    "briefing",
    "decision",
    "comparison",
    "analysis",
    "project-summary",
    "reference",
]
# Each purpose's word budget for one slide (ADR-004), from the prototype's purposes table.
WORD_BUDGETS: dict[Purpose, int] = {
    "hook": 12,
    "keynote": 12,
    "story": 35,
    "briefing": 70,
    "decision": 80,
    "comparison": 130,
    "analysis": 150,
    "project-summary": 170,
    "reference": 250,
}
Status = Literal["draft", "review", "final"]
Profile = Literal["exec-brief", "stage-keynote"]

# The type names a layout contract may use, each mapped to the shared type it means. A
# contract narrows a `list` with `items`, `min` and `max`, and ties fields together with the
# rules of src/deck/rules.py.
TYPES: dict[str, Any] = {
    "str": Text,
    "int": StrictInt,
    "number": Number,
    "bool": StrictBool,
    "list": list[Any],
    "map": dict[Text, Any],
    "url": Url,
}

_STRICT = ConfigDict(extra="forbid")


class Source(BaseModel):
    """Where a slide's facts come from."""

    model_config = _STRICT

    text: Text | None = Field(None, description="what the source is")
    url: Text | None = Field(None, description="where to find it")
    date: Text | None = Field(None, description="when it was published or read")


TrackerState = Literal["passed", "current", "upcoming"]


class Station(BaseModel):
    """One station of the talk's journey."""

    model_config = _STRICT

    name: RequiredText = Field(
        description="the station's name; a slide's `station` names it"
    )
    line: Text | None = Field(None, description="one line about the station")


class Journey(BaseModel):
    """The talk's stations in order and the picture that draws them (overview and tracker)."""

    model_config = _STRICT

    stations: Annotated[list[Station], Field(min_length=3, max_length=6)] = Field(
        description="the stations, from the widest context to the listener"
    )
    picture: Literal["nested", "line"] = Field(
        description="frames inside frames, or a line such as a route or a timeline"
    )

    @field_validator("stations")
    @classmethod
    def _unique(cls, stations: list[Station]) -> list[Station]:
        if len({s.name for s in stations}) != len(stations):
            raise ValueError("unique by name")
        return stations

    @property
    def names(self) -> list[str]:
        return [s.name for s in self.stations]

    def states(self, current: str) -> list[tuple[Station, TrackerState]]:
        """Each station with its tracker state on a slide of station ``current``."""
        at = self.names.index(current)
        return [
            (s, "passed" if i < at else "current" if i == at else "upcoming")
            for i, s in enumerate(self.stations)
        ]


class DeckMeta(BaseModel):
    """The deck's own fields, under `meta`."""

    model_config = _STRICT

    title: RequiredText = Field(description="the deck's title, also the page title")
    lang: Text | None = Field(None, description="the language of the deck's text")
    author: Text | None = Field(None, description="who wrote the deck")
    date: Text | None = Field(None, description="when the deck is given")
    event: Text | None = Field(None, description="where the deck is given")
    purpose: Purpose | None = Field(None, description="why this deck exists")
    profile: Profile | None = Field(None, description="delivery mode")
    style: Text | None = Field(
        None,
        description="the starting style, a style name from src/styles/styles.yaml or a "
        "loaded brand pack (default: the start_style setting, else the registry's default)",
    )
    journey: Journey | None = Field(
        None,
        description="the talk's stations and picture, for the overview and tracker",
    )
    footer: Text | Literal[False] | None = Field(
        None,
        description="the signature line at the foot of content slides, in every style: "
        "it replaces a brand pack's line; false hides the line on every slide",
    )


class SlideBase(BaseModel):
    """The fields every slide shares; each layout adds its own fields to these."""

    model_config = _STRICT
    # Set on each layout's model from its contract: its cross-field rules (src/deck/rules.py,
    # checked by src/deck/rule_checks.py), its own word budget, None when it declares none, and
    # the most characters each number field's shown number may hold (its contract's `fit`),
    # and the backdrop the page draws behind it (its contract's `backdrop`; none until set),
    # and whether the page draws the signature line at its foot (false in its contract's
    # `footer`: the cover, the hook and the closing slide).
    layout_rules: ClassVar[tuple[Any, ...]] = ()
    word_budget: ClassVar[int | None] = None
    number_fit: ClassVar[dict[str, int]] = {}
    backdrop: ClassVar[str] = "plain"
    draws_footer: ClassVar[bool] = True

    pattern: str = Field(description="the layout (src/layouts/<name>/<name>.html)")
    id: Text | None = Field(None, description="stable id for links")
    purpose: Purpose | None = Field(
        None, description="why this slide exists (overrides meta.purpose)"
    )
    takeaway: Text | None = Field(
        None, description="the one sentence the audience must keep"
    )
    source: Text | Source | None = Field(
        None, description="where its facts come from: a string or {text, url, date}"
    )
    status: Status | None = Field(None, description="how ready the slide is")
    owner: Text | None = Field(None, description="who answers for the content")
    updated: Text | None = Field(
        None, description="date the content was last checked (YYYY-MM-DD)"
    )
    tags: list[Text] | None = Field(None, description="free tags for search and reuse")
    notes: Text | None = Field(None, description="speaker notes, never on screen")
    profile: Profile | None = Field(
        None, description="delivery mode for this slide (overrides meta.profile)"
    )
    station: Text | None = Field(
        None, description="the journey station this slide belongs to (meta.journey)"
    )
    footer: Literal[False] | None = Field(
        None, description="false hides the signature line on this slide"
    )


@dataclass(frozen=True)
class Deck:
    """A deck that passed the check: its meta and one typed model per slide."""

    meta: DeckMeta
    slides: tuple[SlideBase, ...]


_NAMES: dict[Any, str] = {
    str: "string",
    int: "integer",
    float: "number",
    bool: "boolean",
    list: "list",
    dict: "map",
}


def unwrap(annotation: Any) -> tuple[Any, list[Any]]:
    """The type under ``Optional`` and ``Annotated`` layers, with the metadata they carried.
    A union of two or more kinds is returned as it is."""
    metadata: list[Any] = []
    while True:
        if get_origin(annotation) is Annotated:
            metadata += get_args(annotation)[1:]
            annotation = get_args(annotation)[0]
            continue
        if get_origin(annotation) in (Union, UnionType):
            kinds = [a for a in get_args(annotation) if a is not type(None)]
            if len(kinds) == 1:
                annotation = kinds[0]
                continue
        return annotation, metadata


def describe(annotation: Any) -> str:
    """The type a field expects, in words: ``string``, ``one of a, b``, ``string or map``."""
    origin = get_origin(annotation)
    if origin is Annotated:
        return describe(get_args(annotation)[0])
    if origin is Literal:
        return "one of " + ", ".join(str(v) for v in get_args(annotation))
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return "map"
    if origin is list and get_args(annotation) != (Any,):
        return "list of " + describe(get_args(annotation)[0])
    if origin in _NAMES:
        return _NAMES[origin]
    args = [a for a in get_args(annotation) if a is not type(None)]
    if args:
        return " or ".join(describe(a) for a in args)
    return _NAMES.get(annotation, str(annotation))
