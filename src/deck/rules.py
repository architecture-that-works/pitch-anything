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
- ``per: <field>`` on a list, a record key's included: it holds one item per item of the list
  field ``<field>``, such as the values of a line, one per point of its axis.
- ``required_when: {<sibling>: <value>}`` on a record key: it must hold a value whenever the
  sibling key of the same record equals ``<value>``; an empty text or list counts as missing.

Pure: ``collect`` reads contract data; ``src/deck/rule_checks.py`` checks a slide against what it
collects."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal

from src.deck.structure import DefinitionError

RULE_KEYS = frozenset(
    {"grid", "one_of", "unique", "in", "within", "span", "per", "required_when"}
)
# One step of a path into a slide: a key of a record, or ITEM for every item of a list.
ITEM = 0
Path = tuple[str | int, ...]
Kind = Literal["in", "within", "grid", "one_of", "unique", "per", "required_when"]
# The rules that name one list field, each on the one type it may be declared on.
_REFERS: tuple[tuple[Kind, str], ...] = (("in", "str"), ("per", "list"))


@dataclass(frozen=True)
class Problem:
    """A broken rule, in the parts the strict check turns into a finding."""

    field: str
    code: Literal["unknown-ref", "out-of-range", "missing-field"]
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
    siblings: Mapping[str, Any] | None = (
        None  # the key table of the record; None at top level
    )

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
        found += self.refers()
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
        if "required_when" in spec:
            found.append(self.required_when())
        self.nested(found, records, grid)

    def nested(self, found: list[Rule], records: Path, grid: bool) -> None:
        for table in (self.spec.get("items"), self.spec.get("keys")):
            if not isinstance(table, dict):
                continue
            for key, nested in table.items():
                if isinstance(nested, dict):
                    where = (*records, str(key))
                    _Declared(self.layout, self.lists, where, nested, table).collect(
                        found, grid
                    )

    def refers(self) -> list[Rule]:
        """The rules naming one list field (``in``, ``per``) this field or key declares."""
        return [
            Rule(kind, self.path, (self.target(kind, self.spec[kind]),))
            for kind, type_name in _REFERS
            if self.need(kind, (type_name,), f"has {kind} but is not a {type_name}")
        ]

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

    def required_when(self) -> Rule:
        cond, table = self.spec["required_when"], self.siblings
        if table is None:
            raise self.fail("has required_when but is not a key of a record")
        if not isinstance(cond, dict) or len(cond) != 1:
            raise self.fail(
                "required_when must be a mapping of exactly one sibling key"
            )
        ((sibling, value),) = cond.items()
        declared = table.get(sibling)
        if not isinstance(declared, dict):
            raise self.fail(
                f"required_when names a key its record does not have: {sibling!r}"
            )
        if value not in (declared.get("values") or []):
            raise self.fail(
                f"required_when gives {value!r}, not a value of '{sibling}'"
            )
        if self.spec.get("required") is True:
            raise self.fail("is required and also required_when")
        return Rule(
            "required_when",
            self.path[:-1],
            (str(self.path[-1]), str(sibling), str(value)),
        )
