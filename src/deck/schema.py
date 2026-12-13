"""The JSON Schema of a whole deck, built from the one structure definition. Pure: no I/O."""

from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel

from src.deck.library import Library
from src.deck.structure import DeckMeta, SlideBase
from src.deck.uses import KEY

DIALECT = "https://json-schema.org/draft/2020-12/schema"


def build_deck_schema(
    layouts: Mapping[str, type[SlideBase]], library: Library | None = None
) -> dict[str, Any]:
    """A draft 2020-12 schema: ``meta`` from DeckMeta, and a slide that is one of two shapes.
    A ``pattern`` slide has per pattern one if/then branch holding the common plus layout
    fields, their required list and no other properties. A ``use`` slide names a library
    entry and may set any field of that entry's layout, none required."""
    defs: dict[str, Any] = {}
    branches = [
        {
            "if": {"properties": {"pattern": {"const": name}}, "required": ["pattern"]},
            "then": _object(model, defs),
        }
        for name, model in sorted(layouts.items())
    ]
    pattern_slide = {
        "type": "object",
        "required": ["pattern"],
        "properties": {"pattern": {"enum": sorted(layouts)}},
        "allOf": branches,
    }
    schema: dict[str, Any] = {
        "$schema": DIALECT,
        "title": "pitch-anything deck",
        "type": "object",
        "required": ["meta", "slides"],
        "additionalProperties": False,
        "properties": {
            "meta": _object(DeckMeta, defs),
            "slides": {
                "type": "array",
                "minItems": 1,
                "items": {"oneOf": [pattern_slide, _use_slide(layouts, library, defs)]},
            },
        },
    }
    if defs:
        schema["$defs"] = defs
    return schema


def _use_slide(
    layouts: Mapping[str, type[SlideBase]],
    library: Library | None,
    defs: dict[str, Any],
) -> dict[str, Any]:
    """A slide naming a library entry: per entry one if/then branch allowing the fields of
    the entry's layout, all optional, and no other properties."""
    entries = {
        name: entry
        for name, entry in sorted((library or {}).items())
        if entry.layout in layouts
    }
    branches = []
    for name, entry in entries.items():
        then = _object(layouts[entry.layout], defs)
        then.pop("required", None)
        then["properties"][KEY] = {"const": name}
        branches.append(
            {
                "if": {"properties": {KEY: {"const": name}}, "required": [KEY]},
                "then": then,
            }
        )
    return {
        "type": "object",
        "required": [KEY],
        "properties": {KEY: {"enum": list(entries)}},
        "allOf": branches,
    }


def _object(model: type[BaseModel], defs: dict[str, Any]) -> dict[str, Any]:
    """The model's own schema, its ``$defs`` moved to the root (refs already point there)."""
    schema = model.model_json_schema()
    defs.update(schema.pop("$defs", {}))
    return schema
