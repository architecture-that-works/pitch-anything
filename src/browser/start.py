"""Opening one address in a browser. An installed browser is started without a window and with a
profile of its own, so it neither reads nor changes the user's; the process and the profile are
gone afterwards. The default browser is the user's own: it gets a tab, which stays theirs."""

import os
import signal
import subprocess
import sys
import time
import webbrowser
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager, suppress
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Protocol

_FLAGS = (
    "--headless",
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-gpu",
    "--force-prefers-reduced-motion",
    "--window-size=1600,900",
)
_STOP_SECONDS = 5.0


class StartBrowser(Protocol):
    """``browser`` open on ``address`` for as long as the context lasts; OSError when it
    cannot be started. The context gives a question to ask: has the browser ended?"""

    def __call__(
        self, browser: Path, address: str
    ) -> AbstractContextManager[Callable[[], bool]]: ...


class OpenDefault(Protocol):
    """Open ``address`` in the default browser; False when none can be opened. It may return
    only when the person leaves the browser."""

    def __call__(self, address: str) -> bool: ...


def open_default_browser(address: str) -> bool:
    """The real opener."""
    try:
        return webbrowser.open_new_tab(address)
    except webbrowser.Error:
        return False


@contextmanager
def open_browser(browser: Path, address: str) -> Iterator[Callable[[], bool]]:
    """The real start. On every way out the browser and its children are stopped before the
    profile is deleted. It has ended once its process has, with any exit code."""
    with TemporaryDirectory(
        prefix="pitch-browser-", ignore_cleanup_errors=True
    ) as profile:
        process = subprocess.Popen(
            _arguments(browser, address, profile, _root_on_linux()),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        try:
            yield lambda: process.poll() is not None
        finally:
            _stop(process)


def _arguments(browser: Path, address: str, profile: str, root: bool) -> list[str]:
    """The command line. The sandbox stays on, except as root on Linux, where Chrome refuses
    to start with it."""
    sandbox = ["--no-sandbox"] if root else []
    return [str(browser), *_FLAGS, *sandbox, f"--user-data-dir={profile}", address]


def _root_on_linux() -> bool:
    return sys.platform == "linux" and os.geteuid() == 0


def _stop(process: subprocess.Popen[bytes]) -> None:
    """Stop the browser with its children and wait until they are gone."""
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            capture_output=True,
            check=False,
        )
        process.wait(_STOP_SECONDS)
        return
    with suppress(OSError):
        os.killpg(process.pid, signal.SIGKILL)
    process.wait(_STOP_SECONDS)
    # The children are not ours to wait for: ask until their group is empty.
    end = time.monotonic() + _STOP_SECONDS
    with suppress(OSError):
        while time.monotonic() < end:
            os.killpg(process.pid, 0)
            time.sleep(0.01)
