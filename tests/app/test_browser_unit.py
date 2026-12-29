"""Which browser reads a page (src/browser/): Chrome before Edge before Chromium wherever each
system installs them, and none found is one line naming them, before anything is opened."""

from collections.abc import Collection
from pathlib import Path

import pytest

from src.browser.capture import NoBrowserError, capture
from src.browser.find import find_browser

pytestmark = pytest.mark.unit

HOME = "/home/ana"
MAC = "/Applications/{0}.app/Contents/MacOS/{0}"
WINDOWS = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
WINDOWS_EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
WINDOWS_CHROMIUM = HOME + r"\AppData\Local\Chromium\Application\chrome.exe"
# The commands on PATH, the files there are, and the browser used.
FOUND: dict[str, tuple[Collection[str], Collection[str], str | None]] = {
    "Linux, all three": (
        ("chromium", "microsoft-edge", "google-chrome"), (), "/usr/bin/google-chrome",
    ),
    "Linux, no Chrome": (("chromium", "microsoft-edge"), (), "/usr/bin/microsoft-edge"),
    "Linux, Chromium only": (("chromium-browser",), (), "/usr/bin/chromium-browser"),
    "macOS, all three": (
        (), [MAC.format(n) for n in ("Chromium", "Microsoft Edge", "Google Chrome")],
        MAC.format("Google Chrome"),
    ),
    "macOS, no Chrome": (
        (), [MAC.format("Chromium"), MAC.format("Microsoft Edge")],
        MAC.format("Microsoft Edge"),
    ),
    "macOS, for one user": (
        (), [HOME + MAC.format("Chromium")], HOME + MAC.format("Chromium"),
    ),
    "Windows, all three": ((), [WINDOWS_CHROMIUM, WINDOWS_EDGE, WINDOWS], WINDOWS),
    "Windows, no Chrome": ((), [WINDOWS_CHROMIUM, WINDOWS_EDGE], WINDOWS_EDGE),
    "Windows, Chromium only": ((), [WINDOWS_CHROMIUM], WINDOWS_CHROMIUM),
    "an installed Chrome before Edge on PATH": (("microsoft-edge",), [WINDOWS], WINDOWS),
    "none": (("firefox",), ["/usr/bin/firefox"], None),
}  # fmt: skip


@pytest.mark.parametrize(("commands", "files", "used"), FOUND.values(), ids=FOUND)
def test_the_first_installed_browser_is_used(
    commands: Collection[str], files: Collection[str], used: str | None
) -> None:
    found = find_browser(
        lambda name: f"/usr/bin/{name}" if name in commands else None,
        lambda path: path in files,
        HOME,
    )

    assert found == (None if used is None else Path(used))


def test_without_a_browser_a_page_is_not_read_and_the_line_names_what_to_install() -> (
    None
):
    with pytest.raises(NoBrowserError, match="install Chrome, Edge or Chromium"):
        capture("<p>page</p>", find=lambda: None)
