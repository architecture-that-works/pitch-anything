"""The visible-word count of a slide (ADR-004): the words its layout shows on screen, read from
the layout's own field declarations. The purpose-based word budgets consume it."""

from typing import Any, Literal, get_args, get_origin

from pydantic import BaseModel

from src.deck.structure import LINK, REF, SlideBase, unwrap


def visible_words(slide: SlideBase) -> int:
    """Words in the slide's layout fields: text, list-of-text items and the text keys of
    records, in nested lists too. Numbers, integers, booleans, choices, link targets and
    references to another field's items are not words, empty places count none, and the
    common slide fields (notes, source, tags …) are not shown by the layout."""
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
        return len(value.split())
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
