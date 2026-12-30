"""Which browser reads a page (src/browser/): Chrome before Edge before Chromium wherever each
system installs them, and the default browser only when none is found. An export that gets no
reading writes nothing and says on one line what to do. The start, the opener and the page
service are fakes: no browser opens and no socket is used."""

import argparse
import json
import threading
import time
import webbrowser
from collections.abc import Callable, Collection
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import Self

import pytest
from building import DECK, FakeFiles
from test_page_reading_unit import READING

from src.browser.capture import Machine, capture
from src.browser.find import find_browser
from src.browser.start import open_default_browser
from src.cli import rendered_page_reader
from src.config import Settings
from src.deck.layouts import load_layouts, models
from src.powerpoint import command as pptx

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


OUT = Path("/decks/deck.pptx")
COVER = """meta: {title: Tracer, style: neutral-light}
slides:
  - {pattern: cover, title: The title}
"""
# The reading of one slide without pictures, as the cover has none, whose texts all fit.
ANSWER = json.dumps({**READING, "slides": READING["slides"][1:]}).encode()
CHROME = Path("/usr/bin/google-chrome")
SOON, LATE = 0.01, 5.0  # seconds: a limit that is waited for, and one that never is


class FakeService:
    """The page service without a socket; what is posted to it is set by the fake opener."""

    address = "http://127.0.0.1:1/page"

    def __init__(self) -> None:
        self.posted: bytes | None = None
        self.stopped = False

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.stopped = True

    def result(self, limit: float, ended: Callable[[], bool]) -> bytes | None:
        end = time.monotonic() + limit
        while self.posted is None and not ended() and time.monotonic() < end:
            time.sleep(0.001)
        return self.posted


@dataclass
class Desk:
    """A person's machine: the browser installed, whether it starts and closes at once, what the default browser
    does with an address (``answers``, ``refuses``, ``silent`` or ``blocks``), and whether the
    machine lets a page be served."""

    installed: Path | None = None
    starts: bool = True
    closes: bool = False
    default: str = "silent"
    serves: bool = True
    service: FakeService = field(default_factory=FakeService)
    started: list[tuple[Path, str]] = field(default_factory=list)
    opened: list[str] = field(default_factory=list)
    released: threading.Event = field(default_factory=threading.Event)

    def serve(self, page: str) -> FakeService:
        if not self.serves:
            raise PermissionError(13, "Permission denied")
        return self.service

    def start(
        self, browser: Path, address: str
    ) -> AbstractContextManager[Callable[[], bool]]:
        self.started.append((browser, address))
        if not self.starts:
            raise OSError(8, "Exec format error")
        return nullcontext(lambda: self.closes)

    def open_default(self, address: str) -> bool:
        self.opened.append(address)
        if self.default == "answers":
            self.service.posted = ANSWER
        if self.default == "blocks":
            self.released.wait(LATE)
        return self.default != "refuses"

    def export(self, limit: float) -> tuple[int, FakeFiles]:
        """The exit code and the files of ``pitch pptx`` run at this desk."""
        machine = Machine(
            find=lambda: self.installed,
            start=self.start,
            open_default=self.open_default,
            serve=self.serve,
        )
        files, config = FakeFiles({DECK: COVER}), Settings()
        found = load_layouts(files)
        args = argparse.Namespace(deck=DECK, out=OUT, style=None)
        read = partial(capture, machine=machine, limit=limit)
        check_media, reader = rendered_page_reader(args, files, config, found, read)
        handed = pptx.Handed(files, config, models(found), {}, check_media, reader)
        try:
            return pptx.run(args, handed), files
        finally:
            self.released.set()


def test_without_an_installed_browser_the_default_browser_reads_the_page(
    capsys: pytest.CaptureFixture[str],
) -> None:
    desk = Desk(default="answers")

    code, files = desk.export(LATE)

    assert (code, capsys.readouterr().err) == (0, "")
    assert list(files.binary) == [OUT]
    assert (desk.opened, desk.started) == ([FakeService.address], [])


INSTALL = "install Chrome, Edge or Chromium"
# The machine, the limit, and what the one line names.
UNREAD: dict[str, tuple[Desk, float, Collection[str]]] = {
    "no browser at all": (
        Desk(default="refuses"), LATE, (INSTALL, "set a default browser"),
    ),
    "a silent default browser": (
        Desk(), SOON, ("default browser", "0.01 seconds", "leave the tab open", INSTALL),
    ),
    "a default browser that blocks": (
        Desk(default="blocks"), SOON, ("default browser", "0.01 seconds"),
    ),
    "a silent installed browser": (
        Desk(CHROME), SOON, (str(CHROME), "0.01 seconds", "update or repair"),
    ),
    "an installed browser that closes": (
        Desk(CHROME, closes=True), LATE, (str(CHROME), "closed before it answered"),
    ),
    "an installed browser that does not start": (
        Desk(CHROME, starts=False), LATE, (str(CHROME), "Exec format", "update or repair"),
    ),
    "a page that cannot be served to the default browser": (
        Desk(serves=False), LATE, ("could not be served", "Permission denied", "127.0.0.1"),
    ),
    "a page that cannot be served to an installed browser": (
        Desk(CHROME, serves=False), LATE, ("could not be served", "Permission denied"),
    ),
}  # fmt: skip


@pytest.mark.parametrize(("desk", "limit", "named"), UNREAD.values(), ids=UNREAD)
def test_an_export_without_a_reading_writes_nothing_and_says_what_to_do(
    desk: Desk,
    limit: float,
    named: Collection[str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, files = desk.export(limit)

    out, err = capsys.readouterr()
    assert (code, out, files.binary) == (1, "", {})
    (line,) = err.splitlines()
    assert [part for part in (*named, "run this again") if part not in line] == []
    assert desk.service.stopped == desk.serves
    # The default browser is tried only when none is installed, and only once; without a page
    # to show, no browser is.
    assert len(desk.opened) == (1 if desk.serves and not desk.installed else 0)
    assert len(desk.started) == (1 if desk.serves and desk.installed else 0)


@pytest.mark.parametrize("outcome", [True, False, webbrowser.Error("no browser")])
def test_the_opener_tells_whether_a_default_browser_opened(
    outcome: bool | webbrowser.Error, monkeypatch: pytest.MonkeyPatch
) -> None:
    addresses: list[str] = []

    def open_new_tab(address: str) -> bool:
        addresses.append(address)
        if isinstance(outcome, webbrowser.Error):
            raise outcome
        return outcome

    monkeypatch.setattr(webbrowser, "open_new_tab", open_new_tab)

    assert open_default_browser(FakeService.address) is (outcome is True)
    assert addresses == [FakeService.address]
