"""The strict deck check (src/deck/check.py, ADR-006): one structure definition read by the
check, the build and the JSON Schema, by what `pitch check` and `pitch schema` do with a deck.
The layout contract that definition is built from is tested in test_contract.py."""

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, get_args

import pytest
from jsonschema import Draft202012Validator

from src.cli import main
from src.deck.check import check_deck
from src.deck.layouts import load_layouts, models
from src.deck.library import DEFAULT_DECK, load_library
from src.deck.loader import read_deck
from src.deck.schema import build_deck_schema
from src.deck.structure import Status
from src.deck.uses import resolve_uses
from src.files import FileSystem
from src.styles.retired import RETIRED_STYLES

ROOT = Path(__file__).parents[2]
FIXTURES = Path(__file__).parent / "fixtures" / "check"
LAYOUTS = models(load_layouts(FileSystem()))
LIBRARY = load_library(FileSystem())
SCHEMA = Draft202012Validator(build_deck_schema(LAYOUTS, LIBRARY))
INVALID = {
    "unknown_field": (1, "subtitel", "unknown-field"),
    "bad_type": (1, "tags", "bad-type"),
    "bad_value": (1, "status", "bad-value"),
    "missing_field": (0, "title", "missing-field"),
    "unknown_key": (1, "source", "unknown-key"),
    "unknown_deck_key": (0, "appendix", "unknown-field"),
    "unknown_pattern": (2, "pattern", "unknown-pattern"),
}


def fixture(name: str) -> Any:
    return read_deck(FileSystem(), FIXTURES / f"{name}.yaml")


def test_the_valid_fixture_passes_the_check_and_the_schema() -> None:
    deck = fixture("valid")

    assert check_deck(deck, LAYOUTS) == []
    assert list(SCHEMA.iter_errors(deck)) == []


@pytest.mark.parametrize("name", sorted(INVALID))
def test_each_invalid_fixture_fails_naming_the_slide_and_field(name: str) -> None:
    findings = check_deck(fixture(name), LAYOUTS)

    assert [(f.slide, f.field, f.code) for f in findings] == [INVALID[name]]


@pytest.mark.parametrize("name", sorted(INVALID))
def test_the_generated_schema_rejects_each_invalid_fixture(name: str) -> None:
    assert not SCHEMA.is_valid(fixture(name))


def test_a_check_runs_where_the_settings_cannot_be_read() -> None:
    """Only build, pptx and preflight read the settings (src/config.py): a broken one stops no
    check. Takes over a second: PORT comes from the environment, so the check runs in a process
    of its own."""
    run = subprocess.run(
        [sys.executable, "-m", "src.cli", "check", str(FIXTURES / "valid.yaml")],
        cwd=ROOT,
        env={**os.environ, "PORT": "not a number"},
        capture_output=True,
        text=True,
        check=False,
    )

    assert (run.returncode, run.stdout, run.stderr) == (0, "", "")


def test_a_value_outside_the_allowed_list_names_the_allowed_values() -> None:
    (finding,) = check_deck(fixture("bad_value"), LAYOUTS)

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
    ids=[
        "the deck is a list",
        "no slides",
        "an unknown top-level key",
        "an empty slide list",
        "slides is text",
        "meta is text",
        "a slide is text",
        "a slide names no layout",
    ],
)
def test_a_malformed_deck_is_a_finding_not_a_crash(
    deck: Any, code: str, field: str
) -> None:
    findings = check_deck(deck, LAYOUTS)

    assert (code, field) in [(f.code, f.field) for f in findings]


@pytest.mark.parametrize(
    ("title", "code"),
    [
        (None, "missing-field"),
        ("", "missing-field"),
        (True, "bad-type"),
        ([1], "bad-type"),
    ],
    ids=["absent", "empty", "a boolean", "a list"],
)
def test_a_required_text_field_rejects_empty_and_non_text_values(
    title: Any, code: str
) -> None:
    deck = {"meta": {"title": "T"}, "slides": [{"pattern": "cover", "title": title}]}

    (finding,) = check_deck(deck, LAYOUTS)

    assert (finding.slide, finding.field, finding.code) == (1, "title", code)


def test_a_text_field_accepts_a_number_and_rejects_a_bool() -> None:
    deck = {"meta": {"title": 2026}, "slides": [{"pattern": "cover", "title": 3.5}]}

    assert check_deck(deck, LAYOUTS) == []
    assert SCHEMA.is_valid(deck)
    deck["meta"]["title"] = True
    assert [f.code for f in check_deck(deck, LAYOUTS)] == ["bad-type"]
    assert not SCHEMA.is_valid(deck)


@pytest.mark.parametrize(
    ("meta", "slide", "valid"),
    [
        ({"footer": "Our line"}, {}, True),
        ({"footer": False}, {"footer": False}, True),
        ({"footer": True}, {}, False),
        ({}, {"footer": True}, False),
        ({}, {"footer": "Our line"}, False),
    ],
    ids=["meta text", "false", "meta true", "slide true", "slide text"],
)
def test_footer_is_text_or_false_in_meta_and_only_false_on_a_slide(
    meta: dict[str, Any], slide: dict[str, Any], valid: bool
) -> None:
    deck = {
        "meta": {"title": "T", **meta},
        "slides": [{"pattern": "statement", "text": "A", **slide}],
    }

    findings = check_deck(deck, LAYOUTS)

    assert (findings == []) is valid
    assert [f.field for f in findings] == ([] if valid else ["footer"])
    assert SCHEMA.is_valid(deck) is valid


def test_mark_is_a_field_of_the_cover_and_the_closing_only() -> None:
    for pattern, title in (("cover", "A"), ("closing", "B"), ("statement", None)):
        slide = {"pattern": pattern, "mark": False}
        slide |= {"title": title} if title else {"text": "C"}
        deck = {"meta": {"title": "T"}, "slides": [slide]}

        assert (check_deck(deck, LAYOUTS) == []) is (pattern != "statement")


def test_two_unknown_keys_in_a_source_map_name_both_keys() -> None:
    source = {"text": "Annual report", "page": 4, "chapter": 2}
    deck = {"meta": {"title": "T"}, "slides": [{"pattern": "cover", "title": "A"}]}
    deck["slides"][0]["source"] = source

    (finding,) = check_deck(deck, LAYOUTS)

    assert (finding.slide, finding.field, finding.code) == (1, "source", "unknown-key")
    assert finding.message == (
        "slide 1 (cover): unknown key 'page', 'chapter' in 'source'"
    )
    assert not SCHEMA.is_valid(deck)


def test_check_prints_one_line_per_finding_and_exits_1(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["check", str(FIXTURES / "unknown_field.yaml")]) == 1
    assert capsys.readouterr().out == "slide 1 (cover): unknown field 'subtitel'\n"


def test_check_exits_0_on_a_valid_deck(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["check", str(FIXTURES / "valid.yaml")]) == 0
    assert capsys.readouterr().out == ""


# A retired style name (src/styles/retired.py, RETIRED_STYLES) is a finding naming its
# replacement; the old names are written only there.
@pytest.mark.parametrize(
    ("style", "replacement"),
    [*RETIRED_STYLES.items(), ("atw-deep-water", None), ("atw-chart-room", None)],
    ids=[*(f"retired {old}" for old in RETIRED_STYLES), "deep water", "chart room"],
)
def test_a_retired_style_in_meta_is_a_finding_naming_its_replacement(
    style: str, replacement: str | None
) -> None:
    deck = {
        "meta": {"title": "T", "style": style},
        "slides": [{"pattern": "cover", "title": "A"}],
    }

    findings = check_deck(deck, LAYOUTS)

    assert [(f.slide, f.field, f.code, f.message) for f in findings] == (
        []
        if replacement is None
        else [
            (
                0,
                "style",
                "renamed-style",
                f"meta: 'style' {style} was renamed; use {replacement}",
            )
        ]
    )


def test_the_retired_styles_name_the_design_system_s_themes() -> None:
    assert sorted(RETIRED_STYLES.values()) == ["atw-chart-room", "atw-deep-water"]


def test_check_fails_a_deck_naming_a_retired_style(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (old, new), *_ = RETIRED_STYLES.items()
    deck = tmp_path / "deck.yaml"
    deck.write_text(
        f"meta:\n  title: T\n  style: {old}\nslides:\n  - pattern: cover\n    title: A\n"
    )

    assert main(["check", str(deck)]) == 1
    assert capsys.readouterr().out == f"meta: 'style' {old} was renamed; use {new}\n"


# A number that cannot fit its layout (the contract's `fit`): a finding, never a broken slide.

TOO_LONG = FIXTURES / "bignum_too_long.yaml"


def test_a_bignum_value_too_long_to_fit_is_one_finding_naming_slide_and_field(
    capsys: pytest.CaptureFixture[str],
) -> None:
    limit = LAYOUTS["bignum"].number_fit["value"]

    assert main(["check", str(TOO_LONG)]) == 1

    assert capsys.readouterr().out == (
        f"slide 1 (bignum): 'value' shows 20 characters; at most {limit}\n"
    )
    (finding,) = check_deck(fixture("bignum_too_long"), LAYOUTS)
    assert (finding.slide, finding.field, finding.code) == (1, "value", "too-long")


def test_a_bignum_value_too_long_to_fit_fails_the_build_writing_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "deck.html"

    assert main(["build", str(TOO_LONG), "-o", str(out)]) == 1

    assert "slide 1 (bignum): 'value' shows 20" in capsys.readouterr().err
    assert not out.exists()


def test_the_bignum_example_and_default_slide_fit() -> None:
    example = read_deck(
        FileSystem(), ROOT / "src" / "layouts" / "bignum" / "example.yaml"
    )
    default = {"meta": {"title": "T"}, "slides": [{"use": "metrics/one-big-number"}]}
    resolved, findings = resolve_uses(default, LIBRARY)

    assert findings == []
    assert check_deck(example, LAYOUTS) == []
    assert check_deck(resolved, LAYOUTS) == []


def test_check_reports_an_unreadable_deck(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["check", str(tmp_path / "missing.yaml")]) == 1
    assert capsys.readouterr().out.startswith("missing.yaml: cannot be read")


def test_schema_writes_the_deck_schema_to_a_file(tmp_path: Path) -> None:
    out = tmp_path / "deck.schema.json"

    assert main(["schema", "-o", str(out)]) == 0

    schema = json.loads(out.read_text(encoding="utf-8"))
    assert schema == build_deck_schema(LAYOUTS, LIBRARY)
    Draft202012Validator.check_schema(schema)


def test_schema_prints_to_stdout_with_each_field_described(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["schema"]) == 0

    schema = json.loads(capsys.readouterr().out)
    slides, uses = schema["properties"]["slides"]["items"]["oneOf"]
    assert uses["properties"]["use"]["enum"] == sorted(LIBRARY)
    assert slides["properties"]["pattern"]["enum"] == sorted(LAYOUTS)
    branches = {b["if"]["properties"]["pattern"]["const"]: b for b in slides["allOf"]}
    assert set(branches) == set(LAYOUTS)
    cover = branches["cover"]
    fields = cover["then"]["properties"]
    assert set(fields) == set(LAYOUTS["cover"].model_fields)
    assert all(f.get("description") for f in fields.values())
    assert cover["then"]["additionalProperties"] is False


# A slide naming a default slide of the library (`use:`), resolved before the strict check.


def _hook_entries() -> str:
    return ", ".join(sorted(n for n in LIBRARY if n.startswith("hook/")))


def test_an_unknown_use_fails_the_check_naming_the_slide_and_the_kind_s_entries(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["check", str(FIXTURES / "unknown_use.yaml")]) == 1
    assert capsys.readouterr().out == (
        f"slide 1: unknown use 'hook/nowhere'; known entries of 'hook': "
        f"{_hook_entries()}\n"
    )


def test_an_unknown_use_fails_the_build_writing_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "deck.html"

    assert main(["build", str(FIXTURES / "unknown_use.yaml"), "-o", str(out)]) == 1
    assert capsys.readouterr().err == (
        f"unknown_use.yaml: slide 1: unknown use 'hook/nowhere'; known entries of "
        f"'hook': {_hook_entries()}\n"
    )
    assert not out.exists()


@pytest.mark.parametrize(
    ("use", "code", "message"),
    [
        ("metric/three-numbers", "unknown-use", "nearest entries: metrics/three-num"),
        ("hook", "bad-value", "'use' must be a library entry as '<kind>/<variant>'"),
        (42, "bad-value", "'use' must be a library entry as '<kind>/<variant>'"),
    ],
    ids=["an unknown kind", "no variant", "a number"],
)
def test_a_use_that_names_no_entry_is_a_finding(
    use: Any, code: str, message: str
) -> None:
    deck = {"meta": {"title": "T"}, "slides": [{"use": use}]}

    (finding,) = resolve_uses(deck, LIBRARY)[1]

    assert (finding.slide, finding.field, finding.code) == (1, "use", code)
    assert finding.message.startswith("slide 1: ")
    assert message in finding.message


def test_a_resolved_slide_is_checked_like_any_other() -> None:
    deck = {"meta": {"title": "T"}, "slides": [{"use": "quote/peer-words", "x": 1}]}

    resolved, findings = resolve_uses(deck, LIBRARY)

    assert findings == []
    (finding,) = check_deck(resolved, LAYOUTS)
    assert finding.message == "slide 1 (quote): unknown field 'x'"


def test_the_schema_accepts_use_slides_and_their_layout_s_fields() -> None:
    assert list(SCHEMA.iter_errors(read_deck(FileSystem(), DEFAULT_DECK))) == []
    fixture_deck = read_deck(
        FileSystem(), FIXTURES.parent / "library" / "use_three.yaml"
    )
    assert list(SCHEMA.iter_errors(fixture_deck)) == []


@pytest.mark.parametrize(
    "slide",
    [
        {"use": "hook/nowhere"},
        {"use": "quote/peer-words", "subtitle": "Not a quote field"},
        {"use": "quote/peer-words", "pattern": "cover", "title": "T"},
    ],
    ids=["an unknown use", "a field the entry's layout lacks", "pattern and use"],
)
def test_the_schema_rejects_a_use_slide_the_check_would_reject(
    slide: dict[str, Any],
) -> None:
    assert not SCHEMA.is_valid({"meta": {"title": "T"}, "slides": [slide]})
