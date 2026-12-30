"""The built page in a real browser: the catalog, every layout's example in one deck, is opened
once in an installed browser, headless, at presenting size with reduced motion. It loads without a
script error, ``#slide-<n>``, ``ArrowRight`` and ``End`` show the right slide, and no text lies
outside its slide or is cut off by its box (ADR-012). The judgement of a text is the
application's own, ``src/html/text_fit.js``; the probe that walks the deck and reports is
``fixtures/page_probe.js``. Both are added to a copy of the page and never part of a build."""

import html
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from src.deck.layouts import LAYOUTS_DIR, load_layouts
from src.files import FileSystem
from src.html.reading_copy import load_fit_script, reading_copy
from tests.app.building import build_deck, example, installed_browser

pytestmark = pytest.mark.system

WIDTH, HEIGHT = 1600, 900
OPENED = 2  # neither the first slide nor the last: the page reads its address only when it loads
PROBE = Path(__file__).parent / "fixtures" / "page_probe.js"
# The probe's JSON in the dumped page, its markup escaped.
RESULT = re.compile(r'<pre id="page-probe">([^<]*)</pre>')


def catalog(folder: Path) -> str:
    """The catalog built in ``folder``: one slide per layout from its example, in layout-name
    order, with the journey example's stations and the demo's poster beside the deck."""
    slides = [
        slide
        for name in sorted(load_layouts(FileSystem()))
        for slide in example(name)["slides"]
    ]
    shutil.copy(LAYOUTS_DIR / "demo" / "poster.svg", folder / "poster.svg")
    code, page = build_deck(
        folder, {"meta": example("journey")["meta"], "slides": slides}
    )
    assert code == 0
    return page


def probed(folder: Path, page: str) -> Path:
    """A copy of ``page`` with the fit script and the probe ahead of the page's own script."""
    script = load_fit_script(FileSystem()) + PROBE.read_text(encoding="utf-8")
    copy = folder / "probed.html"
    copy.write_text(reading_copy(page, script), encoding="utf-8")
    return copy


def run(chrome: Path, page: Path) -> dict[str, Any]:
    """The probe's result from one headless run of ``chrome`` opening ``page`` at slide
    ``OPENED``; the test fails, showing the browser's output, when there is none."""
    argv = [
        str(chrome),
        "--headless",
        "--no-sandbox",
        "--no-first-run",
        "--disable-gpu",
        f"--window-size={WIDTH},{HEIGHT}",
        "--force-prefers-reduced-motion",
        "--dump-dom",
        f"{page.as_uri()}#slide-{OPENED}",
    ]
    try:
        done = subprocess.run(
            argv, capture_output=True, text=True, timeout=30, check=False
        )
    except subprocess.TimeoutExpired as timeout:
        pytest.fail(
            f"the browser did not finish in {timeout.timeout} seconds:\n{timeout.stderr}"
        )
    output = f"{done.stdout[-2000:]}\n{done.stderr}"
    match = RESULT.search(done.stdout)
    if not match:
        pytest.fail(f"the browser printed no probe result:\n{output}")
    try:
        return json.loads(html.unescape(match[1]))
    except json.JSONDecodeError:
        pytest.fail(f"the probe's result does not parse:\n{output}")


def problems(result: dict[str, Any]) -> list[str]:
    """One line per script error, wrong move and finding of the probe's result."""
    lines = list(result["errors"])
    lines += [
        f"{m['step']}: expected slide {m['expected']}, shown {m['shown']}"
        for m in result["moves"]
        if m["shown"] != m["expected"]
    ]
    problem = {
        "outside its slide": "lies outside its slide",
        "cut off by its box": "is cut off by its box",
    }
    lines += [
        f'slide {f["slide"]} ({f["layout"]}): "{f["text"]}" {problem[f["problem"]]}'
        for f in result["findings"]
    ]
    return lines


def test_the_catalog_page_loads_moves_and_fits_its_text_in_a_browser(
    tmp_path: Path,
) -> None:
    """Budget 3 seconds (tests/README.md § Time): one browser start, then a build and a walk of
    the whole catalog, one slide per layout."""
    chrome = installed_browser()
    result = run(chrome, probed(tmp_path, catalog(tmp_path)))
    assert len(result["moves"]) == len(load_layouts(FileSystem())) + 1
    lines = problems(result)
    assert lines == [], "\n".join(lines)
