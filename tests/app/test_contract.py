"""The layout contract (src/deck/contract.py, src/deck/rules.py, src/deck/layouts.py, ADR-002):
the header a layout template declares its fields in, the type table, the rules between fields
and the errors a broken contract raises, by what a slide checked against it does."""

import json
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from src.deck.check import check_deck
from src.deck.contract import layout_model, split_contract
from src.deck.layouts import load_layouts, load_partials, models, split_style
from src.deck.schema import build_deck_schema
from src.deck.structure import TYPES, DefinitionError
from src.files import FileSystem

pytestmark = pytest.mark.unit

LAYOUTS = models(load_layouts(FileSystem()))

# The layout contract: its header, the type table and the definition errors.

HEADER = (
    "<!-- contract\nbackdrop: grid\nfields:\n{fields}\n-->\n<p>{{{{ s.title }}}}</p>\n"
)


def contract(*fields: str) -> str:
    return HEADER.format(fields="\n".join(f"  - {f}" for f in fields))


def test_split_contract_returns_the_fields_and_the_body_without_the_header() -> None:
    text = contract("{name: title, type: str, required: true, use: the title}")

    declared, body = split_contract("demo", text)

    assert declared.fields == [
        {"name": "title", "type": "str", "required": True, "use": "the title"}
    ]
    assert declared.budget is None
    assert body == "<p>{{ s.title }}</p>\n"


def test_a_contract_names_the_backdrop_its_layout_model_carries() -> None:
    declared, _ = split_contract("demo", contract("{name: title, type: str, use: u}"))

    model = layout_model(
        "demo", declared.fields, declared.budget, declared.fit, declared.backdrop
    )

    assert declared.backdrop == model.backdrop == "grid"
    assert LAYOUTS["cover"].backdrop == "glow"
    assert {LAYOUTS[n].backdrop for n in ("quote", "agenda", "execsummary")} == {
        "beam",
        "deep",
        "plain",
    }


def test_a_contract_declares_that_its_slides_carry_no_signature_line() -> None:
    plain, _ = split_contract("demo", contract("{name: title, type: str, use: u}"))
    quiet, _ = split_contract(
        "demo", "<!-- contract\nbackdrop: glow\nfooter: false\nfields: []\n-->\n"
    )

    assert plain.footer is True and quiet.footer is False
    assert {n for n, m in LAYOUTS.items() if not m.draws_footer} == {
        "cover",
        "hook",
        "closing",
    }


def test_a_contract_may_declare_its_own_word_budget_beside_its_fields() -> None:
    text = contract("{name: title, type: str, use: u}").replace(
        "<!-- contract\n", "<!-- contract\nbudget: 3\n"
    )
    declared, _ = split_contract("demo", text)
    model = layout_model("demo", declared.fields, declared.budget)
    deck = _one(None)
    deck["slides"][0] = {"pattern": "demo", "title": "one two three four"}

    (finding,) = check_deck(deck, {"demo": model})

    assert (finding.field, finding.code, finding.expected) == (
        "slide",
        "over-budget",
        "3",
    )
    assert finding.message == "slide 1 (demo): 4 words; the budget is 3"
    deck["slides"][0]["title"] = "one two three"
    assert check_deck(deck, {"demo": model}) == []


def test_a_contract_may_declare_how_many_characters_a_number_shows() -> None:
    text = contract("{name: n, type: number, use: u}").replace(
        "<!-- contract\n", "<!-- contract\nfit: {n: 4}\n"
    )

    declared, _ = split_contract("demo", text)
    model = layout_model("demo", declared.fields, declared.budget, declared.fit)

    assert (declared.fit, declared.budget) == ({"n": 4}, None)
    assert model.number_fit == {"n": 4}
    assert layout_model("demo", declared.fields).number_fit == {}


@pytest.mark.parametrize(
    ("type_name", "valid", "invalid"),
    [
        ("str", ["a", 1, 2.5], [True, [1], {"a": 1}]),
        ("int", [1], [True, 2.5, "1", [1]]),
        ("number", [1, 2.5], [True, "1", {"a": 1}]),
        ("bool", [True], [1, "true", [True]]),
        ("list", [[1, "a"]], ["a", 1, {"a": 1}]),
        ("map", [{"a": 1}], ["a", 1, [1]]),
        ("str|map", ["a", {"a": 1}], [True, [1]]),
    ],
    ids=["str", "int", "number", "bool", "list", "map", "str or map"],
)
def test_every_type_name_maps_to_a_checked_type(
    type_name: str, valid: list[Any], invalid: list[Any]
) -> None:
    model = layout_model("demo", [{"name": "x", "type": type_name, "use": "u"}])
    patterns = {"demo": model}

    for value in valid:
        assert check_deck(_one(value), patterns) == [], value
    for value in invalid:
        (finding,) = check_deck(_one(value), patterns)
        assert (finding.field, finding.code) == ("x", "bad-type"), value
    assert set(type_name.split("|")) <= set(TYPES)


def _one(value: Any) -> dict[str, Any]:
    return {"meta": {"title": "T"}, "slides": [{"pattern": "demo", "x": value}]}


def test_values_and_keys_become_checked_choices_and_map_keys() -> None:
    model = layout_model(
        "demo",
        [
            {"name": "tone", "type": "str", "values": ["calm", "loud"], "use": "u"},
            {"name": "link", "type": "map", "keys": ["href"], "use": "u"},
        ],
    )
    deck = {"meta": {"title": "T"}, "slides": [{"pattern": "demo", "tone": "x"}]}
    deck["slides"][0]["link"] = {"href": "a", "rel": "b"}

    codes = [f.code for f in check_deck(deck, {"demo": model})]

    assert codes == ["bad-value", "unknown-key"]


BROKEN_CONTRACTS = [
    ("<p>no header</p>", "no contract header"),
    ("<!-- contract\nfields: [unclosed\n-->\n", "not valid YAML"),
    ("<!-- contract\nname: x\n-->\n", "must hold 'fields'"),
    (
        "<!-- contract\nfields: []\nname: x\n-->\n",
        "only 'fields', 'backdrop', 'budget', 'fit'",
    ),
    ("<!-- contract\nfields: []\n-->\n", "'backdrop' must be one of grid, glow"),
    (
        "<!-- contract\nfields: []\nbackdrop: glow\nfooter: true\n-->\n",
        "demo: contract 'footer' may only be false",
    ),
    (
        "<!-- contract\nfields: []\nbackdrop: stars\n-->\n",
        "demo: contract 'backdrop' must be one of grid, glow, deep, beam, plain",
    ),
    ("<!-- contract\nfields: []\nfit: [n]\n-->\n", "'fit' must map number fields"),
    ("<!-- contract\nfields: []\nfit: {n: 4}\n-->\n", "names 'n', which is not"),
    (
        "<!-- contract\nfields: [{name: n, type: str, use: u}]\nfit: {n: 4}\n-->\n",
        "names 'n', which is not a number",
    ),
    (
        "<!-- contract\nfields: [{name: n, type: number, use: u}]\nfit: {n: 0}\n-->\n",
        "'fit' of 'n' must be a character count",
    ),
    (
        "<!-- contract\nfields: [{name: n, type: number, use: u}]\nfit: {n: x}\n-->\n",
        "'fit' of 'n' must be a",
    ),
    ("<!-- contract\nfields: []\nbudget: 0\n-->\n", "'budget' must be a word"),
    ("<!-- contract\nfields: []\nbudget: lots\n-->\n", "'budget' must be a"),
    ("<!-- contract\nfields: x\n-->\n", "list of mappings"),
    (contract("{name: x, type: text, use: u}"), "unknown type 'text'"),
    (
        contract("{name: x, type: str, size: 3, use: u}"),
        "unknown contract key 'size'",
    ),
    (
        contract("{name: status, type: str, use: u}"),
        "'status' is a common slide field",
    ),
    (contract("{name: x, type: str}"), "needs a 'use' text"),
    (contract("{type: str, use: u}"), "needs a name"),
    (contract("{name: x, use: u}"), "needs a type"),
    (
        contract("{name: x, type: str, required: yes please, use: u}"),
        "true or false",
    ),
    (contract("{name: x, type: str, values: [], use: u}"), "non-empty list"),
    (contract("{name: x, type: str, keys: [a], use: u}"), "not a map"),
    (contract("{name: x, type: map, keys: a, use: u}"), "list of names"),
    (contract("{name: x, type: str, items: str, use: u}"), "has items but is not"),
    (contract("{name: x, type: str, max: 2, use: u}"), "has max but is not a list"),
    (contract("{name: x, type: int, items: str, use: u}"), "has items but is not"),
    (contract("{name: x, type: int, min: 3, max: 1, use: u}"), "min is above max"),
    (contract("{name: x, type: str, in: y, use: u}"), "in must name a list field"),
    (
        contract(
            "{name: k, type: list, use: u}", "{name: x, type: int, in: k, use: u}"
        ),
        "'x' has in but is not a str",
    ),
    (
        contract("{name: x, type: int, within: title, use: u}"),
        "within must name a list field of the layout, not 'title'",
    ),
    (
        contract(
            "{name: k, type: list, use: u}",
            "{name: x, type: str, within: k, use: u}",
        ),
        "has within but is not an int",
    ),
    (
        contract(
            "{name: k, type: list, use: u}",
            "{name: x, type: list, within: k, use: u}",
        ),
        "has within but is not an int or a list of two ints",
    ),
    (
        contract(
            "{name: k, type: list, use: u}",
            "{name: x, type: list, items: str, within: k, use: u}",
        ),
        "has within but is not an int or a list of two ints",
    ),
    (
        contract("{name: x, type: str, unique: true, use: u}"),
        "unique must be true, on a list",
    ),
    (contract("{name: x, type: list, unique: 1, use: u}"), "unique must be true"),
    (
        contract("{name: x, type: int, span: true, use: u}"),
        "span must be true, on an int key of a grid",
    ),
    (
        contract(
            "{name: x, type: list, grid: {rows: a}, items: {t: {type: str}}, use: u}"
        ),
        "grid must be a mapping of exactly rows and columns",
    ),
    (
        contract(
            "{name: r, type: list, use: u}",
            "{name: x, type: list, grid: {rows: r, columns: r}, use: u}",
        ),
        "has grid but is not a list with a key table",
    ),
    (
        contract(
            "{name: x, type: list, grid: {rows: a, columns: b}, items: {t: {type: str}}, use: u}"
        ),
        "grid must name a list field of the layout, not 'a'",
    ),
    (
        contract("{name: x, type: list, items: str, one_of: [a, b], use: u}"),
        "one_of must list two",
    ),
    (
        contract(
            "{name: x, type: list, items: {a: {type: str}}, one_of: [a, b], use: u}"
        ),
        "one_of names a key its records do not have",
    ),
    (
        contract("{name: x, type: str, required_when: {kind: a}, use: u}"),
        "has required_when but is not a key of a record",
    ),
    (
        contract(
            "{name: x, type: map, keys: {kind: {type: str, values: [a, b]}, src: {type: str, required_when: {}}}, use: u}"
        ),
        "required_when must be a mapping of exactly one",
    ),
    (
        contract(
            "{name: x, type: map, keys: {kind: {type: str, values: [a, b]}, src: {type: str, required_when: {kind: a, other: b}}}, use: u}"
        ),
        "required_when must be a mapping of exactly one",
    ),
    (
        contract(
            "{name: x, type: map, keys: {kind: {type: str, values: [a, b]}, src: {type: str, required_when: {nope: a}}}, use: u}"
        ),
        "required_when names a key its record does not have",
    ),
    (
        contract(
            "{name: x, type: map, keys: {kind: {type: str, values: [a, b]}, src: {type: str, required_when: {kind: c}}}, use: u}"
        ),
        "required_when gives 'c', not a value of 'kind'",
    ),
    (
        contract(
            "{name: x, type: map, keys: {kind: {type: str, values: [a, b]}, src: {type: str, required: true, required_when: {kind: a}}}, use: u}"
        ),
        "is required and also required_when",
    ),
    (
        contract(
            "{name: k, type: list, use: u}",
            "{name: x, type: str, per: k, use: u}",
        ),
        "has per but is not a list",
    ),
    (
        contract("{name: x, type: list, items: number, per: k, use: u}"),
        "per must name a list field of the layout, not 'k'",
    ),
    (contract("{name: x, type: list, items: bool, use: u}"), "number or a key table"),
    (contract("{name: x, type: list, min: -1, use: u}"), "must be counts"),
    (contract("{name: x, type: list, max: true, use: u}"), "must be counts"),
    (contract("{name: x, type: list, min: 3, max: 2, use: u}"), "min is above max"),
    (
        contract("{name: x, type: list, items: {a: {type: str, size: 1}}, use: u}"),
        "unknown contract key 'size' in 'x.a'",
    ),
    (
        contract("{name: x, type: map, keys: {a: {required: true}}, use: u}"),
        "'x.a' needs a type",
    ),
]


@pytest.mark.parametrize(
    ("text", "error"),
    BROKEN_CONTRACTS,
    ids=[error for _, error in BROKEN_CONTRACTS],
)
def test_a_broken_contract_is_a_definition_error(text: str, error: str) -> None:
    with pytest.raises(DefinitionError, match=error):
        declared, _ = split_contract("demo", text)
        layout_model("demo", declared.fields, declared.budget, declared.fit)


def test_two_unknown_keys_in_a_layout_map_are_unknown_keys() -> None:
    model = layout_model(
        "demo", [{"name": "link", "type": "map", "keys": ["href"], "use": "u"}]
    )
    deck = _one(None)
    deck["slides"][0] = {"pattern": "demo", "link": {"href": "a", "rel": "b", "x": 1}}

    (finding,) = check_deck(deck, {"demo": model})

    assert (finding.field, finding.code) == ("link", "unknown-key")
    assert "'rel', 'x'" in finding.message


@pytest.mark.parametrize("value", [None, []], ids=["absent", "empty"])
def test_a_required_list_field_counts_an_empty_list_as_missing(value: Any) -> None:
    model = layout_model(
        "demo", [{"name": "x", "type": "list", "required": True, "use": "u"}]
    )

    (finding,) = check_deck(_one(value), {"demo": model})

    assert (finding.field, finding.code) == ("x", "missing-field")


def test_items_min_and_max_make_a_bounded_list_of_text_or_records() -> None:
    model = layout_model(
        "demo",
        [
            {"name": "points", "type": "list", "items": "str", "max": 2, "use": "u"},
            {
                "name": "rows",
                "type": "list",
                "required": True,
                "min": 2,
                "use": "u",
                "items": {
                    "left": {"type": "str", "required": True},
                    "n": {"type": "int"},
                    "go": {"type": "url"},
                },
            },
        ],
    )
    rows = [{"left": "a", "n": 1, "go": "https://example.org"}, {"left": 2}]
    ok = {"meta": {"title": "T"}, "slides": [{"pattern": "demo", "rows": rows}]}
    assert check_deck(ok, {"demo": model}) == []

    ok["slides"][0] = {
        "pattern": "demo",
        "points": ["a", True, "c"],
        "rows": [{"left": "", "n": "1", "go": "javascript:x"}, {"left": "b"}],
    }
    findings = check_deck(ok, {"demo": model})

    assert [(f.field, f.code, f.expected) for f in findings] == [
        ("points", "bad-count", "at most 2 items"),
        ("rows[1].left", "missing-field", "string"),
        ("rows[1].n", "bad-type", "integer"),
        (
            "rows[1].go",
            "bad-value",
            "a link starting with http://, https://, mailto: or #",
        ),
    ]
    ok["slides"][0] = {"pattern": "demo", "rows": [{"left": "a"}]}
    (finding,) = check_deck(ok, {"demo": model})
    assert finding.message == "slide 1 (demo): 'rows' must have at least 2 items"


def test_a_list_of_numbers_takes_decimals_and_whole_numbers_but_no_text() -> None:
    spec = {"name": "points", "type": "list", "items": "number", "use": "u"}
    model = layout_model("demo", [spec])
    deck = {"meta": {"title": "T"}, "slides": [{"pattern": "demo", "points": [1, 2.5]}]}
    assert check_deck(deck, {"demo": model}) == []

    deck["slides"][0]["points"] = [1, "2"]
    (finding,) = check_deck(deck, {"demo": model})

    assert (finding.field, finding.code) == ("points[2]", "bad-type")


def test_a_layout_file_carries_its_css_in_a_style_block_kept_out_of_the_slide() -> None:
    text = (
        contract("{name: title, type: str, use: u}")
        + "<style>\n.demo { gap: 1em; }\n</style>\n"
    )

    _, rest = split_contract("demo", text)
    template = split_style(rest)

    assert template.body == "<p>{{ s.title }}</p>"
    assert template.css == ".demo { gap: 1em; }\n"
    assert split_style("<p>x</p>\n").css == ""


def test_a_partial_is_not_a_layout_and_carries_its_own_css() -> None:
    partials = load_partials(FileSystem())

    assert set(partials) == {"_heading", "_terminal"}
    assert ".head" in partials["_heading"].css
    assert ".term" in partials["_terminal"].css
    assert not any(name.startswith("_") for name in LAYOUTS)


# The contract's rules between fields (src/deck/rules.py, checked by src/deck/rule_checks.py):
# one vocabulary for every layout.

PLACES = [
    {"name": "rows", "type": "list", "items": "str", "min": 1, "use": "u"},
    {"name": "cols", "type": "list", "items": "str", "min": 1, "use": "u"},
    {"name": "labels", "type": "list", "items": "str", "unique": True, "use": "u"},
    {
        "name": "grid",
        "type": "list",
        "grid": {"rows": "rows", "columns": "cols"},
        "one_of": ["text", "parts"],
        "use": "u",
        "items": {
            "text": {"type": "str"},
            "parts": {"type": "list", "items": "str", "max": 2},
            "tag": {"type": "str", "in": "labels"},
            "wide": {"type": "int", "min": 2, "span": True},
        },
    },
    {
        "name": "marks",
        "type": "list",
        "use": "u",
        "items": {
            "at": {"type": "int", "within": "rows"},
            "cover": {
                "type": "list",
                "items": "int",
                "min": 2,
                "max": 2,
                "within": "cols",
            },
            "points": {"type": "list", "items": "number", "per": "cols"},
        },
    },
    {
        "name": "note",
        "type": "map",
        "use": "u",
        "keys": {
            "tag": {"type": "str", "in": "labels"},
            "steps": {
                "type": "list",
                "one_of": ["a", "b"],
                "items": {"a": {"type": "str"}, "b": {"type": "str"}},
            },
        },
    },
]
PLACES.append(
    {
        "name": "shot",
        "type": "map",
        "use": "u",
        "keys": {
            "kind": {"type": "str", "values": ["pic", "text"]},
            "src": {"type": "str", "required_when": {"kind": "pic"}},
        },
    }
)
PLACES_MODEL = layout_model("demo", PLACES)


def _places(**change: Any) -> dict[str, Any]:
    slide = {
        "pattern": "demo",
        "rows": ["r1", "r2"],
        "cols": ["c1", "c2", "c3"],
        "labels": ["a", "b"],
        "grid": [
            [{"text": "x", "tag": "a", "wide": 2}, None, {"parts": ["p", "q"]}],
            [None, None, {"text": "y", "tag": "b"}],
        ],
        "marks": [{"at": 2, "cover": [1, 3], "points": [1, 2.5, 3]}],
        "shot": {"kind": "text"},
        **change,
    }
    return {"meta": {"title": "T"}, "slides": [slide]}


def _found(deck: dict[str, Any]) -> list[tuple[str, str, str]]:
    return [
        (f.field, f.code, f.message) for f in check_deck(deck, {"demo": PLACES_MODEL})
    ]


def test_places_that_follow_their_rules_pass() -> None:
    assert _found(_places()) == []
    assert _found(_places(shot={"kind": "pic", "src": "a.png"})) == []


@pytest.mark.parametrize(
    ("change", "field", "code", "text"),
    [
        (
            {"grid": [[None, None, None]]},
            "grid",
            "out-of-range",
            "'grid' must hold 2 entries, one per item of 'rows'",
        ),
        (
            {"grid": [[None, None], [None, None, None]]},
            "grid[1]",
            "out-of-range",
            "'grid[1]' must hold 3 entries, one per item of 'cols'",
        ),
        (
            {"grid": [[None, {"text": "x", "wide": 3}, None], [None, None, None]]},
            "grid[1][2].wide",
            "out-of-range",
            "'grid[1][2].wide' must end within the 3 columns",
        ),
        (
            {
                "grid": [
                    [{"text": "x", "wide": 2}, {"text": "z"}, None],
                    [None, None, None],
                ]
            },
            "grid[1][2]",
            "out-of-range",
            "'grid[1][2]' must be empty: the span of 'grid[1][1]' covers it",
        ),
        (
            {"grid": [[{"text": "x", "tag": "c"}, None, None], [None, None, None]]},
            "grid[1][1].tag",
            "unknown-ref",
            "tag 'c' in 'grid[1][1].tag' is not in 'labels'",
        ),
        (
            {"grid": [[{"text": "x", "parts": ["p"]}, None, None], [None] * 3]},
            "grid[1][1]",
            "out-of-range",
            "'grid[1][1]' must hold exactly one of text, parts",
        ),
        (
            {"grid": [[{"tag": "a"}, None, None], [None] * 3]},
            "grid[1][1]",
            "out-of-range",
            "'grid[1][1]' must hold exactly one of text, parts",
        ),
        (
            {"grid": [[{"text": "", "tag": "a"}, None, None], [None] * 3]},
            "grid[1][1]",
            "out-of-range",
            "'grid[1][1]' must hold exactly one of text, parts",
        ),
        (
            {"marks": [{"at": 3}]},
            "marks[1].at",
            "out-of-range",
            "'marks[1].at' must be a position in 'rows', 1 to 2",
        ),
        (
            {"marks": [{"cover": [3, 2]}]},
            "marks[1].cover",
            "out-of-range",
            "'marks[1].cover' must be a range [from, to] in 'cols', 1 to 3",
        ),
        (
            {"marks": [{"cover": [0, 1]}]},
            "marks[1].cover",
            "out-of-range",
            "'marks[1].cover' must be a range [from, to] in 'cols', 1 to 3",
        ),
        (
            {"marks": [{"at": 1}, {"points": [1, 2]}]},
            "marks[2].points",
            "out-of-range",
            "'marks[2].points' must hold 3 entries, one per item of 'cols'",
        ),
        (
            {"labels": ["a", "b", "a"]},
            "labels",
            "out-of-range",
            "'labels' must not repeat 'a'",
        ),
        (
            {"grid": [[{"text": "x", "wide": 1}, None, None], [None] * 3]},
            "grid[1][1].wide",
            "bad-value",
            "'grid[1][1].wide' must be at least 2",
        ),
        (
            {"grid": [[{"parts": ["a", "b", "c"]}, None, None], [None] * 3]},
            "grid[1][1].parts",
            "bad-count",
            "'grid[1][1].parts' must have at most 2 items",
        ),
        (
            {"marks": [{"cover": [1]}]},
            "marks[1].cover",
            "bad-count",
            "'marks[1].cover' must have 2 to 2 items",
        ),
        (
            {"note": {"tag": "c"}},
            "note.tag",
            "unknown-ref",
            "tag 'c' in 'note.tag' is not in 'labels'",
        ),
        (
            {"note": {"steps": [{"a": "x", "b": "y"}]}},
            "note.steps[1]",
            "out-of-range",
            "'note.steps[1]' must hold exactly one of a, b",
        ),
        (
            {"shot": {"kind": "pic"}},
            "shot.src",
            "missing-field",
            "'shot.src' is required",
        ),
        (
            {"shot": {"kind": "pic", "src": ""}},
            "shot.src",
            "missing-field",
            "'shot.src' is required",
        ),
    ],
    ids=[
        "too few rows",
        "short row",
        "span past the end",
        "span over a place",
        "unknown reference",
        "both of one_of",
        "neither of one_of",
        "empty text of one_of",
        "position outside",
        "range backwards",
        "range from zero",
        "one entry per item",
        "repeated item",
        "int under its minimum",
        "nested list too long",
        "pair too short",
        "reference in a map",
        "one_of in a list in a map",
        "required_when absent",
        "required_when empty text",
    ],
)
def test_a_broken_rule_is_a_finding_naming_the_slide_and_the_place(
    change: dict[str, Any], field: str, code: str, text: str
) -> None:
    (found,) = _found(_places(**change))

    assert found == (field, code, f"slide 1 (demo): {text}")


def test_the_rules_run_only_once_the_types_pass() -> None:
    deck = _places(rows="r1", labels=["a", "a"])

    assert [f[:2] for f in _found(deck)] == [("rows", "bad-type")]


def test_the_schema_carries_bounds_nested_records_and_empty_places() -> None:
    schema = build_deck_schema({"demo": PLACES_MODEL})
    validator = Draft202012Validator(schema)
    text = json.dumps(schema)

    assert validator.is_valid(_places())
    assert '"maxItems": 2' in text and '"minimum": 2' in text
    assert not validator.is_valid(_places(grid=[[{"text": "x", "colour": "red"}]]))
    assert not validator.is_valid(_places(marks=[{"cover": [1, 2, 3]}]))
    assert validator.is_valid(_places(grid=[[None]]))  # counts against rows: the check
