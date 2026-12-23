"""The logging helpers (src/utils/m_log.py): setup adds its handlers once, and each helper writes
what it is asked to."""

import logging
from collections.abc import Callable

import pytest

from src.utils.m_log import (
    STAGE,
    STAGE_EMOJI,
    LogLevel,
    _logger,
    f_log,
    f_log_calls,
    f_log_execution,
    setup_logging,
)

pytestmark = pytest.mark.unit

# Logging state is reset between tests by the autouse fixture in tests/conftest.py.


@pytest.mark.parametrize("times", [1, 2], ids=["once", "twice"])
def test_setup_logging_adds_the_console_and_file_handlers_once(times: int) -> None:
    for _ in range(times):
        setup_logging(profile="TEST")

    assert len(_logger.handlers) == 2  # console + file


def _execution() -> None:
    f_log_execution("testproject", start=True)
    f_log_execution("testproject", start=False)


@pytest.mark.parametrize(
    ("level", "write", "shown"),
    [
        (logging.INFO, lambda: f_log("hello world"), ["hello world"]),
        (STAGE, lambda: f_log("run started", level="start"), [STAGE_EMOJI[LogLevel.START]]),
        (logging.INFO, _execution, ["testproject", "execution time"]),
    ],
    ids=["an info line", "a stage with its emoji", "an execution's timing"],
)  # fmt: skip
def test_a_helper_writes_its_line(
    level: int,
    write: Callable[[], None],
    shown: list[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    setup_logging(profile="TEST")

    with caplog.at_level(level, logger="app"):
        write()

    assert all(part in caplog.text.lower() for part in map(str.lower, shown))


def test_f_log_raises_on_error() -> None:
    setup_logging(profile="TEST")
    with pytest.raises(Exception, match="boom"):
        f_log("boom", level="error", raise_exc=True)


def test_f_log_calls_decorator_returns_the_function_s_value() -> None:
    setup_logging(profile="TEST")

    @f_log_calls()
    def my_func() -> int:
        return 42

    assert my_func() == 42
