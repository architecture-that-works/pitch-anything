"""The checks of a layout contract's cross-field rules (ADR-006), on a slide whose types already
passed, dumped to plain data: one check per kind of rule ``src/deck/rules.py`` collects.

Pure: ``check`` reads the collected rules and the slide, and returns every broken rule."""

from collections.abc import Callable, Iterator, Mapping
from typing import Any

from src.deck.rules import ITEM, Kind, Path, Problem, Rule


def check(rules: tuple[Rule, ...], slide: Mapping[str, Any]) -> list[Problem]:
    """Every broken rule of ``slide``, in contract order."""
    problems: list[Problem] = []
    for rule in rules:
        for label, value in _walk(slide, rule.path, ""):
            problems += _CHECKS[rule.kind](rule, label, value, slide)
    return problems


def _walk(value: Any, path: Path, label: str) -> Iterator[tuple[str, Any]]:
    """Each value at ``path``, with its place as the check names it: ``cells[2][1].kind``.
    An absent value or an empty place has nothing to check."""
    if value is None:
        return
    if not path:
        yield label, value
        return
    step, rest = path[0], path[1:]
    if step == ITEM and isinstance(value, list):
        for number, item in enumerate(value, 1):
            yield from _walk(item, rest, f"{label}[{number}]")
    elif isinstance(step, str) and isinstance(value, Mapping):
        yield from _walk(value.get(step), rest, f"{label}.{step}" if label else step)


def _size(slide: Mapping[str, Any], field: str) -> int:
    return len(slide.get(field) or [])


def _in(rule: Rule, label: str, value: Any, slide: Mapping[str, Any]) -> list[Problem]:
    (field,) = rule.targets
    if value in (slide.get(field) or []):
        return []
    key = next((str(p) for p in reversed(rule.path) if p != ITEM), "")
    return [Problem(label, "unknown-ref", field, f"{key} '{value}'")]


def _within(
    rule: Rule, label: str, value: Any, slide: Mapping[str, Any]
) -> list[Problem]:
    (field,) = rule.targets
    count = _size(slide, field)
    if isinstance(value, int):
        if 1 <= value <= count:
            return []
        expected = f"must be a position in '{field}', 1 to {count}"
    else:
        if len(value) == 2 and 1 <= value[0] <= value[1] <= count:
            return []
        expected = f"must be a range [from, to] in '{field}', 1 to {count}"
    return [Problem(label, "out-of-range", expected)]


def _count(
    label: str, value: list[Any], slide: Mapping[str, Any], field: str
) -> list[Problem]:
    """A list that must hold one entry per item of the list field ``field``."""
    count = _size(slide, field)
    if len(value) == count:
        return []
    expected = f"must hold {count} entries, one per item of '{field}'"
    return [Problem(label, "out-of-range", expected)]


def _per(rule: Rule, label: str, value: Any, slide: Mapping[str, Any]) -> list[Problem]:
    return _count(label, value, slide, rule.targets[0])


def _grid_check(
    rule: Rule, label: str, value: Any, slide: Mapping[str, Any]
) -> list[Problem]:
    rows, columns = rule.targets
    problems = _count(label, value, slide, rows)
    for r, row in enumerate([] if problems else value, 1):
        place = f"{label}[{r}]"
        wrong = _count(place, row, slide, columns)
        problems += wrong or _spans(rule, place, row, _size(slide, columns))
    return problems


def _spans(rule: Rule, place: str, row: list[Any], columns: int) -> list[Problem]:
    problems: list[Problem] = []
    covered, by = 0, ""
    for c, entry in enumerate(row, 1):
        if covered and entry is not None:
            expected = f"must be empty: the span of '{by}' covers it"
            problems.append(Problem(f"{place}[{c}]", "out-of-range", expected))
        covered = max(covered - 1, 0)
        span = entry.get(rule.span) if rule.span and entry else None
        if span is None:
            continue
        if c + span - 1 > columns:
            expected = f"must end within the {columns} columns"
            problems.append(
                Problem(f"{place}[{c}].{rule.span}", "out-of-range", expected)
            )
        covered, by = span - 1, f"{place}[{c}]"
    return problems


def _one_of(
    rule: Rule, label: str, value: Any, slide: Mapping[str, Any]
) -> list[Problem]:
    # An empty text or list holds nothing: it would draw as neither of the keys.
    held = [k for k in rule.targets if value.get(k) not in (None, "", [])]
    if len(held) == 1:
        return []
    expected = "must hold exactly one of " + ", ".join(rule.targets)
    return [Problem(label, "out-of-range", expected)]


def _required_when(
    rule: Rule, label: str, value: Any, slide: Mapping[str, Any]
) -> list[Problem]:
    key, sibling, want = rule.targets
    chosen = value.get(sibling)
    if chosen is None or str(chosen) != want or value.get(key) not in (None, "", []):
        return []
    return [Problem(f"{label}.{key}" if label else key, "missing-field", "")]


def _unique(
    rule: Rule, label: str, value: Any, slide: Mapping[str, Any]
) -> list[Problem]:
    seen: list[Any] = []
    for item in value:
        if item in seen:
            return [Problem(label, "out-of-range", f"must not repeat '{item}'")]
        seen.append(item)
    return []


_CHECKS: dict[Kind, Callable[[Rule, str, Any, Mapping[str, Any]], list[Problem]]] = {
    "in": _in,
    "within": _within,
    "grid": _grid_check,
    "one_of": _one_of,
    "unique": _unique,
    "per": _per,
    "required_when": _required_when,
}
