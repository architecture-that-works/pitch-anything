"""Event plumbing for Deck Studio: an in-process event bus streamed to browsers (server-sent events),
a file watcher (no polling where the OS can notify), and a GitHub link fed by webhook events.

Nothing here polls an API. Browsers subscribe to /api/events; GitHub pushes repository events
through `gh webhook forward` (an outbound connection, nothing exposed) to /api/github.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import queue
import re
import secrets
import shutil
import subprocess
import threading
import time
from pathlib import Path


# ---------- event bus ----------
class EventBus:
    def __init__(self, keep=50):
        self.subs: list[queue.Queue] = []
        self.lock = threading.Lock()
        self.history: list[dict] = []
        self.keep = keep
        self.seq = 0

    def publish(self, etype: str, /, **data):
        with self.lock:
            self.seq += 1
            ev = {"id": self.seq, "type": etype, "at": time.time(), **data}
            if etype == "activity":
                self.history = (self.history + [ev])[-self.keep:]
            for q in self.subs:
                q.put(ev)
        return ev

    def subscribe(self) -> queue.Queue:
        q = queue.Queue()
        with self.lock:
            self.subs.append(q)
        return q

    def unsubscribe(self, q):
        with self.lock:
            if q in self.subs:
                self.subs.remove(q)


def sse(handler, bus: EventBus, hello: dict):
    """Serve one browser subscription as text/event-stream until it disconnects."""
    handler.send_response(200)
    handler.send_header("Content-Type", "text/event-stream")
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Connection", "keep-alive")
    handler.end_headers()
    q = bus.subscribe()

    def write(kind, data, eid=None):
        msg = (f"id: {eid}\n" if eid else "") + f"event: {kind}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"
        handler.wfile.write(msg.encode())
        handler.wfile.flush()
    try:
        write("hello", hello)
        while True:
            try:
                ev = q.get(timeout=15)
                write(ev["type"], ev, ev["id"])
            except queue.Empty:
                handler.wfile.write(b": keep-alive\n\n")
                handler.wfile.flush()
    except (BrokenPipeError, ConnectionResetError, OSError):
        pass
    finally:
        bus.unsubscribe(q)


# ---------- file watching ----------
def watch_files(paths: list[Path], on_change, debounce=0.15):
    """Call on_change(path) when any watched file changes. Uses OS notifications through
    watchdog when installed, otherwise falls back to a cheap local stat loop."""
    paths = [p.resolve() for p in paths]
    dirs = sorted({p if p.is_dir() else p.parent for p in paths})
    pending: dict[Path, float] = {}
    lock = threading.Lock()

    def relevant(p: Path):
        return any(p == w or (w.is_dir() and w in p.parents) for w in paths)

    def flush():
        while True:
            time.sleep(debounce / 2)
            now = time.time()
            with lock:
                due = [p for p, t in pending.items() if now - t >= debounce]
                for p in due:
                    pending.pop(p)
            for p in due:
                on_change(p)

    threading.Thread(target=flush, daemon=True).start()
    try:
        from watchdog.events import FileSystemEventHandler
        from watchdog.observers import Observer

        class H(FileSystemEventHandler):
            def on_any_event(self, e):
                if e.event_type not in ("created", "modified", "moved", "deleted", "closed"):
                    return  # ignore opened, closed_no_write and other read-only notifications
                for attr in ("src_path", "dest_path"):
                    p = getattr(e, attr, None)
                    if p and not e.is_directory and relevant(Path(p).resolve()):
                        with lock:
                            pending[Path(p).resolve()] = time.time()

        obs = Observer()
        for d in dirs:
            obs.schedule(H(), str(d), recursive=True)
        obs.daemon = True
        obs.start()
        return "watchdog (OS file events)"
    except ImportError:
        def loop():
            seen = {}
            while True:
                for w in paths:
                    for p in ([w] if w.is_file() else w.rglob("*")):
                        try:
                            m = p.stat().st_mtime
                        except OSError:
                            continue
                        if seen.get(p) not in (None, m):
                            with lock:
                                pending[p] = time.time()
                        seen[p] = m
                time.sleep(0.5)
        threading.Thread(target=loop, daemon=True).start()
        return "stat loop (pip install watchdog for OS file events)"


# ---------- GitHub ----------
def git(root: Path, *args, check=True) -> str:
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(r.stderr.strip() or r.stdout.strip())
    return r.stdout.strip()


SLIDE_RE = re.compile(r"\bslide\s+(\d{1,3})\b", re.I)
GH_EVENTS = "push,pull_request,pull_request_review,pull_request_review_comment,issue_comment"


class GitHubLink:
    """Turns GitHub webhook events into studio events, and pulls the deck when it changes upstream."""

    def __init__(self, deck: Path, bus: EventBus, secret: str | None = None):
        self.deck = deck.resolve()
        self.bus = bus
        self.secret = secret or secrets.token_hex(16)
        self.root = Path(git(self.deck.parent, "rev-parse", "--show-toplevel"))
        self.rel = str(self.deck.relative_to(self.root))
        self.branch = git(self.root, "rev-parse", "--abbrev-ref", "HEAD")
        url = git(self.root, "config", "--get", "remote.origin.url", check=False)
        m = re.search(r"github\.com[:/]([^/]+/[^/.]+?)(?:\.git)?$", url)
        self.repo = m.group(1) if m else None
        self.forwarder = None

    def info(self):
        return {"repo": self.repo, "branch": self.branch, "path": self.rel,
                "forwarding": bool(self.forwarder and self.forwarder.poll() is None),
                "dirty": bool(git(self.root, "status", "--porcelain", "--", self.rel, check=False))}

    # -- subscription --
    def forward(self, port: int):
        """Subscribe to the repository's events with `gh webhook forward`."""
        if not self.repo:
            return "no GitHub origin remote; webhook forwarding needs one"
        if not shutil.which("gh"):
            return "GitHub CLI not found (https://cli.github.com)"
        ext = subprocess.run(["gh", "extension", "list"], capture_output=True, text=True).stdout
        if "gh-webhook" not in ext and "cli/gh-webhook" not in ext:
            return "run once: gh extension install cli/gh-webhook"
        self.forwarder = subprocess.Popen(
            ["gh", "webhook", "forward", f"--repo={self.repo}", f"--events={GH_EVENTS}",
             f"--url=http://127.0.0.1:{port}/api/github", f"--secret={self.secret}"],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

        def pump():
            for line in self.forwarder.stdout:
                print("gh webhook ·", line.rstrip(), flush=True)
            self.bus.publish("activity", kind="system", text="GitHub event subscription ended; restart the studio to resubscribe")
        threading.Thread(target=pump, daemon=True).start()
        return f"subscribed to {self.repo} events ({GH_EVENTS})"

    # -- delivery --
    def verify(self, body: bytes, signature: str | None) -> bool:
        if not signature or not signature.startswith("sha256="):
            return False
        mac = hmac.new(self.secret.encode(), body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(mac, signature[7:])

    def handle(self, event: str, p: dict, rebuild) -> dict:
        actor = (p.get("sender") or {}).get("login") or (p.get("pusher") or {}).get("name") or "someone"
        if event == "ping":
            return self.bus.publish("activity", kind="ping", actor=actor, text=f"GitHub subscription live for {self.repo}")
        if event == "push":
            ref = p.get("ref", "")
            files = sorted({f for c in p.get("commits") or [] for k in ("added", "modified", "removed") for f in c.get(k) or []})
            touches = self.rel in files
            msg = ((p.get("head_commit") or {}).get("message") or "").splitlines()[0:1]
            ev = {"kind": "push", "actor": actor, "ref": ref, "files": files, "touches_deck": touches,
                  "text": f"{actor} pushed to {ref.split('/')[-1]}" + (f" · {msg[0]}" if msg else ""), "url": p.get("compare")}
            if ref == f"refs/heads/{self.branch}" and touches:
                if self.info()["dirty"]:
                    ev["text"] += " · deck.yaml changed upstream while you have unsaved studio work; commit and push or discard, then Pull"
                    ev["conflict"] = True
                else:
                    self.pull(rebuild, actor, background=True)   # answer GitHub fast, render after
                    ev["pulled"] = True
            return self.bus.publish("activity", **ev)
        if event in ("issue_comment", "pull_request_review_comment", "pull_request_review"):
            c = p.get("comment") or p.get("review") or {}
            body = (c.get("body") or "").strip()
            num = (p.get("issue") or p.get("pull_request") or {}).get("number")
            m = SLIDE_RE.search(body)
            return self.bus.publish("activity", kind="comment", actor=(c.get("user") or {}).get("login") or actor,
                                    text=f"#{num} · {body[:240]}", url=c.get("html_url"),
                                    slide=int(m.group(1)) - 1 if m else None)
        if event == "pull_request":
            pr = p.get("pull_request") or {}
            return self.bus.publish("activity", kind="pr", actor=actor, url=pr.get("html_url"),
                                    text=f"#{pr.get('number')} {p.get('action')} · {pr.get('title')}")
        return self.bus.publish("activity", kind="other", actor=actor, text=f"{event} event")

    # -- git actions --
    def pull(self, rebuild, actor="you", background=False):
        git(self.root, "pull", "--ff-only", "origin", self.branch)
        if background:
            threading.Thread(target=rebuild, kwargs={"reason": "github", "by": actor}, daemon=True).start()
        else:
            rebuild(reason="github", by=actor)

    def push(self, message: str):
        if not git(self.root, "status", "--porcelain", "--", self.rel):
            return "nothing to commit"
        git(self.root, "add", "--", self.rel)
        git(self.root, "commit", "-m", message, "--", self.rel)
        git(self.root, "push", "origin", self.branch)
        return git(self.root, "log", "-1", "--format=%h %s")
