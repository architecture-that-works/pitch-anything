"""Headless browser helper. Uses Playwright with its own Chromium, or falls back to a system Chrome."""
import shutil
from contextlib import contextmanager

from playwright.sync_api import sync_playwright

VIEWPORTS = {
    "desktop": (1600, 900),
    "laptop": (1280, 720),
    "phone": (390, 844),
}
CANDIDATES = ["google-chrome", "chromium", "chromium-browser", "google-chrome-stable"]


@contextmanager
def browser():
    with sync_playwright() as p:
        try:
            b = p.chromium.launch(args=["--no-sandbox"])
        except Exception:
            exe = next((shutil.which(c) for c in CANDIDATES if shutil.which(c)), None)
            if not exe:
                raise SystemExit("No headless browser found. Install one with: python -m playwright install chromium")
            b = p.chromium.launch(executable_path=exe, args=["--no-sandbox"])
        try:
            yield b
        finally:
            b.close()


def open_deck(b, html_path, vp="desktop", reduced=True):
    w, h = VIEWPORTS[vp]
    ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1,
                        reduced_motion="reduce" if reduced else "no-preference",
                        has_touch=vp == "phone", is_mobile=vp == "phone")
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.on("console", lambda m: m.type == "error" and errors.append(f"console: {m.text}"))
    page.goto(f"file://{html_path}")
    page.wait_for_function("window.deck && window.deck.index >= 0", timeout=8000)
    page.evaluate("document.fonts && document.fonts.ready")
    return ctx, page, errors


def show(page, i, settle=250):
    page.evaluate("i => { deck.go(i, {instant: true}); deck.revealAll(); document.body.classList.add('idle'); }", i)
    page.wait_for_timeout(settle)
