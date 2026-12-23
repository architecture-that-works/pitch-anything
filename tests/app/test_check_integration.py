"""`pitch schema` on stdout: the schema of every layout and library entry, each field described.
The big number and unknown `use` findings are unit rows (test_check.py, test_library_unit.py);
the check's exit codes are proved in test_pitch_verbs.py."""

import json

import pytest
from test_check import LAYOUTS, LIBRARY

from src.cli import main

pytestmark = pytest.mark.integration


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
