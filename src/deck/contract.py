"""Layout contracts: each layout template declares its own fields once, in a YAML block inside
an HTML comment at its top. They become a SlideBase subclass through the one type table. Finding
and loading the layout folders is src/deck/layouts.py."""

import operator
import re
from dataclasses import dataclass
from functools import reduce
from typing import Annotated, Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, create_model

from src.deck import rules
from src.deck.structure import (
    REF,
    TYPES,
    DefinitionError,
    RequiredText,
    SlideBase,
)

# The backdrops the page draws behind a slide (src/html/deck.css), one of which every layout
# names in its contract header.
BACKDROPS: tuple[str, ...] = ("grid", "glow", "deep", "beam", "plain")
_HEADER_KEYS = ("fields", "backdrop", "budget", "fit", "footer")

_HEADER = re.compile(r"\A<!-- contract\n(?P<yaml>.*?)\n-->\n", re.DOTALL)
# Type forms built at load time from a contract's data, so typed as Any for the checker.
_LITERAL: Any = Literal


def _optional(annotation: Any) -> Any:
    return annotation | None


_KEY_KEYS = frozenset(
    {"type", "required", "values", "items", "min", "max", "use", *rules.RULE_KEYS}
)
# A key of a record (`keys` or `items` as a table) declares its kind as a field does, a nested
# list of its own included, but no records of records.
_FIELD_KEYS = _KEY_KEYS | {"name", "keys"}


@dataclass(frozen=True)
class Contract:
    """What a template's header declares: its fields, the backdrop the page draws behind its
    slides (one of BACKDROPS) and, for a dense layout, its own word budget (ADR-004); ``None``
    when it declares none. ``fit`` maps a number field to the most characters its shown number
    (src/deck/numbers.py) may hold, so it fits its layout. ``footer`` is false for a layout
    whose slides never carry the signature line (the header's ``footer: false``)."""

    fields: list[dict[str, Any]]
    budget: int | None
    fit: dict[str, int]
    backdrop: str
    footer: bool = True


def split_contract(name: str, text: str) -> tuple[Contract, str]:
    """The contract a template declares and the template without its contract header."""
    match = _HEADER.match(text)
    if match is None:
        raise DefinitionError(f"{name}: no contract header (<!-- contract ... -->)")
    try:
        header = yaml.safe_load(match["yaml"])
    except yaml.YAMLError as err:
        raise DefinitionError(f"{name}: contract header is not valid YAML") from err
    if not isinstance(header, dict) or "fields" not in header:
        raise DefinitionError(f"{name}: contract header must hold 'fields'")
    if set(header) - set(_HEADER_KEYS):
        raise DefinitionError(
            f"{name}: contract header may hold only "
            + ", ".join(f"'{key}'" for key in _HEADER_KEYS)
        )
    fields, budget = header["fields"], header.get("budget")
    if not isinstance(fields, list) or not all(isinstance(f, dict) for f in fields):
        raise DefinitionError(f"{name}: contract 'fields' must be a list of mappings")
    if budget is not None and (type(budget) is not int or budget < 1):
        raise DefinitionError(f"{name}: contract 'budget' must be a word count")
    fit = _fit(name, fields, header.get("fit", {}))
    if header.get("backdrop") not in BACKDROPS:
        raise DefinitionError(
            f"{name}: contract 'backdrop' must be one of " + ", ".join(BACKDROPS)
        )
    if header.get("footer", False) is not False:
        raise DefinitionError(
            f"{name}: contract 'footer' may only be false (the slide draws no signature line)"
        )
    contract = Contract(fields, budget, fit, header["backdrop"], "footer" not in header)
    return contract, text[match.end() :]


def _fit(name: str, fields: list[dict[str, Any]], fit: Any) -> dict[str, int]:
    """The ``fit`` a header declares: each named field a declared ``number``, each limit a
    character count."""
    if not isinstance(fit, dict):
        raise DefinitionError(
            f"{name}: contract 'fit' must map number fields to counts"
        )
    numbers = {f.get("name") for f in fields if f.get("type") == "number"}
    for key, limit in fit.items():
        if key not in numbers:
            raise DefinitionError(
                f"{name}: contract 'fit' names '{key}', which is not a number field"
            )
        if type(limit) is not int or limit < 1:
            raise DefinitionError(
                f"{name}: contract 'fit' of '{key}' must be a character count"
            )
    return fit


def layout_model(
    name: str,
    fields: list[dict[str, Any]],
    budget: int | None = None,
    fit: dict[str, int] | None = None,
    backdrop: str = SlideBase.backdrop,
) -> type[SlideBase]:
    """The model for slides of layout ``name``: the common fields plus its own, carrying the
    contract's cross-field rules, its word budget, the character limits of its numbers and
    its backdrop."""
    definitions: dict[str, Any] = {}
    for spec in fields:
        field = _field_name(name, spec)
        definitions[field] = _definition(name, field, spec)
    model = create_model(f"{_camel(name)}Slide", __base__=SlideBase, **definitions)
    model.layout_rules = rules.collect(name, fields)
    model.word_budget = budget
    model.number_fit = fit or {}
    model.backdrop = backdrop
    return model


def contract_model(name: str, contract: Contract) -> type[SlideBase]:
    """The model for slides of layout ``name`` from all its ``contract`` declares, whether its
    slides carry the signature line included."""
    model = layout_model(
        name, contract.fields, contract.budget, contract.fit, contract.backdrop
    )
    model.draws_footer = contract.footer
    return model


def _camel(*parts: str) -> str:
    words = re.split(r"[^A-Za-z0-9]", ".".join(parts))
    return "".join(w.capitalize() for w in words)


def _field_name(layout: str, spec: dict[str, Any]) -> str:
    unknown = sorted(str(k) for k in spec if k not in _FIELD_KEYS)
    if unknown:
        raise DefinitionError(f"{layout}: unknown contract key '{unknown[0]}'")
    field = spec.get("name")
    if not isinstance(field, str) or not field:
        raise DefinitionError(f"{layout}: every contract field needs a name")
    if field in SlideBase.model_fields:
        raise DefinitionError(
            f"{layout}: field '{field}' is a common slide field; a layout may not redeclare it"
        )
    if not isinstance(spec.get("use"), str):
        raise DefinitionError(f"{layout}: field '{field}' needs a 'use' text")
    return field


def _definition(layout: str, field: str, spec: dict[str, Any]) -> tuple[Any, Any]:
    required = spec.get("required", False)
    if not isinstance(required, bool):
        raise DefinitionError(f"{layout}: '{field}' required must be true or false")
    annotation = _annotation(layout, field, spec, required)
    use = spec.get("use")
    info = Field(description=use) if required else Field(None, description=use)
    return (annotation if required else _optional(annotation), info)


def _annotation(layout: str, field: str, spec: dict[str, Any], required: bool) -> Any:
    type_name = spec.get("type")
    if not isinstance(type_name, str):
        raise DefinitionError(f"{layout}: '{field}' needs a type")
    names = [n.strip() for n in type_name.split("|")]
    unknown = [n for n in names if n not in TYPES]
    if unknown:
        raise DefinitionError(f"{layout}: '{field}' has unknown type '{unknown[0]}'")
    if "values" in spec:
        values = spec["values"]
        if not isinstance(values, list) or not values:
            raise DefinitionError(
                f"{layout}: '{field}' values must be a non-empty list"
            )
        return _LITERAL[tuple(values)]
    if "keys" in spec and "map" not in names:
        raise DefinitionError(f"{layout}: '{field}' has keys but is not a map")
    listed = [k for k in ("items", "min", "max") if k in spec]
    if listed and "list" not in names and (names != ["int"] or "items" in listed):
        raise DefinitionError(f"{layout}: '{field}' has {listed[0]} but is not a list")
    parts = [_part(layout, field, n, spec, required) for n in names]
    return reduce(operator.or_, parts)


def _part(
    layout: str, field: str, type_name: str, spec: dict[str, Any], required: bool
) -> Any:
    if type_name == "map" and "keys" in spec:
        return _keys_model(layout, field, spec["keys"])
    if type_name == "list":
        return _list(layout, field, spec, required)
    if type_name == "int" and ("min" in spec or "max" in spec):
        low, high = _bounds(layout, field, spec, "min and max must be counts")
        return Annotated[TYPES["int"], Field(ge=low, le=high)]
    text = RequiredText if type_name == "str" and required else TYPES[type_name]
    # A name that refers to an item of another field is not shown as words.
    return Annotated[text, REF] if type_name == "str" and "in" in spec else text


def _bounds(
    layout: str, field: str, spec: dict[str, Any], what: str
) -> tuple[int | None, int | None]:
    low, high = (spec.get(k) for k in ("min", "max"))
    for bound in (low, high):
        if bound is not None and (type(bound) is not int or bound < 0):
            raise DefinitionError(f"{layout}: '{field}' {what}")
    if low is not None and high is not None and low > high:
        raise DefinitionError(f"{layout}: '{field}' min is above max")
    return low, high


def _list(layout: str, field: str, spec: dict[str, Any], required: bool) -> Any:
    """A list of anything, of text (``items: str``), of whole numbers (``items: int``), of
    numbers (``items: number``, such as the points of a line) or of records (``items`` a key table), with its item count bounded by ``min`` and ``max``; a
    required list holds at least one. A ``grid`` holds rows of records or empty places."""
    items = spec.get("items")
    if items is None:
        item: Any = Any
    elif items in ("str", "int", "number"):
        item = TYPES[items]
    elif isinstance(items, dict):
        item = _keys_model(layout, field, items)
    else:
        raise DefinitionError(
            f"{layout}: '{field}' items must be str, int, number or a key table"
        )
    if "grid" in spec:
        item = list[item | None]
    low, high = _bounds(layout, field, spec, "min and max must be counts")
    if required:
        low = max(low or 0, 1)
    bounds: dict[str, Any] = {"min_length": low, "max_length": high}
    if low is None and high is None:
        return list[item]
    return Annotated[
        list[item], Field(**{k: v for k, v in bounds.items() if v is not None})
    ]


def _keys_model(layout: str, field: str, keys: Any) -> type[BaseModel]:
    """A record: every key optional text (a list of names), or each key typed (a table)."""
    if isinstance(keys, list) and all(isinstance(k, str) for k in keys):
        table: dict[str, Any] = {k: {"type": "str"} for k in keys}
    elif isinstance(keys, dict) and all(isinstance(v, dict) for v in keys.values()):
        table = keys
    else:
        raise DefinitionError(
            f"{layout}: '{field}' keys must be a list of names or a key table"
        )
    fields: dict[str, Any] = {}
    for key, spec in table.items():
        unknown = sorted(str(k) for k in spec if k not in _KEY_KEYS)
        if unknown:
            raise DefinitionError(
                f"{layout}: unknown contract key '{unknown[0]}' in '{field}.{key}'"
            )
        fields[str(key)] = _definition(layout, f"{field}.{key}", spec)
    return create_model(
        _camel(layout, field), __config__=ConfigDict(extra="forbid"), **fields
    )
