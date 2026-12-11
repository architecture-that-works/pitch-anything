"""The JSON Schema of a whole deck, built from the one structure definition. Pure: no I/O."""

from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel

from src.deck.structure import DeckMeta, SlideBase

DIALECT = "https://json-schema.org/draft/2020-12/schema"


def build_deck_schema(
    patterns: Mapping[str, type[SlideBase]], meta_model: type[DeckMeta]
) -> dict[str, Any]:
    """A draft 2020-12 schema: ``meta`` from the deck meta model (its ``style`` one of the
    families that exist), and per pattern one if/then branch holding the common plus layout
    fields, their required list and no other properties."""
    defs: dict[str, Any] = {}
    branches = [
        {
            "if": {"properties": {"pattern": {"const": name}}, "required": ["pattern"]},
            "then": _object(model, defs),
        }
        for name, model in sorted(patterns.items())
    ]
    schema: dict[str, Any] = {
        "$schema": DIALECT,
        "title": "pitch-anything deck",
        "type": "object",
        "required": ["meta", "slides"],
        "additionalProperties": False,
        "properties": {
            "meta": _object(meta_model, defs),
            "slides": {
                "type": "array",
                "minItems": 1,
                "items": {
                    "type": "object",
                    "required": ["pattern"],
                    "properties": {"pattern": {"enum": sorted(patterns)}},
                    "allOf": branches,
                },
            },
        },
    }
    if defs:
        schema["$defs"] = defs
    return schema


def _object(model: type[BaseModel], defs: dict[str, Any]) -> dict[str, Any]:
    """The model's own schema, its ``$defs`` moved to the root (refs already point there)."""
    schema = model.model_json_schema()
    defs.update(schema.pop("$defs", {}))
    return schema
