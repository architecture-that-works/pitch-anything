"""A page opened in a browser and what its script posts back: the finder, the local page service
and the way in, an installed browser or else the default one, in one call. It knows neither
decks nor what the page says."""

import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from src.browser.find import BROWSERS, find_browser
from src.browser.serve import LIMIT, PageService, Service
from src.browser.start import (
    OpenDefault,
    StartBrowser,
    open_browser,
    open_default_browser,
)


class CaptureError(Exception):
    """The page could not be read; the message is one line for the user."""


class ServeError(CaptureError):
    """This machine does not let the page be served."""


class NoBrowserError(CaptureError):
    """No browser of ``BROWSERS`` is installed and no default browser can be opened."""


class BrowserStartError(CaptureError):
    """The browser found does not start."""


class BrowserClosedError(CaptureError):
    """The browser ended before the page posted anything."""


class NoAnswerError(CaptureError):
    """The page posted nothing in time."""


@dataclass(frozen=True)
class Machine:
    """What a capture uses of the machine; a test replaces any of it."""

    find: Callable[[], Path | None] = find_browser
    start: StartBrowser = open_browser
    open_default: OpenDefault = open_default_browser
    serve: Callable[[str], Service] = PageService


_REAL = Machine()
*_OTHERS, _LAST = (b.name for b in BROWSERS)
_INSTALL = f"install {', '.join(_OTHERS)} or {_LAST}"


def capture(page: str, machine: Machine = _REAL, limit: float = LIMIT) -> bytes:
    """What the script of ``page`` (HTML) posts to its own address, as posted. The default
    browser is opened only when none of ``BROWSERS`` is installed. CaptureError when the page
    cannot be served, no browser can be opened, the one found does not start or closes before
    anything comes, or nothing comes within ``limit`` seconds."""
    browser = machine.find()
    try:
        serving = machine.serve(page)
    except OSError as err:
        raise ServeError(
            f"the page could not be served on this machine ({err.strerror or err}); let this "
            "command listen on 127.0.0.1 and run this again"
        ) from err
    with serving as service:
        if browser is None:
            return _from_default(service, machine, limit)
        return _from_installed(browser, service, machine, limit)


def _from_installed(
    browser: Path, service: Service, machine: Machine, limit: float
) -> bytes:
    try:
        with machine.start(browser, service.address) as ended:
            result = service.result(limit, ended)
            # Asked here: leaving the context ends the browser.
            closed = result is None and ended()
    except OSError as err:
        raise BrowserStartError(
            f"{browser} could not be started ({err.strerror or err}); update or repair it "
            "and run this again"
        ) from err
    if closed:
        raise BrowserClosedError(
            f"{browser} closed before it answered; check that it opens, then run this again"
        )
    if result is None:
        raise NoAnswerError(
            f"{browser} did not answer within {limit:g} seconds; run this again, or update "
            "or repair that browser"
        )
    return result


def _from_default(service: Service, machine: Machine, limit: float) -> bytes:
    refused = threading.Event()

    def open_page() -> None:
        if not machine.open_default(service.address):
            refused.set()

    # In a thread of its own: a text browser holds its caller until the person leaves it.
    threading.Thread(target=open_page, daemon=True).start()
    result = service.result(limit, refused.is_set)
    if result is not None:
        return result
    if refused.is_set():
        raise NoBrowserError(
            f"no browser could be opened to read the slides with; {_INSTALL}, or set a "
            "default browser, and run this again"
        )
    raise NoAnswerError(
        f"the default browser did not answer within {limit:g} seconds; run this again and "
        f"leave the tab open until it says that it can be closed, or {_INSTALL}"
    )
