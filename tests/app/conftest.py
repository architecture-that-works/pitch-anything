"""The application's tests only: the three kinds a test is, and the guard that every test in
this folder carries exactly one of them. The kinds are registered here, not in pyproject.toml,
so the repository, journey and eval tests are not touched. Count a kind with
``uv run pytest tests/app -m <kind> --collect-only -q``."""

from collections.abc import Iterable
from pathlib import Path
from typing import Protocol

import pytest

# The one definition of the kinds; a module sets one of them with ``pytestmark``.
KINDS = {
    "unit": "a decision function on input already in memory or committed (no tmp_path, "
    "socket, subprocess or main(argv))",
    "integration": "drives the command line main(argv, files), over FakeFiles or real files",
    "system": "uses tmp_path, a socket or a subprocess, or checks the repository's shape",
}
APP = Path(__file__).parent


class Mark(Protocol):
    @property
    def name(self) -> str: ...


class Item(Protocol):
    """What the guard reads of a collected test."""

    @property
    def path(self) -> Path: ...

    @property
    def nodeid(self) -> str: ...

    def iter_markers(self, name: str | None = None) -> Iterable[Mark]: ...


def unkinded(items: Iterable[Item], root: Path) -> list[str]:
    """One line per test under ``root`` that carries no kind or more than one: its node id
    and its kinds, or 'none'. Tests outside ``root`` are not looked at."""
    lines = []
    for item in items:
        if not item.path.is_relative_to(root):
            continue
        kinds = sorted({m.name for m in item.iter_markers() if m.name in KINDS})
        if len(kinds) != 1:
            lines.append(f"{item.nodeid}: {', '.join(kinds) or 'none'}")
    return lines


def pytest_configure(config: pytest.Config) -> None:
    for kind, text in KINDS.items():
        config.addinivalue_line("markers", f"{kind}: {text}")


def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    # The hook receives every item of the session, so the guard keeps to this folder.
    lines = unkinded(items, APP)
    if lines:
        heading = f"each test in {APP.name}/ carries exactly one of {', '.join(KINDS)}:"
        raise pytest.UsageError("\n".join([heading, *lines]))
