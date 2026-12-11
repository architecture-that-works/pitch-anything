#!/usr/bin/env python3
"""Render a built deck headless: one PNG per slide per viewport, plus contact sheets,
and optionally a motion filmstrip that shows how one slide builds over time.

usage: render.py build/deck.html [--out build/shots] [--viewports desktop,phone] [--motion 3]
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from _browser import VIEWPORTS, browser, open_deck, show  # noqa: E402

FONT = None
for cand in ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", "/usr/share/fonts/opentype/inter/Inter-Regular.otf"):
    if Path(cand).exists():
        FONT = ImageFont.truetype(cand, 14)
        break


def sheet(paths, labels, out, thumb_w, cols):
    ims = [Image.open(p) for p in paths]
    w, h = ims[0].size
    tw, th = thumb_w, int(thumb_w * h / w)
    pad, lab = 12, 22
    rows = (len(ims) + cols - 1) // cols
    S = Image.new("RGB", (cols * (tw + pad) + pad, rows * (th + lab + pad) + pad), (14, 18, 26))
    d = ImageDraw.Draw(S)
    for k, (im, label) in enumerate(zip(ims, labels)):
        x, y = pad + (k % cols) * (tw + pad), pad + (k // cols) * (th + lab + pad)
        while label and d.textlength(label, font=FONT) > tw:
            label = label[:-2]
        d.text((x, y), label, fill=(200, 210, 220), font=FONT)
        S.paste(im.resize((tw, th), Image.LANCZOS), (x, y + lab))
    S.save(out)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("html", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--viewports", default="desktop,phone")
    ap.add_argument("--motion", type=int, help="slide number to film as it builds (frames at 0 to 2.4s)")
    a = ap.parse_args()
    html = a.html.resolve()
    out = (a.out or html.parent / "shots").resolve()
    made = []
    with browser() as b:
        for vp in a.viewports.split(","):
            d = out / vp
            d.mkdir(parents=True, exist_ok=True)
            ctx, page, errors = open_deck(b, str(html), vp)
            n = page.evaluate("deck.count")
            info = page.evaluate("deck.slides.map(s => [s.dataset.pattern, s.dataset.title])")
            paths, labels = [], []
            for i in range(n):
                show(page, i)
                p = d / f"{i + 1:02d}.png"
                page.screenshot(path=str(p))
                paths.append(p)
                labels.append(f"{i + 1:02d} {info[i][0]} · {info[i][1][:38]}")
            ctx.close()
            cols, tw = (4, 380) if vp != "phone" else (6, 190)
            made.append(sheet(paths, labels, out / f"sheet-{vp}.png", tw, cols))
            for e in errors:
                print("ERROR", vp, e)
        if a.motion:
            ctx, page, _ = open_deck(b, str(html), "desktop", reduced=False)
            frames = []
            page.evaluate("deck.go(0, {instant: true})")
            page.wait_for_timeout(300)
            page.evaluate("i => deck.go(i, {instant: true, nav: 'scroll'})", a.motion - 1)
            for t in (0, 300, 700, 1200, 1800, 2400):
                page.wait_for_timeout(t - (frames[-1][0] if frames else 0))
                p = out / f"motion-{a.motion:02d}-{t:04d}.png"
                page.screenshot(path=str(p))
                frames.append((t, p))
            ctx.close()
            made.append(sheet([p for _, p in frames], [f"t = {t} ms" for t, _ in frames], out / f"motion-{a.motion:02d}.png", 520, 3))
    for m in made:
        print("wrote", m)


if __name__ == "__main__":
    main()
