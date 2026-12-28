"""The strict deck check (ADR-006): every slide against the common fields plus its layout's,
its contract's cross-field rules, the shared title-length rule on its title and subtitle, and
its word budget (ADR-004), which counts the words the layout shows. ``check_deck`` is pure: it reads the mapping a loader returned and the layout
models."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal, get_args, get_origin

from pydantic import BaseModel, ValidationError
from pydantic_core import ErrorDetails

from src.deck import rule_checks
from src.deck.findings import At, Finding
from src.deck.journey import check_journey
from src.deck.numbers import shown_number
from src.deck.structure import LINK, REF, DeckMeta, SlideBase, describe, unwrap
from src.deck.titles import MAX_TITLE_WORDS, title_problems, word_count
from src.styles.retired import RETIRED_STYLES

_TOP = ("meta", "slides")
_EMPTY: tuple[Any, ...] = (None, "", [])

_DECK = At(0, "deck")
# The fields the title-length rule reads, where the layout declares them (as the preflight).
_TITLE_FIELDS = ("title", "subtitle")


def check_deck(deck: Any, layouts: Mapping[str, type[SlideBase]]) -> list[Finding]:
    """Every finding in ``deck``; an empty list means the deck follows its definition."""
    if not isinstance(deck, Mapping):
        return [_DECK.finding("deck", "bad-type", "map")]
    findings = [_DECK.finding(str(k), "unknown-field") for k in deck if k not in _TOP]
    findings += [
        _DECK.finding(k, "missing-field") for k in _TOP if deck.get(k) in _EMPTY
    ]
    meta = deck.get("meta")
    if meta not in _EMPTY and not isinstance(meta, Mapping):
        findings.append(_DECK.finding("meta", "bad-type", "map"))
    elif isinstance(meta, Mapping):
        findings += _fields(DeckMeta, meta, At(0, "meta"))
        style = meta.get("style")
        if isinstance(style, str) and style in RETIRED_STYLES:
            renamed = RETIRED_STYLES[style]
            findings.append(
                At(0, "meta").finding("style", "renamed-style", renamed, style)
            )
    slides = deck.get("slides")
    if slides not in _EMPTY and not isinstance(slides, list):
        findings.append(_DECK.finding("slides", "bad-type", "list"))
    elif isinstance(slides, list):
        for number, slide in enumerate(slides, 1):
            findings += _slide(slide, number, layouts)
    # Station names are deck-wide references, so they are checked once the deck holds.
    return findings or check_journey(deck["meta"], deck["slides"])


def _slide(
    slide: Any, number: int, layouts: Mapping[str, type[SlideBase]]
) -> list[Finding]:
    at = At(number, f"slide {number}")
    if not isinstance(slide, Mapping):
        return [at.finding("slide", "bad-type", "map")]
    pattern = slide.get("pattern")
    if not isinstance(pattern, str) or pattern not in layouts:
        known = ", ".join(sorted(layouts))
        problem = (
            "'pattern' is required"
            if pattern is None
            else f"unknown pattern {pattern!r}"
        )
        return [at.finding("pattern", "unknown-pattern", known, problem)]
    model, at = layouts[pattern], At(number, f"{at.label} ({pattern})")
    return _fields(model, slide, at) or _rules(model, slide, at)


def _rules(model: type[SlideBase], slide: Mapping[Any, Any], at: At) -> list[Finding]:
    """What the types cannot say, on a slide whose types passed: the contract's cross-field
    rules, the shared title-length rule on its title and subtitle (ADR-006), its layout's own
    word budget (ADR-004), then each number that must fit."""
    instance = model.model_validate(slide)
    findings = [
        at.finding(p.field, p.code, p.expected, p.extra)
        for p in rule_checks.check(model.layout_rules, instance.model_dump())
    ]
    for name in _TITLE_FIELDS:
        text = getattr(instance, name, None) if name in model.model_fields else None
        if isinstance(text, str) and "too-long" in title_problems(text):
            findings.append(
                at.finding(
                    name, "title-too-long", str(MAX_TITLE_WORDS), word_count(text)
                )
            )
    words = visible_words(instance)
    if model.word_budget is not None and words > model.word_budget:
        findings.append(
            at.finding("slide", "over-budget", str(model.word_budget), words)
        )
    for field, limit in model.number_fit.items():
        number = getattr(instance, field)
        if number is None:
            continue
        shown = shown_number(
            number,
            getattr(instance, "decimals", None),
            getattr(instance, "prefix", None),
            getattr(instance, "suffix", None),
        )
        if len(shown) > limit:
            findings.append(at.finding(field, "too-long", str(limit), len(shown)))
    return findings


@dataclass(frozen=True)
class _Spot:
    """Where an error points: its path label, the type declared there (None for a field the
    model does not declare) and whether that place is required."""

    label: str
    annotation: Any
    required: bool


def _fields(model: type[BaseModel], data: Mapping[Any, Any], at: At) -> list[Finding]:
    try:
        model.model_validate(data)
    except ValidationError as err:
        groups: dict[str, tuple[_Spot, list[ErrorDetails]]] = {}
        for error in err.errors():
            spot = _spot(model, error["loc"])
            groups.setdefault(spot.label, (spot, []))[1].append(error)
        # A union reports one error per branch; a branch of the wrong kind says nothing.
        return [
            _classify(
                spot, [e for e in group if not e["type"].endswith("_type")] or group, at
            )
            for spot, group in groups.values()
        ]
    return []


def _spot(model: type[BaseModel], loc: tuple[int | str, ...]) -> _Spot:
    """Follow ``loc`` through lists and records to the deepest place the model declares.
    A field of several kinds (``str|map``) is judged as a whole, as its branches differ."""
    name = str(loc[0])
    info = model.model_fields.get(name)
    if info is None:
        return _Spot(name, None, False)
    spot = _Spot(name, info.rebuild_annotation(), info.is_required())
    for part in loc[1:]:
        kind, _ = unwrap(spot.annotation)
        if isinstance(part, int) and get_origin(kind) is list:
            spot = _Spot(f"{spot.label}[{part + 1}]", get_args(kind)[0], True)
        elif _is_record(kind) and part in kind.model_fields:
            key = kind.model_fields[str(part)]
            spot = _Spot(
                f"{spot.label}.{part}", key.rebuild_annotation(), key.is_required()
            )
        else:
            break
    return spot


def _is_record(kind: Any) -> bool:
    return isinstance(kind, type) and issubclass(kind, BaseModel)


def _classify(spot: _Spot, group: list[ErrorDetails], at: At) -> Finding:
    error = group[0]
    if spot.annotation is None:
        return at.finding(spot.label, "unknown-field")
    expected = describe(spot.annotation)
    if spot.required and (error["type"] == "missing" or error["input"] in _EMPTY):
        return at.finding(spot.label, "missing-field", expected)
    if all(e["type"] == "extra_forbidden" for e in group):
        keys = ", ".join(f"'{e['loc'][-1]}'" for e in group)
        return at.finding(spot.label, "unknown-key", extra=keys)
    if error["type"] in ("too_short", "too_long"):
        return at.finding(spot.label, "bad-count", _count(spot.annotation))
    if len(group) == 1 and error["type"] in _BOUNDS:
        bound = _BOUNDS[error["type"]]
        limit = error.get("ctx", {})[bound[0]]
        return at.finding(spot.label, "bad-value", f"{bound[1]} {limit}")
    if len(group) == 1 and error["type"] == "literal_error":
        return at.finding(spot.label, "bad-value", expected)
    if len(group) == 1 and error["type"] == "value_error":
        return at.finding(spot.label, "bad-value", str(error.get("ctx", {})["error"]))
    return at.finding(spot.label, "bad-type", expected)


# A whole number outside its contract bounds: the pydantic error, its limit and the words.
_BOUNDS = {
    "greater_than_equal": ("ge", "at least"),
    "less_than_equal": ("le", "at most"),
}


def _count(annotation: Any) -> str:
    """The item count a list allows, in words: ``2 to 6 items``, ``at most 5 items``."""
    limits: dict[str, int] = {}
    for meta in unwrap(annotation)[1]:
        for item in getattr(meta, "metadata", [meta]):
            for name in ("min_length", "max_length"):
                if getattr(item, name, None) is not None:
                    limits[name] = getattr(item, name)
    low, high = limits.get("min_length"), limits.get("max_length")
    if low is not None and high is not None:
        return f"{low} to {high} items"
    if high is not None:
        return f"at most {high} items"
    return f"at least {low} items"


def visible_words(slide: SlideBase) -> int:
    """Words in the slide's layout fields: text, list-of-text items and the text keys of
    records, in nested lists too. Numbers, integers, booleans, choices, link targets and
    references to another field's items are not words, empty places count none, and the
    common slide fields (notes, source, owner …) are not shown by the layout."""
    fields = type(slide).model_fields
    return sum(
        _words(getattr(slide, name), info.rebuild_annotation())
        for name, info in fields.items()
        if name not in SlideBase.model_fields
    )


def _words(value: Any, annotation: Any) -> int:
    kind, metadata = unwrap(annotation)
    if LINK in metadata or REF in metadata or get_origin(kind) is Literal:
        return 0
    if isinstance(value, str):
        return word_count(value)
    if isinstance(value, BaseModel):
        record = type(value).model_fields
        return sum(
            _words(getattr(value, k), f.rebuild_annotation()) for k, f in record.items()
        )
    if isinstance(value, list):
        item = get_args(kind)[0] if get_origin(kind) is list else Any
        return sum(_words(v, item) for v in value)
    if isinstance(value, dict):
        return sum(_words(v, Any) for v in value.values())
    return 0
