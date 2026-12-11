#!/usr/bin/env python3
"""Deck Studio event test: no polling, OS file events, and GitHub webhook events end to end.

A bare repository stands in for GitHub; clone A is yours (the studio runs on it), clone B is a teammate.
Webhooks are delivered exactly as `gh webhook forward` delivers them: GitHub's JSON payloads with the
X-GitHub-Event header and an HMAC-SHA256 signature made with the shared secret.

usage: python tests/events_e2e.py shots_dir
"""
import hashlib
import hmac
import json
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from _browser import browser  # noqa: E402

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
SIM, PORT, SECRET, SLUG = Path("/tmp/ghsim"), 8770, "s3cret", "architecture-that-works/demo-deck"
URL = f"http://127.0.0.1:{PORT}"
results = []


def check(c, m):
    results.append(bool(c)); print(("PASS " if c else "FAIL ") + m, flush=True)


def sh(*a, cwd=None):
    return subprocess.run(a, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def git_id(repo):
    sh("git", "config", "user.name", repo.name, cwd=repo); sh("git", "config", "user.email", f"{repo.name}@example.com", cwd=repo)
    sh("git", "config", f"url.{SIM / 'origin.git'}.insteadOf", f"https://github.com/{SLUG}", cwd=repo)
    sh("git", "remote", "set-url", "origin", f"https://github.com/{SLUG}", cwd=repo)


def hook(event, payload, secret=SECRET):
    body = json.dumps(payload).encode()
    sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    req = urllib.request.Request(URL + "/api/github", body, {"X-GitHub-Event": event, "X-Hub-Signature-256": sig, "Content-Type": "application/json"})
    try:
        return urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=60).status
    except urllib.error.HTTPError as e:
        return e.code


def push_payload(repo, actor, message):
    head = sh("git", "rev-parse", "HEAD", cwd=repo)
    return {"ref": "refs/heads/main", "after": head, "repository": {"full_name": SLUG}, "pusher": {"name": actor}, "sender": {"login": actor},
            "compare": f"https://github.com/{SLUG}/compare/{head[:12]}",
            "commits": [{"id": head, "message": message, "added": [], "removed": [], "modified": ["talks/drift/deck.yaml"]}],
            "head_commit": {"id": head, "message": message}}


def edit_file(p, a, b):
    t = p.read_text(); assert a in t, a; p.write_text(t.replace(a, b, 1))


# ---------- repos ----------
shutil.rmtree(SIM, ignore_errors=True); SIM.mkdir()
sh("git", "init", "-q", "--bare", "-b", "main", str(SIM / "origin.git"))
A, B = SIM / "a", SIM / "b"
sh("git", "clone", "-q", str(SIM / "origin.git"), str(A)); git_id(A)
(A / "talks/drift").mkdir(parents=True)
shutil.copy(ROOT / "examples/drift-talk/deck.yaml", A / "talks/drift/deck.yaml")
(A / ".gitignore").write_text("build/\n")
sh("git", "add", ".", cwd=A); sh("git", "commit", "-qm", "Drift talk", cwd=A); sh("git", "push", "-q", "-u", "origin", "main", cwd=A)
sh("git", "clone", "-q", str(SIM / "origin.git"), str(B)); git_id(B)
DA, DB = A / "talks/drift/deck.yaml", B / "talks/drift/deck.yaml"

LOG = OUT / "studio.log"
srv = subprocess.Popen([sys.executable, str(ROOT / "scripts/studio.py"), str(DA), "--port", str(PORT), "--github-secret", SECRET],
                       stdout=open(LOG, "w"), stderr=subprocess.STDOUT, text=True)
while "git ·" not in (LOG.read_text() if LOG.exists() else ""):
    time.sleep(0.3)
print(LOG.read_text(), flush=True)

try:
    with browser() as b:
        page = b.new_context(viewport={"width": 1680, "height": 1000}).new_page()
        calls = []
        page.on("request", lambda r: calls.append((time.time(), r.method, r.url.replace(URL, ""))))
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(URL)
        page.wait_for_selector(".thumb img")
        page.wait_for_function("() => { const w = document.querySelector('#frame').contentWindow; return w && w.deck && w.deck.index >= 0; }")
        title = lambda i: page.inner_text(f'.thumb[data-i="{i}"] .t')  # noqa: E731

        # 1 · idle: no polling
        t0 = time.time(); page.wait_for_timeout(8000)
        idle = [c for c in calls if c[0] > t0 and c[2].startswith("/api/")]
        check(not idle, f"8 s idle: {len(idle)} API requests (the browser only listens to /api/events) {[c[1:] for c in idle][:4]}")
        check(any(c[2] == "/api/events" for c in calls), "browser subscribed to the event stream /api/events")

        # 2 · edit deck.yaml in another editor
        edit_file(DA, "question: Can drift sneak into a project you review every single day?", "question: Can drift sneak into a repo you review daily?")
        t0 = time.time()
        page.wait_for_function("() => document.querySelector('.thumb[data-i=\"1\"] .t').textContent.includes('repo you review daily')", timeout=15000)
        check(True, f"file edited outside the studio showed up in {time.time() - t0:.1f}s via OS file events")
        sh("git", "commit", "-qam", "Shorter hook", cwd=A); sh("git", "push", "-q", "origin", "main", cwd=A)

        # 3 · teammate pushes a change, GitHub delivers the push event
        sh("git", "pull", "-q", "--ff-only", cwd=B)
        edit_file(DB, "text: The agents write the code. My job shifted to *understanding* it.", "text: Agents write the code. I own *understanding* it.")
        sh("git", "commit", "-qam", "Tighten slide 3", cwd=B); sh("git", "push", "-q", "origin", "main", cwd=B)
        t0 = time.time()
        code = hook("push", push_payload(B, "teammate", "Tighten slide 3"))
        check(code == 200, f"signed push event accepted ({code})")
        page.wait_for_function("() => document.querySelector('.thumb[data-i=\"2\"] .t').textContent.includes('I own')", timeout=20000)
        check("Tighten slide 3" in sh("git", "log", "-1", "--format=%s", cwd=A), f"studio pulled the teammate's commit and re-rendered in {time.time() - t0:.1f}s")
        page.wait_for_selector("#toast:not([hidden])")
        check("teammate" in page.inner_text("#toast"), f"toast · {page.inner_text('#toast').splitlines()[0][:80]}")

        # 4 · forged delivery is rejected
        check(hook("push", push_payload(B, "mallory", "x"), secret="wrong") == 401, "delivery with a bad signature is rejected with 401")

        # 5 · review comment that names a slide
        hook("issue_comment", {"action": "created", "issue": {"number": 12}, "sender": {"login": "reviewer"},
                               "comment": {"body": "Slide 4 quote runs long on the phone, can we cut the first clause?", "user": {"login": "reviewer"},
                                           "html_url": f"https://github.com/{SLUG}/pull/12#issuecomment-1"}})
        page.wait_for_function("() => document.querySelector('#toast').textContent.includes('Slide 4')", timeout=10000)
        page.click("#toast [data-go]")
        page.wait_for_timeout(400)
        check(page.get_attribute('.thumb[data-i="3"]', "aria-current") == "true", "review comment toast jumps to slide 4")
        hook("pull_request", {"action": "opened", "sender": {"login": "teammate"}, "pull_request": {"number": 13, "title": "Light theme for the print version", "html_url": f"https://github.com/{SLUG}/pull/13"}})

        # 6 · edit in the studio, then commit and push from the Activity panel
        page.click('.thumb[data-i="9"]'); page.wait_for_timeout(400)
        page.fill('#insp textarea[id$="-sub"]', "I'm cleaning mine up until it passes the whiteboard test.")
        page.press('#insp textarea[id$="-sub"]', "Tab"); page.wait_for_timeout(1800)
        page.click("#b-activity"); page.wait_for_timeout(300)
        page.screenshot(path=str(OUT / "activity.png"))
        page.fill("#gh-msg", "Closing line, from Deck Studio")
        page.click("#gh-push"); page.wait_for_timeout(2500)
        sh("git", "pull", "-q", "--ff-only", cwd=B)
        check(sh("git", "log", "-1", "--format=%s", cwd=B) == "Closing line, from Deck Studio", "Commit and push from the studio reached the remote")

        # 7 · upstream change while the studio has unsaved work → no pull, conflict flagged
        page.keyboard.press("Escape")
        page.click('.thumb[data-i="0"]'); page.wait_for_timeout(300)
        page.fill('#insp textarea[id$="-subtitle"]', "What months of agents writing my code taught me")
        page.press('#insp textarea[id$="-subtitle"]', "Tab"); page.wait_for_timeout(1800)
        edit_file(DB, "kicker: A talk on agentic engineering", "kicker: A talk on agentic engineering, with receipts")
        sh("git", "commit", "-qam", "Kicker", cwd=B); sh("git", "push", "-q", "origin", "main", cwd=B)
        hook("push", push_payload(B, "teammate", "Kicker"))
        page.wait_for_function("() => document.querySelector('#toast').textContent.includes('unsaved studio work')", timeout=10000)
        check("Kicker" not in sh("git", "log", "-1", "--format=%s", cwd=A), "upstream change during local edits is flagged, not pulled over your work")
        check(not errors, f"no script errors in the studio {errors[:1]}")
finally:
    srv.terminate()

print(f"\n{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
