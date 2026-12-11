#!/usr/bin/env python3
"""Export a deck as PDF, PowerPoint or PNGs. The HTML deck stays the source; exports are views of it.

usage: export.py deck.yaml [--pdf] [--pptx] [--png] [-o OUT] [--style atw|neutral|...] [--mode dark|light] [--theme NAME]

  --pdf    one 16:9 page per slide, every build step shown (default when no format is given)
  --pptx   one 16:9 PowerPoint slide per deck slide: the slide as a full-bleed picture, speaker notes in the
           notes pane, the slide title as the (off-canvas) title so the outline and accessibility work.
           Opens in PowerPoint, Keynote and Google Slides. Text is not editable yet (PA-63).
  --png    one PNG per slide
  --style/--mode pick a look from design/styles.yaml without touching deck.yaml (e.g. --mode light for print).
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _browser import browser  # noqa: E402
from _lib import deck_styles, load_deck, plain, render, slide_title, load_patterns  # noqa: E402

W, H = 1600, 900


def export_pdf(html: Path, out: Path, b=None):
    if b is None:
        with browser() as b:
            return export_pdf(html, out, b)
    if True:
        ctx = b.new_context(viewport={"width": W, "height": H}, reduced_motion="reduce")
        page = ctx.new_page()
        page.goto(f"file://{html}")
        page.wait_for_function("window.deck && window.deck.index >= 0", timeout=8000)
        page.evaluate("document.fonts && document.fonts.ready")
        page.evaluate("deck.printMode(true)")
        page.emulate_media(media="screen")
        page.wait_for_timeout(200)
        page.pdf(path=str(out), width=f"{W}px", height=f"{H}px", print_background=True,
                 margin={"top": "0", "right": "0", "bottom": "0", "left": "0"}, prefer_css_page_size=False)
        ctx.close()


def screenshots(html: Path, n: int, outdir: Path, b=None, scale: int = 2) -> list[Path]:
    """One PNG per slide with every build step revealed, at 1600×900 CSS px (3200×1800 at scale 2)."""
    if b is None:
        with browser() as b:
            return screenshots(html, n, outdir, b, scale)
    outdir.mkdir(parents=True, exist_ok=True)
    ctx = b.new_context(viewport={"width": W, "height": H}, device_scale_factor=scale, reduced_motion="reduce")
    page = ctx.new_page()
    page.goto(f"file://{html}")
    page.wait_for_function("window.deck && window.deck.index >= 0", timeout=8000)
    page.evaluate("document.fonts && document.fonts.ready")
    files = []
    for i in range(n):
        page.evaluate(f"deck.studio({i})")
        page.wait_for_timeout(350)
        f = outdir / f"{i + 1:02d}.png"
        page.screenshot(path=str(f))
        files.append(f)
    ctx.close()
    return files


def export_pptx(deck: dict, html: Path, out: Path, b=None):
    from pptx import Presentation
    from pptx.util import Emu
    shots = screenshots(html, len(deck["slides"]), out.parent / f".{out.stem}-slides", b)
    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(12192000), Emu(6858000)          # 13.333 × 7.5 in, 16:9
    layout = prs.slide_layouts[5]                                              # Title Only
    pats = load_patterns()
    prs.core_properties.title = deck["meta"].get("title", "")
    prs.core_properties.author = deck["meta"].get("author") or "pitch-anything"
    for s, png in zip(deck["slides"], shots):
        sl = prs.slides.add_slide(layout)
        title = sl.shapes.title
        title.text = slide_title(s, pats.get(s.get("pattern"), {}))
        title.left, title.top, title.width, title.height = 0, Emu(-914400), prs.slide_width, Emu(457200)  # above the canvas
        pic = sl.shapes.add_picture(str(png), 0, 0, prs.slide_width, prs.slide_height)
        pic.name = f"Slide {s.get('id') or ''}".strip()
        alt = s.get("takeaway") or title.text
        pic._element.nvPicPr.cNvPr.set("descr", plain(str(alt)))
        if s.get("notes"):
            sl.notes_slide.notes_text_frame.text = plain(str(s["notes"]))
    prs.save(str(out))


def pick_style(deck: dict, base: Path, style: str | None, mode: str | None):
    if not (style or mode):
        return
    fams, start = deck_styles(deck["meta"], base)
    fam = next((f for f in fams if f["name"] == (style or start["family"])), None)
    if not fam:
        raise SystemExit(f"unknown style '{style}'; this deck offers {', '.join(f['name'] for f in fams)}")
    m = mode or start["mode"]
    if not fam.get(m):
        raise SystemExit(f"style '{fam['name']}' has no {m} mode")
    deck["meta"]["theme"] = fam[m]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("deck", type=Path)
    ap.add_argument("-o", "--out", type=Path, help="output file (or folder for several formats)")
    ap.add_argument("--pdf", action="store_true")
    ap.add_argument("--pptx", action="store_true")
    ap.add_argument("--png", action="store_true")
    ap.add_argument("--style")
    ap.add_argument("--mode", choices=["dark", "light"])
    ap.add_argument("--theme")
    a = ap.parse_args()
    deck = load_deck(a.deck)
    base = a.deck.resolve().parent
    if a.theme:
        deck["meta"]["theme"] = a.theme
    pick_style(deck, base, a.style, a.mode)
    build = base / "build"
    build.mkdir(exist_ok=True)
    html = build / "export.html"
    html.write_text(render(deck, base))
    formats = [f for f in ("pdf", "pptx", "png") if getattr(a, f)] or ["pdf"]
    n = len(deck["slides"])
    with browser() as b:
        for fmt in formats:
            if fmt == "png":
                d = (a.out if a.out and len(formats) == 1 else build / "png").resolve()
                screenshots(html, n, d, b, scale=1)
                print(f"exported {d}/ · {n} PNGs")
                continue
            out = (a.out if a.out and len(formats) == 1 and a.out.suffix == f".{fmt}" else
                   (a.out / f"deck.{fmt}" if a.out and a.out.suffix == "" else build / f"deck.{fmt}")).resolve()
            out.parent.mkdir(parents=True, exist_ok=True)
            if fmt == "pdf":
                export_pdf(html, out, b)
                print(f"exported {out} · {n} pages")
            else:
                export_pptx(deck, html, out, b)
                print(f"exported {out} · {n} slides")


if __name__ == "__main__":
    main()
