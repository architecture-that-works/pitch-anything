"""The preflight's one severity table (src/preflight/rules.py): every rule has exactly one
severity."""

from typing import get_args

import pytest

from src.preflight.rules import SEVERITY, Rule

pytestmark = pytest.mark.unit


def test_every_rule_has_one_severity() -> None:
    assert set(SEVERITY) == set(get_args(Rule))
    assert set(SEVERITY.values()) <= {"error", "warning"}
