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
from src.deck.loader import read_deck
from src.deck.schema import build_deck_schema
from src.deck.structure import Status
from src.files import FileSystem

ROOT = Path(__file__).parents[2]
FIXTURES = Path(__file__).parent / "fixtures" / "check"
LAYOUTS = models(load_layouts(FileSystem()))
SCHEMA = Draft202012Validator(build_deck_schema(LAYOUTS))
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
    """Only a build reads the settings (.env): a broken one stops no check. Takes over a
    second: the settings come from the environment, so the check runs in a process of its own."""
    run = subprocess.run(
        [sys.executable, "-m", "src.cli", "check", str(FIXTURES / "valid.yaml")],
        cwd=ROOT,
        env={**os.environ, "BRAND_PACKS": "not a list"},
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


def test_check_reports_an_unreadable_deck(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["check", str(tmp_path / "missing.yaml")]) == 1
    assert capsys.readouterr().out.startswith("missing.yaml: cannot be read")


def test_schema_writes_the_deck_schema_to_a_file(tmp_path: Path) -> None:
    out = tmp_path / "deck.schema.json"

    assert main(["schema", "-o", str(out)]) == 0

    schema = json.loads(out.read_text(encoding="utf-8"))
    assert schema == build_deck_schema(LAYOUTS)
    Draft202012Validator.check_schema(schema)


def test_schema_prints_to_stdout_with_each_field_described(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["schema"]) == 0

    schema = json.loads(capsys.readouterr().out)
    slides = schema["properties"]["slides"]["items"]
    assert slides["properties"]["pattern"]["enum"] == sorted(LAYOUTS)
    branches = {b["if"]["properties"]["pattern"]["const"]: b for b in slides["allOf"]}
    assert set(branches) == set(LAYOUTS)
    cover = branches["cover"]
    fields = cover["then"]["properties"]
    assert set(fields) == set(LAYOUTS["cover"].model_fields)
    assert all(f.get("description") for f in fields.values())
    assert cover["then"]["additionalProperties"] is False
