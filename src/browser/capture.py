"""A page opened in an installed browser and what its script posts back: the finder, the local
page service and the browser start in one call. It knows neither decks nor what the page says."""

from collections.abc import Callable
from pathlib import Path

from src.browser.find import BROWSERS, find_browser
from src.browser.serve import LIMIT, PageService
from src.browser.start import StartBrowser, open_browser


class CaptureError(Exception):
    """The page could not be read; the message is one line for the user."""


class NoBrowserError(CaptureError):
    """No browser of ``BROWSERS`` is installed."""


class BrowserStartError(CaptureError):
    """The browser found does not start."""


class BrowserClosedError(CaptureError):
    """The browser ended before the page posted anything."""


class NoAnswerError(CaptureError):
    """The page posted nothing in time."""


def capture(
    page: str,
    find: Callable[[], Path | None] = find_browser,
    start: StartBrowser = open_browser,
    limit: float = LIMIT,
) -> bytes:
    """What the script of ``page`` (HTML) posts to its own address, as posted. CaptureError
    when no browser is installed, it does not start, it closes before anything comes or
    nothing comes within ``limit`` seconds."""
    browser = find()
    if browser is None:
        *others, last = (b.name for b in BROWSERS)
        raise NoBrowserError(
            f"no browser found to read the slides with; install {', '.join(others)} "
            f"or {last} and run this again"
        )
    try:
        with PageService(page) as service, start(browser, service.address) as ended:
            result = service.result(limit, ended)
            # Asked here: leaving the context ends the browser.
            closed = result is None and ended()
    except OSError as err:
        raise BrowserStartError(
            f"{browser} could not be started ({err.strerror or err}); repair or reinstall "
            "it and run this again"
        ) from err
    if closed:
        raise BrowserClosedError(
            f"{browser} closed before it answered; check that it opens, then run this again"
        )
    if result is None:
        raise NoAnswerError(
            f"{browser} did not answer within {limit:g} seconds; check that it opens, then "
            "run this again"
        )
    return result
