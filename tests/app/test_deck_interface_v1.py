"""Version 1 of the deck interface holds: nothing a deck of today relies on disappears or
tightens; anything may be added.

``fixtures/interface/v1/`` is the frozen record: ``deck.yaml``, a copy of the default deck, and
``snapshot.json``, the whole interface as one JSON Schema (``live``). Its word budgets and
``fit`` limits are the maximums ``maxWords`` and ``maxFit``, and each list of names is an
``enum``, so one rule (``breaks``) finds every kind of break. It was written once with
``json.dumps(live(), sort_keys=True)``; no code regenerates it, and a version 2 is a new folder."""

import argparse
import json
import math
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from src.cli import build_output, parser
from src.deck.layouts import load_layouts, models
from src.deck.library import load_library
from src.deck.loader import read_deck, start_style, to_deck
from src.deck.structure import WORD_BUDGETS, DeckMeta
from src.deck.uses import resolve_and_check
from src.files import FileSystem
from src.html.media import resolve_media
from src.styles.packs import load_registry

pytestmark = pytest.mark.unit

FROZEN = Path(__file__).parent / "fixtures" / "interface" / "v1"
MAXIMUMS = ("maxItems", "maxLength", "maximum", "maxWords", "maxFit")
MINIMUMS = ("minItems", "minLength", "minimum")
Schema = dict[str, Any]


def live() -> Schema:
    """The interface as the code offers it now, as one schema."""
    files = FileSystem()
    layouts: Schema = {}
    for name, model in models(load_layouts(files)).items():
        layouts[name] = model.model_json_schema()
        if model.word_budget is not None:
            layouts[name]["maxWords"] = model.word_budget
        for field, chars in model.number_fit.items():
            layouts[name]["properties"][field]["maxFit"] = chars
    verbs = next(
        a for a in parser()._actions if isinstance(a, argparse._SubParsersAction)
    )
    parts = {
        "meta": DeckMeta.model_json_schema(),
        "layouts": {"properties": layouts},
        "purposes": {
            "properties": {p: {"maxWords": n} for p, n in WORD_BUDGETS.items()}
        },
        "styles": {"enum": load_registry(files, []).names()},
        "default_slides": {"enum": sorted(load_library(files))},
        "verbs": {"enum": sorted(verbs.choices)},
    }
    return {"properties": parts}


def breaks(old: Schema, new: Schema, at: str = "", defs: Any = ({}, {})) -> list[str]:
    """Every way ``new`` refuses what ``old`` accepted; an addition is never one."""
    defs = old.get("$defs", defs[0]), new.get("$defs", defs[1])
    old, new = _resolve(old, defs[0]), _resolve(new, defs[1])
    out = _limits(old, new, at)
    if "anyOf" in old or "anyOf" in new:
        for branch in old.get("anyOf", [old]):
            tries = [breaks(branch, n, at, defs) for n in new.get("anyOf", [new])]
            out += min(tries, key=len)
        return list(dict.fromkeys(out))
    out += _values(old, new, at)
    required = set(new.get("required", [])) - set(old.get("required", []))
    out += [f"{at}.{key}: now required" for key in sorted(required)]
    for key, sub in old.get("properties", {}).items():
        if key in new.get("properties", {}):
            out += breaks(sub, new["properties"][key], f"{at}.{key}", defs)
        else:
            out.append(f"{at}.{key}: removed")
    for key in ("items", "additionalProperties"):
        had, has = old.get(key, True), new.get(key)
        if isinstance(has, dict) and had is not False:
            out += breaks({} if had is True else had, has, at, defs)
    return out


def _resolve(node: Schema, defs: Schema) -> Schema:
    return defs[node["$ref"].split("/")[-1]] if "$ref" in node else node


def _limits(old: Schema, new: Schema, at: str) -> list[str]:
    lower = [k for k in MAXIMUMS if new.get(k, math.inf) < old.get(k, math.inf)]
    higher = [k for k in MINIMUMS if new.get(k, -math.inf) > old.get(k, -math.inf)]
    return [f"{at}: {k} {old.get(k)} -> {new[k]}" for k in lower + higher]


def _values(old: Schema, new: Schema, at: str) -> list[str]:
    """The types, choices, texts and other keys that ``new`` no longer accepts."""
    out = []
    for had, has in ((_types(old), _types(new)), (_choices(old), _choices(new))):
        lost = ", ".join(sorted(had - has)) or "any value"
        if has and (not had or had - has):
            out.append(f"{at}: no longer accepts {lost}")
    if new.get("pattern") not in (None, old.get("pattern")):
        out.append(f"{at}: other pattern")
    closed = [n.get("additionalProperties") is False for n in (old, new)]
    if closed == [False, True]:
        out.append(f"{at}: no other keys")
    return out


def _types(node: Schema) -> set[str]:
    kinds = node.get("type", [])
    kinds = {kinds} if isinstance(kinds, str) else set(kinds)
    return kinds | {"integer"} if "number" in kinds else kinds


def _choices(node: Schema) -> set[str]:
    return {
        json.dumps(v)
        for v in node.get("enum", [node["const"]] if "const" in node else [])
    }


def _frozen() -> Schema:
    return json.loads((FROZEN / "snapshot.json").read_text(encoding="utf-8"))


def _changed(at: str, change: Callable[[Schema], object]) -> list[str]:
    """The breaks after ``change`` to the frozen schema's node at the dotted name ``at``."""
    new = _frozen()
    node, defs = new, {}
    for key in at.split(".")[1:]:
        node = node["properties"][key]
        defs = node.get("$defs", defs)
        node = _resolve(node.get("items", node), defs)
    change(node)
    return breaks(_frozen(), new)


CARDS = ".layouts.cards.cards"
BREAKS: list[tuple[str, Callable[[Schema], object], str]] = [
    (".layouts", lambda n: n["properties"].pop("cards"), ".cards: removed"),
    (CARDS, lambda n: n["properties"].pop("tag"), ".tag: removed"),
    (CARDS, lambda n: n["required"].append("tag"), ".tag: now required"),
    (
        ".layouts.cards",
        lambda n: n["properties"]["cards"].update(maxItems=4),
        ".cards: maxItems 6 -> 4",
    ),
    (
        ".layouts.cards",
        lambda n: n["properties"]["cards"].update(minItems=3),
        ".cards: minItems 2 -> 3",
    ),
    (".layouts.cards", lambda n: n.update(maxWords=50), ": maxWords None -> 50"),
    (".layouts.bignum.value", lambda n: n.update(maxFit=8), ": maxFit 10 -> 8"),
    (".purposes.story", lambda n: n.update(maxWords=30), ": maxWords 35 -> 30"),
    (
        ".meta.profile",
        lambda n: n["anyOf"][0]["enum"].remove("exec-brief"),
        ': no longer accepts "exec-brief"',
    ),
    (".verbs", lambda n: n["enum"].remove("check"), ': no longer accepts "check"'),
    (
        ".meta.title",
        lambda n: n.update(type="string"),
        ": no longer accepts integer, number",
    ),
    (".meta.title", lambda n: n.update(pattern="^A"), ": other pattern"),
    (
        ".layouts.journey",
        lambda n: n["properties"]["lessons"]["anyOf"][0].update(
            additionalProperties=False
        ),
        ".lessons: no other keys",
    ),
    (
        ".layouts.journey",
        lambda n: n["properties"]["lessons"]["anyOf"][0].update(
            additionalProperties={"type": "string"}
        ),
        ".lessons: no longer accepts any value",
    ),
    (".meta.footer", lambda n: n["anyOf"].pop(1), ": no longer accepts boolean"),
]
WIDER: list[tuple[str, Callable[[Schema], object]]] = [
    (
        ".layouts",
        lambda n: n["properties"].update(new={"required": ["pattern"], "maxWords": 5}),
    ),
    (CARDS, lambda n: n["properties"].update(icon={"type": "string"})),
    (CARDS, lambda n: n["required"].clear()),
    (CARDS, lambda n: n.update(additionalProperties={"type": "string"})),
    (
        ".layouts.cards",
        lambda n: n["properties"]["cards"].update(maxItems=8, minItems=1),
    ),
    (".layouts.canvas.elements.x", lambda n: n.update(type="number")),
    (
        ".meta",
        lambda n: n["properties"].update(
            title={"anyOf": [n["properties"]["title"], {"type": "null"}]}
        ),
    ),
    (".verbs", lambda n: n["enum"].append("publish")),
]


@pytest.mark.parametrize(("at", "change", "found"), BREAKS)
def test_a_removal_or_tightening_is_one_break(at: str, change: Any, found: str) -> None:
    assert _changed(at, change) == [at + found]


@pytest.mark.parametrize(("at", "change"), WIDER)
def test_an_addition_or_widening_is_no_break(at: str, change: Any) -> None:
    assert _changed(at, change) == []


def test_the_live_interface_keeps_all_of_version_1() -> None:
    """Over the unit budget (1.5 s): it loads every layout and compares its whole schema."""
    assert breaks(_frozen(), live()) == []


def test_the_frozen_default_deck_passes_the_full_check() -> None:
    """The steps of ``pitch check``, as functions, so this stays a unit case."""
    files, path = FileSystem(), FROZEN / "deck.yaml"
    layouts = models(load_layouts(files))
    data, findings = resolve_and_check(
        read_deck(files, path), load_library(files), layouts
    )
    assert findings == []
    deck = to_deck(data, layouts)
    start_style(deck, load_registry(files, []), path)
    assert resolve_media(files, path, build_output(path, "deck.html"), deck)
