"""The local page service (src/browser/serve.py) over a real socket, with no browser: it answers
only under its random path on 127.0.0.1, takes one result and stops on it, or stops without one
when its time is up or the browser has closed."""

import http.client
import sys
import time
from collections.abc import Callable
from contextlib import nullcontext
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from src.browser.capture import (
    BrowserClosedError,
    BrowserStartError,
    Machine,
    NoAnswerError,
    capture,
)
from src.browser.serve import LIMIT, PageService

pytestmark = pytest.mark.system

PAGE = "<p>Größe</p>"


def ask(address: str, method: str, path: str, body: str | None = None) -> tuple:
    """The status and body of one request to the service of ``address``."""
    connection = http.client.HTTPConnection(urlsplit(address).netloc, timeout=5)
    try:
        connection.request(method, path, body)
        response = connection.getresponse()
        return response.status, response.read().decode()
    finally:
        connection.close()


def test_the_service_answers_only_its_path_and_stops_after_one_result() -> None:
    with PageService(PAGE) as service, PageService(PAGE) as other:
        url = urlsplit(service.address)
        assert url.hostname == "127.0.0.1"
        assert url.path != urlsplit(other.address).path

        for path in ("/", f"{url.path}x", urlsplit(other.address).path):
            assert ask(service.address, "GET", path) == (404, "")
            assert ask(service.address, "POST", path, "wrong") == (404, "")
        assert ask(service.address, "GET", url.path) == (200, PAGE)
        assert ask(service.address, "POST", url.path, "first") == (204, "")

        assert service.result() == b"first"
        with pytest.raises(ConnectionRefusedError):
            ask(service.address, "GET", url.path)


def test_a_browser_that_says_nothing_in_time_is_no_answer() -> None:
    addresses: list[str] = []

    def silent(browser: Path, address: str) -> nullcontext[Callable[[], bool]]:
        addresses.append(address)
        return nullcontext(lambda: False)

    with pytest.raises(NoAnswerError, match="did not answer within 0.05 seconds"):
        capture(PAGE, Machine(find=lambda: Path("quiet"), start=silent), limit=0.05)
    with pytest.raises(ConnectionRefusedError):
        ask(addresses[0], "GET", urlsplit(addresses[0]).path)


def test_a_browser_that_closes_before_it_answers_is_named_at_once() -> None:
    # Python refuses the browser's flags and exits by itself, on every system.
    started = time.monotonic()
    with pytest.raises(BrowserClosedError, match="closed before it answered"):
        capture(PAGE, Machine(find=lambda: Path(sys.executable)))
    # The same error would come at the limit; far inside it, so a slow machine passes.
    assert time.monotonic() - started < LIMIT / 2


def test_a_browser_that_does_not_start_is_named(tmp_path: Path) -> None:
    gone = tmp_path / "gone"

    with pytest.raises(BrowserStartError, match="gone could not be started"):
        capture(PAGE, Machine(find=lambda: gone))
