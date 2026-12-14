"""Cross-field rules of a layout contract (ADR-006): the declarative keys that tie one field of a
slide to another, read once from the contract and checked on a slide that passed its types.

- ``in: <field>`` on a text key: its value is an item of the list field ``<field>``.
- ``within: <field>`` on an int key (a position) or a list of two ints (an inclusive range):
  1-based positions inside the list field ``<field>``, a range running from low to high.
- ``grid: {rows: <field>, columns: <field>}`` on a list field: one entry per item of ``rows``,
  each a list with one entry per item of ``columns``; an entry is null (an empty place) or a
  record of the field's ``items``.
- ``span: true`` on an int key of a grid's records: the columns the entry takes, its own
  included; the places it covers on its right must be null.
- ``one_of: [a, b]`` on a list of records: each record holds exactly one of those keys; an
  empty text or list does not count as held.
- ``unique: true`` on a list: no item repeats.

Pure: ``collect`` reads contract data, ``check`` reads a slide dumped to plain data."""

from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from typing import Any, Literal

from src.deck.structure import DefinitionError

RULE_KEYS = frozenset({"grid", "one_of", "unique", "in", "within", "span"})
# One step of a path into a slide: a key of a record, or ITEM for every item of a list.
ITEM = 0
Path = tuple[str | int, ...]
Kind = Literal["in", "within", "grid", "one_of", "unique"]


@dataclass(frozen=True)
class Problem:
    """A broken rule, in the parts the strict check turns into a finding."""

    field: str
    code: Literal["unknown-ref", "out-of-range"]
    expected: str
    extra: str = ""


@dataclass(frozen=True)
class Rule:
    """One declared rule: its kind, where it applies and the list field(s) it refers to."""

    kind: Kind
    path: Path
    targets: tuple[str, ...] = ()
    span: str | None = None  # the span key of a grid's records


# Rule collection: the contract's declarations, checked once at load.


def collect(layout: str, fields: list[dict[str, Any]]) -> tuple[Rule, ...]:
    """Every rule a contract declares. A rule naming a field that is not a plain list of the
    layout, or placed where it means nothing, is a DefinitionError."""
    lists = frozenset(
        str(f.get("name"))
        for f in fields
        if str(f.get("type", "")) == "list" and "grid" not in f
    )
    found: list[Rule] = []
    for spec in fields:
        _Declared(layout, lists, (str(spec.get("name")),), spec).collect(found, False)
    return tuple(found)


@dataclass(frozen=True)
class _Declared:
    """One field or record key of a contract, read for the rules it declares."""

    layout: str
    lists: frozenset[str]
    path: Path
    spec: Mapping[str, Any]

    def fail(self, text: str) -> DefinitionError:
        where = ".".join(str(p) for p in self.path if p != ITEM)
        return DefinitionError(f"{self.layout}: '{where}' {text}")

    def target(self, key: str, name: Any) -> str:
        if name not in self.lists:
            raise self.fail(f"{key} must name a list field of the layout, not {name!r}")
        return str(name)

    def need(self, key: str, kinds: tuple[str, ...], text: str) -> bool:
        """Whether the spec declares ``key``; declared on a type outside ``kinds`` fails."""
        if key in self.spec and self.spec.get("type") not in kinds:
            raise self.fail(text)
        return key in self.spec

    def collect(self, found: list[Rule], in_grid: bool) -> None:
        spec, path = self.spec, self.path
        if self.need("in", ("str",), "has in but is not a str"):
            found.append(Rule("in", path, (self.target("in", spec["in"]),)))
        within = "has within but is not an int or a list of two ints"
        if self.need("within", ("int", "list"), within):
            if spec.get("type") == "list" and spec.get("items") != "int":
                raise self.fail(within)
            found.append(Rule("within", path, (self.target("within", spec["within"]),)))
        unique = "unique must be true, on a list"
        if self.need("unique", ("list",), unique) and spec["unique"] is not True:
            raise self.fail(unique)
        if "unique" in spec:
            found.append(Rule("unique", path))
        span = "span must be true, on an int key of a grid's records"
        if self.need("span", ("int",), span) and (
            spec["span"] is not True or not in_grid
        ):
            raise self.fail(span)
        grid = "grid" in spec
        records = self.records()
        if grid:
            found.append(self.grid())
        if "one_of" in spec:
            found.append(self.one_of(records))
        for key, nested in _tables(spec):
            _Declared(self.layout, self.lists, (*records, key), nested).collect(
                found, grid
            )

    def records(self) -> Path:
        """Where the records this field holds sit: a grid holds rows of records, a list holds
        records and a map is one record itself."""
        if "grid" in self.spec:
            return (*self.path, ITEM, ITEM)
        if self.spec.get("type") == "map":
            return self.path
        return (*self.path, ITEM)

    def grid(self) -> Rule:
        grid, items = self.spec["grid"], self.spec.get("items")
        if not isinstance(grid, dict) or set(grid) != {"rows", "columns"}:
            raise self.fail("grid must be a mapping of exactly rows and columns")
        if self.spec.get("type") != "list" or not isinstance(items, dict):
            raise self.fail("has grid but is not a list with a key table of items")
        sides = (
            self.target("grid", grid["rows"]),
            self.target("grid", grid["columns"]),
        )
        spans = [k for k, v in items.items() if isinstance(v, dict) and v.get("span")]
        return Rule("grid", self.path, sides, str(spans[0]) if spans else None)

    def one_of(self, records: Path) -> Rule:
        keys, items = self.spec["one_of"], self.spec.get("items")
        if not isinstance(items, dict) or not isinstance(keys, list) or len(keys) < 2:
            raise self.fail("one_of must list two or more keys of its records")
        if any(k not in items for k in keys):
            raise self.fail("one_of names a key its records do not have")
        return Rule("one_of", records, tuple(str(k) for k in keys))


def _tables(spec: Mapping[str, Any]) -> Iterator[tuple[str, Mapping[str, Any]]]:
    """The keys of the records a field or key holds, each with its own declaration."""
    for table in (spec.get("items"), spec.get("keys")):
        if isinstance(table, dict):
            for key, nested in table.items():
                if isinstance(nested, dict):
                    yield str(key), nested


# Rule checks: on a slide whose types already passed, dumped to plain data.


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


def _grid_check(
    rule: Rule, label: str, value: Any, slide: Mapping[str, Any]
) -> list[Problem]:
    rows, columns = (_size(slide, t) for t in rule.targets)
    if len(value) != rows:
        expected = f"must hold {rows} entries, one per item of '{rule.targets[0]}'"
        return [Problem(label, "out-of-range", expected)]
    problems: list[Problem] = []
    for r, row in enumerate(value, 1):
        place = f"{label}[{r}]"
        if len(row) != columns:
            expected = (
                f"must hold {columns} entries, one per item of '{rule.targets[1]}'"
            )
            problems.append(Problem(place, "out-of-range", expected))
            continue
        problems += _spans(rule, place, row, columns)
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
}
