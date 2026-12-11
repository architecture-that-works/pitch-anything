"""The strict deck structure (src/deck/, ADR-006): one definition read by the check, the build
and the JSON Schema, by what each does with a deck."""

import json
from pathlib import Path
from typing import Any, get_args

import pytest
from jsonschema import Draft202012Validator

from src.deck.commands import main
from src.deck.contract import (
    layout_model,
    load_partials,
    load_patterns,
    models,
    split_contract,
    split_style,
)
from src.deck.files import FileSystem
from src.deck.loader import read_deck
from src.deck.schema import build_deck_schema
from src.deck.structure import TYPES, DefinitionError, SlideBase, Status
from src.deck.themes import load_themes
from src.deck.validate import Finding
from src.deck.validate import validate_deck as validate_with_meta

FIXTURES = Path(__file__).parent / "fixtures" / "deck_structure"
PATTERNS = models(load_patterns(FileSystem()))
META = load_themes(FileSystem()).meta
SCHEMA = Draft202012Validator(build_deck_schema(PATTERNS, META))
INVALID = {
    "unknown_field": (1, "subtitel", "unknown-field"),
    "bad_type": (1, "tags", "bad-type"),
    "bad_value": (1, "status", "bad-value"),
    "missing_field": (0, "title", "missing-field"),
    "unknown_key": (1, "source", "unknown-key"),
    "unknown_pattern": (2, "pattern", "unknown-pattern"),
}


def validate_deck(deck: Any, patterns: dict[str, type[SlideBase]]) -> list[Finding]:
    return validate_with_meta(deck, patterns, META)


def fixture(name: str) -> Any:
    return read_deck(FileSystem(), FIXTURES / f"{name}.yaml")


def test_the_valid_fixture_passes_the_check_and_the_schema() -> None:
    deck = fixture("valid")

    assert validate_deck(deck, PATTERNS) == []
    assert list(SCHEMA.iter_errors(deck)) == []


@pytest.mark.parametrize("name", sorted(INVALID))
def test_each_invalid_fixture_fails_naming_the_slide_and_field(name: str) -> None:
    findings = validate_deck(fixture(name), PATTERNS)

    assert [(f.slide, f.field, f.code) for f in findings] == [INVALID[name]]


@pytest.mark.parametrize("name", sorted(INVALID))
def test_the_generated_schema_rejects_each_invalid_fixture(name: str) -> None:
    assert not SCHEMA.is_valid(fixture(name))


def test_a_value_outside_the_allowed_list_names_the_allowed_values() -> None:
    (finding,) = validate_deck(fixture("bad_value"), PATTERNS)

    assert finding.expected == "one of " + ", ".join(get_args(Status))
    assert finding.message == (
        f"slide 1 (cover): 'status' must be one of {', '.join(get_args(Status))}"
    )


@pytest.mark.parametrize(
    ("deck", "code", "field"),
    [
        ([1], "bad-type", "deck"),
        ({"meta": {"title": "T"}}, "missing-field", "slides"),
        ({"meta": {"title": "T"}, "slides": [], "extra": 1}, "unknown-field", "extra"),
        ({"meta": {"title": "T"}, "slides": [], "x": 1}, "missing-field", "slides"),
        ({"meta": {"title": "T"}, "slides": "cover"}, "bad-type", "slides"),
        (
            {"meta": "T", "slides": [{"pattern": "cover", "title": "A"}]},
            "bad-type",
            "meta",
        ),
        ({"meta": {"title": "T"}, "slides": ["cover"]}, "bad-type", "slide"),
        (
            {"meta": {"title": "T"}, "slides": [{"title": "A"}]},
            "unknown-pattern",
            "pattern",
        ),
    ],
)
def test_a_malformed_deck_is_a_finding_not_a_crash(
    deck: Any, code: str, field: str
) -> None:
    findings = validate_deck(deck, PATTERNS)

    assert (code, field) in [(f.code, f.field) for f in findings]


@pytest.mark.parametrize(
    ("title", "code"),
    [
        (None, "missing-field"),
        ("", "missing-field"),
        (True, "bad-type"),
        ([1], "bad-type"),
    ],
)
def test_a_required_text_field_rejects_empty_and_non_text_values(
    title: Any, code: str
) -> None:
    deck = {"meta": {"title": "T"}, "slides": [{"pattern": "cover", "title": title}]}

    (finding,) = validate_deck(deck, PATTERNS)

    assert (finding.slide, finding.field, finding.code) == (1, "title", code)


def test_a_text_field_accepts_a_number_and_rejects_a_bool() -> None:
    deck = {"meta": {"title": 2026}, "slides": [{"pattern": "cover", "title": 3.5}]}

    assert validate_deck(deck, PATTERNS) == []
    assert SCHEMA.is_valid(deck)
    deck["meta"]["title"] = True
    assert [f.code for f in validate_deck(deck, PATTERNS)] == ["bad-type"]
    assert not SCHEMA.is_valid(deck)


def test_check_prints_one_line_per_finding_and_exits_1(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["check", str(FIXTURES / "unknown_field.yaml")]) == 1
    assert capsys.readouterr().out == "slide 1 (cover): unknown field 'subtitel'\n"


def test_check_exits_0_on_a_valid_deck(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["check", str(FIXTURES / "valid.yaml")]) == 0
    assert capsys.readouterr().out == ""


def test_check_reports_an_unreadable_deck(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["check", str(tmp_path / "missing.yaml")]) == 1
    assert capsys.readouterr().out.startswith("missing.yaml: cannot be read")


def test_schema_writes_the_deck_schema_to_a_file(tmp_path: Path) -> None:
    out = tmp_path / "deck.schema.json"

    assert main(["schema", "-o", str(out)]) == 0

    schema = json.loads(out.read_text(encoding="utf-8"))
    assert schema == build_deck_schema(PATTERNS, META)
    Draft202012Validator.check_schema(schema)


def test_schema_prints_to_stdout_with_each_field_described(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["schema"]) == 0

    schema = json.loads(capsys.readouterr().out)
    slides = schema["properties"]["slides"]["items"]
    assert slides["properties"]["pattern"]["enum"] == sorted(PATTERNS)
    branches = {b["if"]["properties"]["pattern"]["const"]: b for b in slides["allOf"]}
    assert set(branches) == set(PATTERNS)
    cover = branches["cover"]
    fields = cover["then"]["properties"]
    assert set(fields) == set(PATTERNS["cover"].model_fields)
    assert all(f.get("description") for f in fields.values())
    assert cover["then"]["additionalProperties"] is False


# The layout contract: its header, the type table and the definition errors.

HEADER = "<!-- contract\nfields:\n{fields}\n-->\n<p>{{{{ s.title }}}}</p>\n"


def contract(*fields: str) -> str:
    return HEADER.format(fields="\n".join(f"  - {f}" for f in fields))


def test_split_contract_returns_the_fields_and_the_body_without_the_header() -> None:
    text = contract("{name: title, type: str, required: true, use: the title}")

    fields, body = split_contract("demo", text)

    assert fields == [
        {"name": "title", "type": "str", "required": True, "use": "the title"}
    ]
    assert body == "<p>{{ s.title }}</p>\n"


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
)
def test_every_type_name_maps_to_a_checked_type(
    type_name: str, valid: list[Any], invalid: list[Any]
) -> None:
    model = layout_model("demo", [{"name": "x", "type": type_name, "use": "u"}])
    patterns = {"demo": model}

    for value in valid:
        assert validate_deck(_one(value), patterns) == [], value
    for value in invalid:
        (finding,) = validate_deck(_one(value), patterns)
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

    codes = [f.code for f in validate_deck(deck, {"demo": model})]

    assert codes == ["bad-value", "unknown-key"]


@pytest.mark.parametrize(
    ("text", "error"),
    [
        ("<p>no header</p>", "no contract header"),
        ("<!-- contract\nfields: [unclosed\n-->\n", "not valid YAML"),
        ("<!-- contract\nname: x\n-->\n", "only 'fields'"),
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
        (contract("{name: x, type: list, items: int, use: u}"), "str or a key table"),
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
    ],
)
def test_a_broken_contract_is_a_definition_error(text: str, error: str) -> None:
    with pytest.raises(DefinitionError, match=error):
        fields, _ = split_contract("demo", text)
        layout_model("demo", fields)


def test_two_unknown_keys_in_a_source_map_name_both_keys() -> None:
    source = {"text": "Annual report", "page": 4, "chapter": 2}
    deck = {"meta": {"title": "T"}, "slides": [{"pattern": "cover", "title": "A"}]}
    deck["slides"][0]["source"] = source

    (finding,) = validate_deck(deck, PATTERNS)

    assert (finding.slide, finding.field, finding.code) == (1, "source", "unknown-key")
    assert finding.message == (
        "slide 1 (cover): unknown key 'page', 'chapter' in 'source'"
    )
    assert not SCHEMA.is_valid(deck)


def test_two_unknown_keys_in_a_layout_map_are_unknown_keys() -> None:
    model = layout_model(
        "demo", [{"name": "link", "type": "map", "keys": ["href"], "use": "u"}]
    )
    deck = _one(None)
    deck["slides"][0] = {"pattern": "demo", "link": {"href": "a", "rel": "b", "x": 1}}

    (finding,) = validate_deck(deck, {"demo": model})

    assert (finding.field, finding.code) == ("link", "unknown-key")
    assert "'rel', 'x'" in finding.message


@pytest.mark.parametrize("value", [None, []])
def test_a_required_list_field_counts_an_empty_list_as_missing(value: Any) -> None:
    model = layout_model(
        "demo", [{"name": "x", "type": "list", "required": True, "use": "u"}]
    )

    (finding,) = validate_deck(_one(value), {"demo": model})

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
    assert validate_deck(ok, {"demo": model}) == []

    ok["slides"][0] = {
        "pattern": "demo",
        "points": ["a", True, "c"],
        "rows": [{"left": "", "n": "1", "go": "javascript:x"}, {"left": "b"}],
    }
    findings = validate_deck(ok, {"demo": model})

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
    (finding,) = validate_deck(ok, {"demo": model})
    assert finding.message == "slide 1 (demo): 'rows' must have at least 2 items"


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

    assert set(partials) == {"_heading"}
    assert ".head" in partials["_heading"].css
    assert not any(name.startswith("_") for name in PATTERNS)


def test_the_schema_offers_the_style_families_and_the_theme_modes() -> None:
    meta = build_deck_schema(PATTERNS, META)["properties"]["meta"]["properties"]

    assert meta["style"]["enum"] == ["atw", "neutral", "studio"]
    assert meta["style"]["default"] == "neutral"
    assert meta["theme"]["enum"] == ["dark", "light"]
    deck: dict[str, Any] = {
        "meta": {"title": "T", "style": "atw", "theme": "light"},
        "slides": [{"pattern": "cover", "title": "A"}],
    }
    assert validate_deck(deck, PATTERNS) == [] and SCHEMA.is_valid(deck)
    deck["meta"]["style"] = "retro"
    assert not SCHEMA.is_valid(deck)
