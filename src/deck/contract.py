"""Layout contracts: each pattern template declares its own fields once, in a YAML block inside
an HTML comment at its top. They become a SlideBase subclass through the one type table."""

import operator
import re
from collections.abc import Mapping
from dataclasses import dataclass
from functools import reduce
from pathlib import Path
from typing import Annotated, Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, create_model

from src.deck import rules
from src.deck.files import Reader
from src.deck.structure import (
    REF,
    TYPES,
    DefinitionError,
    RequiredText,
    SlideBase,
)

PATTERNS_DIR = Path(__file__).parent / "patterns"
_HEADER = re.compile(r"\A<!-- contract\n(?P<yaml>.*?)\n-->\n", re.DOTALL)
_STYLE = re.compile(r"\n?<style>\n(?P<css>.*?)</style>\n?", re.DOTALL)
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
class Template:
    """A template body and the CSS its file carries in one ``<style>`` block, which the
    build collects into the page head instead of the slide."""

    body: str
    css: str


@dataclass(frozen=True)
class Pattern(Template):
    """One layout: its template and the model a slide of it is checked against."""

    model: type[SlideBase]


@dataclass(frozen=True)
class Contract:
    """What a template's header declares: its fields and, for a dense layout, its own word
    budget (ADR-004); ``None`` when it declares none."""

    fields: list[dict[str, Any]]
    budget: int | None = None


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
    if set(header) - {"fields", "budget"}:
        raise DefinitionError(
            f"{name}: contract header may hold only 'fields', 'budget'"
        )
    fields, budget = header["fields"], header.get("budget")
    if not isinstance(fields, list) or not all(isinstance(f, dict) for f in fields):
        raise DefinitionError(f"{name}: contract 'fields' must be a list of mappings")
    if budget is not None and (type(budget) is not int or budget < 1):
        raise DefinitionError(f"{name}: contract 'budget' must be a word count")
    return Contract(fields, budget), text[match.end() :]


def split_style(text: str) -> Template:
    """The template without its ``<style>`` block, and the CSS that block held."""
    match = _STYLE.search(text)
    if match is None:
        return Template(body=text, css="")
    return Template(body=text[: match.start()] + text[match.end() :], css=match["css"])


def layout_model(
    name: str, fields: list[dict[str, Any]], budget: int | None = None
) -> type[SlideBase]:
    """The model for slides of layout ``name``: the common fields plus its own, carrying the
    contract's cross-field rules and its word budget."""
    definitions: dict[str, Any] = {}
    for spec in fields:
        field = _field_name(name, spec)
        definitions[field] = _definition(name, field, spec)
    model = create_model(f"{_camel(name)}Slide", __base__=SlideBase, **definitions)
    model.layout_rules = rules.collect(name, fields)
    model.word_budget = budget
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
    """A list of anything, of text (``items: str``), of whole numbers (``items: int``) or of
    records (``items`` a key table), with its item count bounded by ``min`` and ``max``; a
    required list holds at least one. A ``grid`` holds rows of records or empty places."""
    items = spec.get("items")
    if items is None:
        item: Any = Any
    elif items in ("str", "int"):
        item = TYPES[items]
    elif isinstance(items, dict):
        item = _keys_model(layout, field, items)
    else:
        raise DefinitionError(
            f"{layout}: '{field}' items must be str, int or a key table"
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


def _templates(reader: Reader, folder: Path) -> dict[str, str]:
    return {
        n: reader.read_text(folder / f"{n}.html")
        for n in reader.list_names(folder, ".html")
    }


def load_patterns(reader: Reader, folder: Path = PATTERNS_DIR) -> dict[str, Pattern]:
    """Every layout in ``folder``: one ``<name>.html`` template each, contract first. A name
    starting with ``_`` is a partial that layouts include, not a layout."""
    patterns: dict[str, Pattern] = {}
    for name, text in _templates(reader, folder).items():
        if name.startswith("_"):
            continue
        declared, rest = split_contract(name, text)
        template = split_style(rest)
        model = layout_model(name, declared.fields, declared.budget)
        patterns[name] = Pattern(body=template.body, css=template.css, model=model)
    return patterns


def load_partials(reader: Reader, folder: Path = PATTERNS_DIR) -> dict[str, Template]:
    """The partials in ``folder`` (``_<name>.html``): shared markup layouts include."""
    return {
        name: split_style(text)
        for name, text in _templates(reader, folder).items()
        if name.startswith("_")
    }


def models(patterns: Mapping[str, Pattern]) -> dict[str, type[SlideBase]]:
    """The model of each layout, by name."""
    return {name: p.model for name, p in patterns.items()}
