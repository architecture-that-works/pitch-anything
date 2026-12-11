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

from src.deck.files import Reader
from src.deck.structure import TYPES, DefinitionError, RequiredText, SlideBase, Text

PATTERNS_DIR = Path(__file__).parent / "patterns"
_HEADER = re.compile(r"\A<!-- contract\n(?P<yaml>.*?)\n-->\n", re.DOTALL)
# Type forms built at load time from a contract's data, so typed as Any for the checker.
_LITERAL: Any = Literal


def _optional(annotation: Any) -> Any:
    return annotation | None


_FIELD_KEYS = frozenset({"name", "type", "required", "values", "keys", "use"})


@dataclass(frozen=True)
class Pattern:
    """One layout: the model a slide of it is checked against and its template body."""

    model: type[SlideBase]
    body: str


def split_contract(name: str, text: str) -> tuple[list[dict[str, Any]], str]:
    """The fields a template declares and the template without its contract header."""
    match = _HEADER.match(text)
    if match is None:
        raise DefinitionError(f"{name}: no contract header (<!-- contract ... -->)")
    try:
        header = yaml.safe_load(match["yaml"])
    except yaml.YAMLError as err:
        raise DefinitionError(f"{name}: contract header is not valid YAML") from err
    if not isinstance(header, dict) or set(header) != {"fields"}:
        raise DefinitionError(f"{name}: contract header must hold only 'fields'")
    fields = header["fields"]
    if not isinstance(fields, list) or not all(isinstance(f, dict) for f in fields):
        raise DefinitionError(f"{name}: contract 'fields' must be a list of mappings")
    return fields, text[match.end() :]


def layout_model(name: str, fields: list[dict[str, Any]]) -> type[SlideBase]:
    """The model for slides of layout ``name``: the common fields plus its own."""
    definitions: dict[str, Any] = {}
    for spec in fields:
        field = _field_name(name, spec)
        definitions[field] = _definition(name, field, spec)
    model_name = "".join(p.capitalize() for p in re.split(r"[^A-Za-z0-9]", name))
    return create_model(f"{model_name}Slide", __base__=SlideBase, **definitions)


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
    info = (
        Field(description=spec["use"])
        if required
        else Field(None, description=spec["use"])
    )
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
    parts = [_part(layout, field, n, spec, required) for n in names]
    return reduce(operator.or_, parts)


def _part(
    layout: str, field: str, type_name: str, spec: dict[str, Any], required: bool
) -> Any:
    if type_name == "map" and "keys" in spec:
        return _keys_model(layout, field, spec["keys"])
    if type_name == "str" and required:
        return RequiredText
    if type_name == "list" and required:
        return Annotated[TYPES["list"], Field(min_length=1)]
    return TYPES[type_name]


def _keys_model(layout: str, field: str, keys: Any) -> type[BaseModel]:
    if not isinstance(keys, list) or not all(isinstance(k, str) for k in keys):
        raise DefinitionError(f"{layout}: '{field}' keys must be a list of names")
    fields: dict[str, Any] = {k: (_optional(Text), None) for k in keys}
    name = f"{layout.capitalize()}{field.capitalize()}"
    return create_model(name, __config__=ConfigDict(extra="forbid"), **fields)


def load_patterns(reader: Reader, folder: Path = PATTERNS_DIR) -> dict[str, Pattern]:
    """Every layout in ``folder``: one ``<name>.html`` template each, contract first."""
    patterns: dict[str, Pattern] = {}
    for name in reader.list_names(folder, ".html"):
        fields, body = split_contract(name, reader.read_text(folder / f"{name}.html"))
        patterns[name] = Pattern(model=layout_model(name, fields), body=body)
    return patterns


def models(patterns: Mapping[str, Pattern]) -> dict[str, type[SlideBase]]:
    """The model of each layout, by name."""
    return {name: p.model for name, p in patterns.items()}
