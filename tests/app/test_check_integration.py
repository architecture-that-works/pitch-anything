"""`pitch check` and `pitch schema` on the committed fixtures: one line per finding and exit
1, exit 0 on a valid deck, the big number and unknown `use` findings, and the schema on
stdout."""

import json

import pytest
from test_check import FIXTURES, LAYOUTS, LIBRARY, TOO_LONG, _hook_entries, fixture

from src.cli import main
from src.deck.check import check_deck

pytestmark = pytest.mark.integration


def test_check_prints_one_line_per_finding_and_exits_1(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["check", str(FIXTURES / "unknown_field.yaml")]) == 1
    assert capsys.readouterr().out == "slide 1 (cover): unknown field 'subtitel'\n"


def test_check_exits_0_on_a_valid_deck(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["check", str(FIXTURES / "valid.yaml")]) == 0
    assert capsys.readouterr().out == ""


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


def test_an_unknown_use_fails_the_check_naming_the_slide_and_the_kind_s_entries(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["check", str(FIXTURES / "unknown_use.yaml")]) == 1
    assert capsys.readouterr().out == (
        f"slide 1: unknown use 'hook/nowhere'; known entries of 'hook': "
        f"{_hook_entries()}\n"
    )
