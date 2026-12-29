"""The browsers that can read a page, in the order they are looked for, and where each is
installed. The first one on the machine is used; none is ever installed (ADR-012). Pure but for
the two lookups, which are handed in."""

import os
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Browser:
    """A browser: its command names on PATH, then its standard install places on macOS and
    Windows, ``~`` being the user's home."""

    name: str
    commands: tuple[str, ...]
    places: tuple[str, ...]


BROWSERS = (
    Browser(
        "Chrome",
        ("google-chrome", "google-chrome-stable"),
        (
            "/opt/google/chrome/chrome",
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "~/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            r"~\AppData\Local\Google\Chrome\Application\chrome.exe",
        ),
    ),
    Browser(
        "Edge",
        ("microsoft-edge", "microsoft-edge-stable"),
        (
            "/opt/microsoft/msedge/msedge",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
            "~/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ),
    ),
    Browser(
        "Chromium",
        ("chromium", "chromium-browser"),
        (
            "/snap/bin/chromium",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
            "~/Applications/Chromium.app/Contents/MacOS/Chromium",
            r"~\AppData\Local\Chromium\Application\chrome.exe",
        ),
    ),
)


def find_browser(
    which: Callable[[str], str | None] = shutil.which,
    exists: Callable[[str], bool] = os.path.isfile,
    home: str = os.path.expanduser("~"),
) -> Path | None:
    """The first installed browser of ``BROWSERS``, or None. ``which`` finds a command name on
    PATH and ``exists`` tells whether a file does."""
    for browser in BROWSERS:
        for command in browser.commands:
            if found := which(command):
                return Path(found)
        for place in browser.places:
            path = place.replace("~", home, 1)
            if exists(path):
                return Path(path)
    return None
