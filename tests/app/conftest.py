"""The application's tests only: the three kinds a test is, and the guard that every test in
this folder carries exactly one of them. The kinds are registered here, not in pyproject.toml,
so the repository, journey and eval tests are not touched. Count a kind with
``uv run pytest tests/app -m <kind> --collect-only -q``. Beside them, two session fixtures
keep the run inside its time budget: each YAML text is parsed and each template source is
compiled once per run (tests/README.md § Time)."""

import copy
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from typing import Any, Protocol

import jinja2
import pytest
import yaml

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


_parsed: dict[tuple[str, type], object] = {}


def remembered_load(load: Callable[..., Any]) -> Callable[..., Any]:
    """``load`` that parses each text once per loader and hands out a deep copy after.
    Only text is remembered; a stream, or a text that does not parse, goes to ``load``."""

    def wrapped(stream: Any, Loader: type) -> Any:
        if not isinstance(stream, str):
            return load(stream, Loader)
        key = (stream, Loader)
        if key not in _parsed:
            _parsed[key] = load(stream, Loader)
        return copy.deepcopy(_parsed[key])

    return wrapped


@pytest.fixture(autouse=True, scope="session")
def _parse_each_yaml_text_once() -> Iterator[None]:
    """Every command reads the slide library and the style registry again, so the same YAML
    text is parsed thousands of times a run: about half its time (profiled on #121). The
    code under test still calls ``yaml.load`` and still gets a fresh value each time; only
    the parsing of a text already seen is skipped. ``yaml.safe_load`` goes through it too."""
    original = yaml.load
    yaml.load = remembered_load(original)
    try:
        yield
    finally:
        yaml.load = original
        _parsed.clear()


_compiled: dict[tuple[object, ...], object] = {}


def settings_of(env: jinja2.Environment) -> tuple[object, ...]:
    """What of an environment the code it compiles a template to depends on."""
    return (
        env.autoescape,
        env.keep_trailing_newline,
        env.trim_blocks,
        env.lstrip_blocks,
        env.optimized,
        env.newline_sequence,
        env.block_start_string,
        env.block_end_string,
        env.variable_start_string,
        env.variable_end_string,
        env.comment_start_string,
        env.comment_end_string,
        env.line_statement_prefix,
        env.line_comment_prefix,
        tuple(sorted(env.extensions)),
        frozenset(env.filters),
        frozenset(env.tests),
    )


def compiled_once(original: Any) -> Any:
    """`original` (Environment.compile) run once per template source and environment
    settings; a source that is not text is compiled every time."""

    def compile_once(  # noqa: PLR0913 - Environment.compile's own parameters
        self: jinja2.Environment,
        source: Any,
        name: str | None = None,
        filename: str | None = None,
        raw: bool = False,
        defer_init: bool = False,
    ) -> Any:
        if not isinstance(source, str):
            return original(self, source, name, filename, raw, defer_init)
        key = (source, name, filename, raw, defer_init, settings_of(self))
        if key not in _compiled:
            _compiled[key] = original(self, source, name, filename, raw, defer_init)
        return _compiled[key]

    return compile_once


@pytest.fixture(autouse=True, scope="session")
def _compile_each_template_once() -> Iterator[None]:
    """The page renderer makes a new Jinja environment per build, so each layout template is
    compiled again for every build: about a fifth of the run (profiled on #121). The code a
    source compiles to depends only on the source and the environment's settings, so it is
    compiled once per both; rendering, globals and filters still run each time."""
    original = jinja2.Environment.compile
    jinja2.Environment.compile = compiled_once(original)  # type: ignore[method-assign]
    try:
        yield
    finally:
        jinja2.Environment.compile = original  # type: ignore[method-assign]
        _compiled.clear()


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
