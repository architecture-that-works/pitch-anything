#!/usr/bin/env python3
"""Deck Studio · a PowerPoint-like editor for cinematic decks, served locally.

  python scripts/studio.py talks/my-talk/deck.yaml [--port 8765] [--host 127.0.0.1]

deck.yaml stays the single source of truth. Every edit in the browser (drag, resize, text, style,
new slides, shapes, placeholders) is written straight back to the YAML, the deck is rebuilt, and the
changed slides are re-rendered headless in this machine. Those renders are the thumbnails and the
measured boxes the inspector shows, so what you see is what the export will be.
Nothing polls. Browsers subscribe to one event stream (/api/events); deck.yaml, the patterns, themes and
engine are watched with OS file events; and with --github the studio subscribes to the repository's
GitHub events (push, pull requests, reviews, comments) through `gh webhook forward`. A push that changes
the deck is pulled and re-rendered; review comments that name a slide link straight to it.

  python scripts/studio.py deck.yaml --github     # deck inside a clone of a GitHub repo
"""
import argparse
import copy
import json
import mimetypes
import queue
import sys
import threading
import time
import traceback
from concurrent.futures import Future
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from PIL import Image  # noqa: E402

from _browser import browser  # noqa: E402
from _events import EventBus, GitHubLink, sse, watch_files  # noqa: E402
from _lib import (MEASURE_BOXES_JS, ROOT, VERSION, available_themes, load_deck, load_patterns, load_raw,  # noqa: E402
                  render, round_box, save_deck, slide_title)
from check import runtime_checks, static_checks  # noqa: E402
from library import get as lib_get, snippets as lib_snippets  # noqa: E402
from export import export_pdf, export_pptx  # noqa: E402

UI = ROOT / "studio"
W, H, TW = 1600, 900, 384


class Renderer(threading.Thread):
    """Owns the headless browser. Playwright objects must stay on one thread, so all work queues here."""

    def __init__(self):
        super().__init__(daemon=True)
        self.q = queue.Queue()
        self.ready = threading.Event()

    def run(self):
        with browser() as b:
            self.b = b
            self.ctx = b.new_context(viewport={"width": W, "height": H}, reduced_motion="reduce")
            self.page = self.ctx.new_page()
            self.loaded = None
            self.ready.set()
            while True:
                fn, args, fut = self.q.get()
                try:
                    fut.set_result(fn(self, *args))
                except Exception as e:  # keep the studio alive, report the error
                    traceback.print_exc()
                    fut.set_exception(e)

    def call(self, fn, *args, timeout=300):
        fut = Future()
        self.q.put((fn, args, fut))
        return fut.result(timeout=timeout)


def _load(r, html, version):
    if r.loaded != (str(html), version):
        r.page.goto(f"file://{html}?v={version}")
        r.page.wait_for_function("window.deck && window.deck.index >= 0", timeout=8000)
        r.page.evaluate("document.documentElement.classList.add('studio'); document.body.classList.add('idle')")
        r.loaded = (str(html), version)


def job_render(r, html, version, indices, thumbs):
    _load(r, html, version)
    out = {}
    for i in indices:
        r.page.evaluate("i => deck.studio(i)", i)
        r.page.wait_for_timeout(60)
        png = thumbs / f"{i + 1:02d}.png"
        r.page.screenshot(path=str(png))
        im = Image.open(png)
        im.resize((TW, TW * H // W), Image.LANCZOS).save(png)
        out[i] = r.page.evaluate(MEASURE_BOXES_JS, i)
    return out


def job_check(r, html, n):
    return runtime_checks(str(html), n, ("desktop", "phone"), r.b)


def job_pdf(r, html, out):
    export_pdf(html, out, r.b)
    return str(out)


def job_pptx(r, deck, html, out):
    export_pptx(deck, html, out, r.b)
    return str(out)


class Studio:
    def __init__(self, deck_path: Path, bus: EventBus):
        self.bus = bus
        self.github = None
        self.path = deck_path.resolve()
        self.base = self.path.parent
        self.out = self.base / "build" / "studio"
        self.thumbs = self.out / "thumbs"
        self.thumbs.mkdir(parents=True, exist_ok=True)
        self.html = self.out / "deck.html"
        self.lock = threading.RLock()
        self.undo, self.redo = [], []
        self.version = 0
        self.measure, self.findings, self.thumb_v = {}, [], {}
        self.renderer = Renderer()
        self.renderer.start()
        self.renderer.ready.wait(60)
        self.mtime = 0
        self.written = self.path.read_text()
        self.rebuild(all_slides=True, reason="start")

    # ---------- build + render ----------
    def rebuild(self, slides=None, all_slides=False, reason="studio", by=None):
        """Build the HTML and announce it at once, then render thumbnails and measure in the VM and announce that."""
        with self.lock:
            self.written = self.path.read_text()      # file events for this content are ours, not new edits
            deck = load_deck(self.path)
            tmp = self.html.with_suffix(".tmp")
            tmp.write_text(render(deck, self.base))
            tmp.replace(self.html)                    # atomic, a loading iframe never sees half a file
            self.version += 1
            v = self.version
            self.mtime = self.path.stat().st_mtime
            n = len(deck["slides"])
            self.findings = static_checks(deck)
            idx = list(range(n)) if all_slides or slides is None else [i for i in slides if 0 <= i < n]
            for k in list(self.measure):
                if k >= n:
                    self.measure.pop(k)
        self.bus.publish("state", version=v, reason=reason, by=by, slides=idx)
        t0 = time.time()
        res = self.renderer.call(job_render, self.html, v, idx, self.thumbs)
        with self.lock:
            self.measure.update(res)
            for i in idx:
                self.thumb_v[i] = v
            self.rendered = max(getattr(self, "rendered", 0), v)
        self.bus.publish("render", version=v, slides=idx, seconds=round(time.time() - t0, 2))
        print(f"studio · v{v} · {reason}{' · ' + by if by else ''} · {len(idx)} slides rendered in {time.time() - t0:.1f}s", flush=True)

    def mutate(self, fn, slides=None, structural=False):
        with self.lock:
            before = self.path.read_text()
            raw = load_raw(self.path)
            result = fn(raw)
            save_deck(self.path, raw)
            self.written = self.path.read_text()
            if self.path.read_text() != before:
                self.undo.append(before)
                self.undo = self.undo[-200:]
                self.redo.clear()
        self.rebuild(None if structural else slides, all_slides=structural)
        return result

    def restore(self, src, dst):
        with self.lock:
            if not src:
                return False
            dst.append(self.path.read_text())
            self.path.write_text(src.pop())
            self.written = self.path.read_text()
        self.rebuild(all_slides=True)
        return True

    def on_file(self, p: Path):
        """OS file event: deck.yaml edited elsewhere, or the engine, patterns or themes changed."""
        try:
            if p == self.path:
                if self.path.exists() and self.path.read_text() != self.written:
                    self.rebuild(all_slides=True, reason="disk")
            elif p.suffix in (".html", ".css", ".js", ".yaml"):
                self.rebuild(all_slides=True, reason="engine", by=p.name)
        except Exception:
            traceback.print_exc()

    # ---------- state ----------
    def state(self):
        with self.lock:
            deck = load_deck(self.path)
            pats = load_patterns()
            raw = load_raw(self.path)
            slides = []
            for i, s in enumerate(deck["slides"]):
                pm = pats.get(s.get("pattern"), {})
                slides.append({"i": i, "pattern": s.get("pattern"), "title": slide_title(s, pm), "id": s.get("id") or f"slide-{i + 1}",
                               "thumb": f"/thumbs/{i + 1:02d}.png?v={self.thumb_v.get(i, 0)}",
                               "raw": raw["slides"][i], "yaml": {k: yaml.safe_dump(v, sort_keys=False, allow_unicode=True, width=100)
                                                                 for k, v in raw["slides"][i].items() if isinstance(v, (list, dict))}})
            return {
                "file": str(self.path), "version": self.version, "engine": VERSION, "mtime": self.mtime,
                "meta": deck["meta"], "slides": slides,
                "patterns": {k: {"summary": v.get("summary"), "when": v.get("when"), "params": v.get("params"), "example": v.get("example")} for k, v in pats.items()},
                "layouts": list(yaml.safe_load((ROOT / "patterns/canvas.layouts.yaml").read_text())),
                "snippets": [{"id": s["id"], "title": s.get("title"), "concept": s.get("concept"), "minutes": s.get("minutes")} for s in lib_snippets()],
                "themes": available_themes(deck["meta"], self.base),
                "measure": self.measure, "findings": self.findings, "undo": len(self.undo), "redo": len(self.redo),
                "github": self.github.info() if self.github else None, "activity": self.bus.history,
                "rendered": getattr(self, "rendered", 0),
            }


# ---------- edit operations (pure functions on the raw YAML dict) ----------
def set_path(raw, path, value):
    cur = raw
    for k in path[:-1]:
        cur = cur[k] if isinstance(cur, list) else cur.setdefault(k, {})
    last = path[-1]
    if value is None or value == "":
        if isinstance(cur, dict):
            cur.pop(last, None)
        elif isinstance(cur, list) and isinstance(last, int):
            cur.pop(last)
    else:
        cur[last] = value


def find_element(s, name):
    for k, e in enumerate(s.get("elements") or []):
        if (e.get("id") or f"el-{k + 1}") == name:
            return k
    return None


def op_box(raw, i, name, box):
    s = raw["slides"][i]
    k = find_element(s, name) if s.get("pattern") == "canvas" else None
    if k is not None:
        if box:
            s["elements"][k]["box"] = round_box(box)
        return
    boxes = s.setdefault("boxes", {})
    if box:
        boxes[name] = round_box(box)
    else:
        boxes.pop(name, None)
    if not boxes:
        s.pop("boxes", None)


def new_slide(pattern, layout=None):
    pats = load_patterns()
    if pattern == "canvas":
        layouts = yaml.safe_load((ROOT / "patterns/canvas.layouts.yaml").read_text())
        lay = layout or "title-content"
        return {"pattern": "canvas", "title": f"New {lay.replace('-', ' ')} slide", "layout": lay, "elements": copy.deepcopy(layouts.get(lay) or []),
                "notes": "What to say on this slide."}
    ex = copy.deepcopy(pats[pattern].get("example") or {})
    return {"pattern": pattern, **ex, "notes": "What to say on this slide."}


ELEMENT_DEFAULTS = {
    "text": {"type": "text", "style": "body", "text": "Your text", "box": {"x": 30, "y": 40, "w": 40, "h": 12}},
    "title": {"type": "text", "style": "h1", "text": "A title", "box": {"x": 7, "y": 8, "w": 70, "h": 14}},
    "rect": {"type": "shape", "shape": "rect", "fill": "raise", "stroke": "line", "label": "Box", "box": {"x": 40, "y": 40, "w": 20, "h": 18}},
    "round": {"type": "shape", "shape": "round", "fill": "soft", "stroke": "accent", "label": "Step", "box": {"x": 40, "y": 40, "w": 20, "h": 18}},
    "ellipse": {"type": "shape", "shape": "ellipse", "fill": "accent", "label": "Result", "box": {"x": 42, "y": 38, "w": 16, "h": 22}},
    "diamond": {"type": "shape", "shape": "diamond", "fill": "raise", "stroke": "accent", "label": "Choice", "box": {"x": 42, "y": 36, "w": 16, "h": 26}},
    "arrow": {"type": "shape", "shape": "arrow", "stroke": "accent", "box": {"x": 44, "y": 47, "w": 12, "h": 6}},
    "line": {"type": "shape", "shape": "line", "stroke": "line", "box": {"x": 30, "y": 50, "w": 40, "h": 4}},
    "ph-title": {"type": "placeholder", "role": "title", "box": {"x": 7, "y": 8, "w": 86, "h": 14}},
    "ph-body": {"type": "placeholder", "role": "body", "box": {"x": 7, "y": 26, "w": 86, "h": 58}},
    "ph-picture": {"type": "placeholder", "role": "picture", "box": {"x": 55, "y": 12, "w": 38, "h": 70}},
    "mark": {"type": "mark", "box": {"x": 70, "y": 30, "w": 22, "h": 39}},
}


def unique_id(s, base):
    ids = {(e.get("id") or f"el-{k + 1}") for k, e in enumerate(s.get("elements") or [])}
    n = 1
    while f"{base}-{n}" in ids:
        n += 1
    return f"{base}-{n}"


# ---------- http ----------
class Handler(BaseHTTPRequestHandler):
    studio: Studio = None

    def log_message(self, fmt, *args):
        if "/api/" in (args[0] if args else "") and "state" not in args[0]:
            sys.stderr.write("studio · " + (fmt % args) + "\n")

    def send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else (json.dumps(body, ensure_ascii=False, default=str).encode() if ctype == "application/json" else body.encode())
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def file(self, p: Path, ctype=None):
        if not p.exists():
            return self.send(404, {"error": "not found"})
        self.send(200, p.read_bytes(), ctype or mimetypes.guess_type(str(p))[0] or "application/octet-stream")

    def do_GET(self):
        st = self.studio
        u = urlparse(self.path).path
        if u in ("/", "/index.html"):
            return self.file(UI / "index.html", "text/html; charset=utf-8")
        if u in ("/studio.js", "/studio.css"):
            return self.file(UI / u[1:])
        if u == "/deck.html":
            return self.file(st.html, "text/html; charset=utf-8")
        if u.startswith("/thumbs/"):
            return self.file(st.thumbs / Path(unquote(u)).name, "image/png")
        if u.startswith("/export/"):
            return self.file(st.out / Path(unquote(u)).name)
        if u == "/api/state":
            return self.send(200, st.state())
        if u == "/api/events":
            return sse(self, st.bus, {"version": st.version})
        self.send(404, {"error": "not found"})

    def do_POST(self):
        st = self.studio
        u = urlparse(self.path).path
        n = int(self.headers.get("Content-Length") or 0)
        data = self.rfile.read(n)
        if u == "/api/github":                    # webhook delivery from GitHub (via gh webhook forward)
            gh = st.github
            if not gh:
                return self.send(404, {"error": "deck is not in a git repository"})
            if not gh.verify(data, self.headers.get("X-Hub-Signature-256")):
                return self.send(401, {"error": "bad signature"})
            try:
                ev = gh.handle(self.headers.get("X-GitHub-Event", ""), json.loads(data or b"{}"),
                               lambda reason, by: st.rebuild(all_slides=True, reason=reason, by=by))
                return self.send(200, {"ok": True, "event": ev})
            except Exception as e:
                traceback.print_exc()
                st.bus.publish("activity", kind="error", text=f"GitHub event failed: {e}")
                return self.send(500, {"ok": False, "error": str(e)})
        body = json.loads(data or b"{}")
        try:
            res = self.route(st, u, body)
            self.send(200, {"ok": True, **(res or {}), "state": st.state()})
        except Exception as e:
            traceback.print_exc()
            self.send(400, {"ok": False, "error": f"{type(e).__name__}: {e}"})

    def route(self, st, u, b):
        i = b.get("slide")
        if u == "/api/set":                       # {path: [...], value, yaml: bool}
            val = yaml.safe_load(b["value"]) if b.get("yaml") and isinstance(b.get("value"), str) else b.get("value")
            path = b["path"]
            st.mutate(lambda raw: set_path(raw, path, val), slides=[path[1]] if path[0] == "slides" else None, structural=path[0] != "slides")
        elif u == "/api/box":                     # {slide, name, box | null}
            st.mutate(lambda raw: op_box(raw, i, b["name"], b.get("box")), slides=[i])
        elif u == "/api/pin":                     # {slide}
            from measure import pin
            boxes = st.measure.get(i) or {}
            st.mutate(lambda raw: pin(raw, i, boxes), slides=[i])
        elif u == "/api/slides/add":              # {pattern, layout, after} or {snippet, after}
            new = [{k: v for k, v in copy.deepcopy(x).items() if k != "id"} for x in lib_get(b["snippet"])["slides"]] if b.get("snippet") \
                else [new_slide(b["pattern"], b.get("layout"))]
            at = (b.get("after") if b.get("after") is not None else 10 ** 6) + 1
            def ins(raw):
                for k, s in enumerate(new):
                    raw["slides"].insert(min(at + k, len(raw["slides"])), s)
            st.mutate(ins, structural=True)
            return {"slide": at}
        elif u == "/api/slides/delete":
            st.mutate(lambda raw: raw["slides"].pop(i), structural=True)
        elif u == "/api/slides/duplicate":
            st.mutate(lambda raw: raw["slides"].insert(i + 1, {k: v for k, v in copy.deepcopy(raw["slides"][i]).items() if k != "id"}), structural=True)
            return {"slide": i + 1}
        elif u == "/api/slides/move":             # {slide, to}
            def mv(raw):
                s = raw["slides"].pop(i)
                raw["slides"].insert(max(0, min(b["to"], len(raw["slides"]))), s)
            st.mutate(mv, structural=True)
            return {"slide": b["to"]}
        elif u == "/api/element/add":             # {slide, kind}
            def add(raw):
                s = raw["slides"][i]
                if s.get("pattern") != "canvas":
                    raise ValueError("shapes, text boxes and placeholders go on canvas slides")
                e = copy.deepcopy(ELEMENT_DEFAULTS[b["kind"]])
                e["id"] = unique_id(s, b["kind"].replace("ph-", ""))
                s.setdefault("elements", []).append(e)
                return e["id"]
            return {"name": st.mutate(add, slides=[i])}
        elif u == "/api/element/delete":          # {slide, name}
            def rm(raw):
                s = raw["slides"][i]
                k = find_element(s, b["name"])
                if k is not None:
                    s["elements"].pop(k)
            st.mutate(rm, slides=[i])
        elif u == "/api/github/pull":
            st.github.pull(lambda reason, by: st.rebuild(all_slides=True, reason=reason, by=by))
        elif u == "/api/github/push":             # {message}
            done = st.github.push(b.get("message") or "Update deck from Deck Studio")
            st.bus.publish("activity", kind="push", actor="you", text=f"committed and pushed · {done}")
            return {"pushed": done}
        elif u == "/api/undo":
            st.restore(st.undo, st.redo)
        elif u == "/api/redo":
            st.restore(st.redo, st.undo)
        elif u == "/api/check":
            n = len(load_deck(st.path)["slides"])
            st.findings = static_checks(load_deck(st.path)) + st.renderer.call(job_check, st.html, n)
        elif u == "/api/export":                  # {theme, format: pdf|pptx}
            deck = load_deck(st.path)
            if b.get("theme"):
                deck["meta"]["theme"] = b["theme"]
            html = st.out / "export.html"
            html.write_text(render(deck, st.base))
            fmt = "pptx" if b.get("format") == "pptx" else "pdf"
            name = f"{st.path.parent.name}-{deck['meta']['theme']}.{fmt}"
            if fmt == "pptx":
                st.renderer.call(job_pptx, deck, html, st.out / name)
            else:
                st.renderer.call(job_pdf, html, st.out / name)
            return {"pdf" if fmt == "pdf" else "file": f"/export/{name}"}
        else:
            raise ValueError(f"unknown endpoint {u}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("deck", type=Path)
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--github", action="store_true", help="subscribe to the repo's GitHub events with gh webhook forward")
    ap.add_argument("--github-secret", help="webhook secret (generated when omitted)")
    a = ap.parse_args()
    bus = EventBus()
    st = Studio(a.deck, bus)
    try:
        st.github = GitHubLink(st.path, bus, a.github_secret)
    except Exception:
        st.github = None
    Handler.studio = st
    how = watch_files([st.path, ROOT / "engine", ROOT / "patterns", ROOT / "themes"], st.on_file)
    ThreadingHTTPServer.daemon_threads = True
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    print(f"Deck Studio {VERSION} · {st.path}\nopen http://{a.host}:{a.port}\nfile events · {how}", flush=True)
    if st.github:
        print(f"git · {st.github.repo or 'no GitHub remote'} · branch {st.github.branch} · {st.github.rel}", flush=True)
        if a.github:
            print("github ·", st.github.forward(a.port), flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
