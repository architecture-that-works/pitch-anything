#!/usr/bin/env python3
"""End-to-end test of Deck Studio, driven like a user with a real mouse.

usage: python tests/studio_e2e.py http://127.0.0.1:8765 /path/to/deck.yaml shots_dir
Selects a region and drags it, resizes with a handle, adds a canvas slide, inserts a shape,
moves it, edits a field, switches style, exports a PDF, and asserts every change landed in deck.yaml.
"""
import sys
import time
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from _browser import browser  # noqa: E402

URL, DECK, OUT = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
OUT.mkdir(parents=True, exist_ok=True)
load = lambda: yaml.safe_load(DECK.read_text())  # noqa: E731
ok = []


def check(cond, msg):
    ok.append((bool(cond), msg))
    print(("PASS " if cond else "FAIL ") + msg)


def settle(page, ms=600):
    page.wait_for_timeout(ms)
    page.wait_for_function("() => !document.querySelector('#frame').contentWindow.deck || true")


def stage_point(page, bx, by):
    """Slide pixel (1600×900) → page pixel."""
    r = page.evaluate("() => { const r = document.querySelector('#stage').getBoundingClientRect(); return [r.left, r.top, r.width / 1600]; }")
    return r[0] + bx * r[2], r[1] + by * r[2]


def region_center(page, name):
    return page.evaluate("""name => { const f = document.querySelector('#frame'), d = f.contentDocument;
      const s = d.querySelectorAll('.slide')[[...document.querySelectorAll('.thumb')].findIndex(t => t.getAttribute('aria-current') === 'true')];
      const el = s.querySelector(`[data-box="${name}"]`); const r = el.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2, r.right, r.bottom]; }""", name)


def drag(page, x0, y0, x1, y1):
    page.mouse.move(x0, y0)
    page.mouse.down()
    for k in range(1, 9):
        page.mouse.move(x0 + (x1 - x0) * k / 8, y0 + (y1 - y0) * k / 8)
        page.wait_for_timeout(16)
    page.mouse.up()


with browser() as b:
    ctx = b.new_context(viewport={"width": 1680, "height": 1000})
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(URL)
    page.wait_for_selector(".thumb img")
    page.wait_for_function("() => { const w = document.querySelector('#frame').contentWindow; return w && w.deck && w.deck.index >= 0; }")
    settle(page, 900)
    page.screenshot(path=str(OUT / "01-studio-open.png"))

    # 1 · select the big number region on slide 6 and drag it right and down
    page.click('.thumb[data-i="5"]')
    settle(page)
    cx, cy, _, _ = region_center(page, "text")
    px, py = stage_point(page, cx, cy)
    page.mouse.click(px, py)
    settle(page, 300)
    check(page.is_visible("#sel"), "clicking a region selects it")
    drag(page, px, py, px + 60, py + 90)
    settle(page, 1500)
    s6 = load()["slides"][5]
    check("boxes" in s6 and "text" in s6["boxes"], f"drag wrote slides[5].boxes.text = {s6.get('boxes', {}).get('text')}")
    page.screenshot(path=str(OUT / "02-drag-region.png"))

    # 2 · resize it from the right handle
    h = page.query_selector('.handle[data-h="e"]').bounding_box()
    drag(page, h["x"] + h["width"] / 2, h["y"] + h["height"] / 2, h["x"] - 80, h["y"] + h["height"] / 2)
    settle(page, 1500)
    w2 = load()["slides"][5]["boxes"]["text"]["w"]
    check(w2 < s6["boxes"]["text"]["w"], f"resize narrowed the box: w {s6['boxes']['text']['w']} → {w2}")

    # 3 · add a canvas slide with the diagram layout
    page.click('[data-menu="m-slide"]')
    page.click('#m-slide [data-layout="diagram"]')
    settle(page, 2500)
    d = load()
    check(d["slides"][6]["pattern"] == "canvas" and d["slides"][6]["layout"] == "diagram", "new canvas slide with diagram layout inserted after slide 6")
    page.screenshot(path=str(OUT / "03-canvas-diagram.png"))

    # 3b · pull a proven slide from the library (it lands after the canvas slide, at index 7)
    page.click('[data-menu="m-slide"]')
    page.click('#m-slide [data-snip="recommendation-ask/the-ask"]')
    settle(page, 2500)
    check(load()["slides"][7]["pattern"] == "decision", "New slide · From your library inserted the-ask (decision) from the snippet library")
    page.click('.thumb[data-i="6"]')
    settle(page, 600)

    # 4 · insert a diamond and drag it into place
    page.click("#b-insert")
    page.click('#m-insert [data-el="diamond"]')
    settle(page, 2000)
    el = [e for e in load()["slides"][6]["elements"] if e.get("shape") == "diamond"]
    check(el, "inserted a diamond shape into elements")
    cx, cy, _, _ = region_center(page, el[0]["id"])
    px, py = stage_point(page, cx, cy)
    page.mouse.click(px, py)
    drag(page, px, py, px + 0, py + 170)
    settle(page, 1500)
    box = [e for e in load()["slides"][6]["elements"] if e.get("id") == el[0]["id"]][0]["box"]
    check(box["y"] > el[0]["box"]["y"] + 5, f"dragging the diamond moved its box down: y {el[0]['box']['y']} → {box['y']}")

    # 5 · edit its label in the inspector
    page.fill('#insp textarea[data-focus]', "Ship it?")
    page.press('#insp textarea[data-focus]', "Tab")
    settle(page, 1800)
    lab = [e for e in load()["slides"][6]["elements"] if e.get("id") == el[0]["id"]][0].get("label")
    check(lab == "Ship it?", f"inspector edit wrote label = {lab!r}")
    page.screenshot(path=str(OUT / "04-shape-inspector.png"))

    # 6 · fill the title placeholder
    cx, cy, _, _ = region_center(page, "title")
    px, py = stage_point(page, cx, cy)
    page.mouse.dblclick(px, py)
    settle(page, 300)
    page.fill('#insp textarea[data-focus]', "From YAML to stage")
    page.press('#insp textarea[data-focus]', "Tab")
    settle(page, 1800)
    t = [e for e in load()["slides"][6]["elements"] if e.get("id") == "title"][0].get("text")
    check(t == "From YAML to stage", "double click + type filled the title placeholder")

    # 7 · undo, then redo
    page.keyboard.press("Escape")
    page.click("#undo")
    settle(page, 1800)
    t_undo = [e for e in load()["slides"][6]["elements"] if e.get("id") == "title"][0].get("text")
    page.click("#redo")
    settle(page, 1800)
    t_redo = [e for e in load()["slides"][6]["elements"] if e.get("id") == "title"][0].get("text")
    check(not t_undo and t_redo == "From YAML to stage", "undo removed the title text, redo restored it")

    # 8 · pin the automatic layout of slide 3 into YAML from the VM render
    page.click('.thumb[data-i="2"]')
    settle(page)
    page.click("#pin")
    settle(page, 1800)
    check("boxes" in load()["slides"][2], f"pin wrote measured boxes: {load()['slides'][2].get('boxes')}")

    # 9 · switch style
    page.select_option("#theme", "atw-chartroom")
    settle(page, 3500)
    check(load()["meta"]["theme"] == "atw-chartroom", "style picker wrote meta.theme")
    page.click('.thumb[data-i="6"]')
    settle(page, 900)
    page.screenshot(path=str(OUT / "05-chartroom-style.png"))
    page.select_option("#theme", "atw-night")
    settle(page, 3500)

    # 10 · check and export
    page.click("#check")
    page.wait_for_function("() => document.querySelector('#status').textContent.includes('errors')", timeout=180000)
    print("check:", page.inner_text("#status"))
    page.screenshot(path=str(OUT / "06-after-check.png"))
    page.click('[data-menu="m-export"]')
    page.click('#m-export [data-pdf=""]')
    page.wait_for_selector("#toast a", timeout=120000)
    href = page.get_attribute("#toast a", "href")
    r = page.request.get(URL + href)
    check(r.ok and r.headers.get("content-type") == "application/pdf" and len(r.body()) > 50000, f"export served {href} as a PDF ({len(r.body()) // 1024} KB)")
    page.screenshot(path=str(OUT / "07-export.png"))
    check(not errors, f"no script errors in the studio page {errors[:2]}")
    ctx.close()

passed = sum(1 for c, _ in ok if c)
print(f"\n{passed}/{len(ok)} passed")
sys.exit(0 if passed == len(ok) else 1)
