#!/usr/bin/env python3
"""Build the Sissons Design portfolio carousels and profile picture in the website's poster style.

    python engine/portfolio.py --site ../grahamsissons-site            # every project in assets/sissons/plan.json
    python engine/portfolio.py --site ../grahamsissons-site ruru kelna # some of them
    python engine/portfolio.py --site ../grahamsissons-site --avatar out/avatar.jpg

Writes assets/sissons/<slug>/slide-NN.jpg (1080x1350): a poster cover (project colour, part number,
year, tilted object, heavy uppercase title, category), the gallery pictures with a band in the
project's colour, and an end card pointing to grahamsissons.com. The posts themselves are
"photo-carousel" specs in queue/lanes/sissons/ that post these files as they are.

--site is a checkout of gsissons2/grahamsissons-site: pictures come from its public/work and
public/cut, the typeface (Archivo, OFL) from public/og-art/fonts. Graham's own portfolio account,
so nothing here uses the Pryce brand.
"""
from __future__ import annotations

import argparse
import base64
import glob
import html
import json
import mimetypes
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / "assets" / "sissons" / "plan.json"
OUT = ROOT / "assets" / "sissons"
BG, PAPER, ACC = "#151513", "#f3f1ea", "#ff3b00"
BAND = 104


def data_uri(path: Path) -> str:
    mime = mimetypes.guess_type(str(path))[0] or ("image/webp" if path.suffix == ".webp" else "application/octet-stream")
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()}"


def fonts_css(site: Path) -> str:
    out = []
    for w in (600, 900):
        f = site / "public" / "og-art" / "fonts" / f"Archivo-{w}.ttf"
        out.append(f"@font-face{{font-family:Archivo;font-weight:{w};src:url({data_uri(f)}) format('truetype')}}")
    return "\n".join(out)


BASE = """
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:%(w)dpx;height:%(h)dpx;overflow:hidden}
body{font-family:Archivo,'Helvetica Neue',Arial,sans-serif;-webkit-font-smoothing:antialiased;position:relative}
.big{font-weight:900;text-transform:uppercase;letter-spacing:-0.045em;line-height:0.86}
.sm{font-weight:900;font-size:30px;letter-spacing:0.02em;font-variant-numeric:tabular-nums;position:absolute;top:34px}
"""


def page(site: Path, w: int, h: int, body: str, css: str = "") -> str:
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>{fonts_css(site)}{BASE % {'w': w, 'h': h}}"
            f"{css}</style></head><body>{body}</body></html>")


FIT = """<script>window.fitTitles = () => {
  for (const el of document.querySelectorAll('.fit-w')) {
    const maxH = parseFloat(el.dataset.maxh || 1e9);
    let s = parseFloat(getComputedStyle(el).fontSize);
    while (s > 40 && (el.scrollWidth > el.clientWidth + 1 || el.offsetHeight > maxH)) { s -= 2; el.style.fontSize = s + 'px'; }
    const art = document.querySelector('.art');   // the object sits in the space the title leaves
    if (art) art.style.bottom = (innerHeight - el.offsetTop + 30) + 'px';
  }
};</script>"""


def cover_html(site: Path, p: dict, w: int, h: int) -> str:
    art = data_uri(site / "public" / p["art"])
    t = html.escape(p["title"].upper())
    fs = 190
    style = ("filter:drop-shadow(0 40px 34px rgba(0,0,0,.34))" if p["cut"]
             else "border:16px solid #fff;box-shadow:0 36px 60px rgba(0,0,0,.34)")
    css = f"""
body{{background:{p['colour']};color:{p['ink']}}}
.pn{{left:40px}} .yr{{right:40px}}
.art{{position:absolute;left:9%;right:9%;top:8%;bottom:{34 if len(p['title']) > 12 else 28}%;display:flex;align-items:center;justify-content:center;rotate:{p['tilt']}deg}}
.art img{{max-width:100%;max-height:100%;{style}}}
.ttl{{position:absolute;left:40px;right:40px;bottom:96px;font-size:{fs}px;overflow:hidden}}
.cat{{position:absolute;left:40px;bottom:38px;font-weight:600;font-size:30px}}
"""
    body = (f"<span class='sm pn'>{p['pn']}</span><span class='sm yr'>{p['year']}</span>"
            f"<div class='art'><img src='{art}'></div><div class='big ttl fit-w' data-maxh='330'>{t}</div>"
            f"<div class='cat'>{html.escape(p['category'])}</div>{FIT}")
    return page(site, w, h, body, css)


def gallery_html(site: Path, p: dict, item: list, n: int, total: int, w: int, h: int) -> str:
    src = data_uri(site / "public" / item[0])
    mode = item[1]
    focus = item[2] if len(item) > 2 else 0.5
    if mode == "fit":
        img = (f"<div class='pic fit'><img src='{src}'></div>")
        pic_css = ".fit{display:flex;align-items:center;justify-content:center;padding:56px}"\
                  ".fit img{max-width:100%;max-height:100%;box-shadow:0 30px 50px rgba(0,0,0,.28)}"
    else:
        img = f"<div class='pic'><img src='{src}' style='width:100%;height:100%;object-fit:cover;object-position:{focus * 100:.0f}% 50%'></div>"
        pic_css = ""
    css = f"""
body{{background:{p['colour']};color:{p['ink']}}}
.pic{{position:absolute;left:0;top:0;width:{w}px;height:{h - BAND}px;overflow:hidden}}
{pic_css}
.band{{position:absolute;left:0;right:0;bottom:0;height:{BAND}px;display:flex;align-items:center;justify-content:space-between;padding:0 40px}}
.band .big{{font-size:52px}}
.band .n{{font-weight:900;font-size:30px;font-variant-numeric:tabular-nums;letter-spacing:.02em}}
"""
    body = (f"{img}<div class='band'><span class='big'>{html.escape(p['title'].upper())}</span>"
            f"<span class='n'>{p['pn']} · {n}/{total}</span></div>")
    return page(site, w, h, body, css)


def end_html(site: Path, p: dict, w: int, h: int) -> str:
    css = f"""
body{{background:{BG};color:{PAPER}}}
.pn{{left:40px}}
.say{{position:absolute;left:40px;top:150px;font-weight:600;font-size:40px;line-height:1.25;max-width:16em}}
.ttl{{position:absolute;left:36px;right:40px;bottom:70px;font-size:168px}}
.ttl .acc{{color:{ACC}}}
"""
    body = (f"<span class='sm pn'>{p['pn']}</span>"
            f"<p class='say'>The full {html.escape(p['title'])} project is on my site.</p>"
            f"<div class='big ttl'>GRAHAM<br>SISSONS<br><span class='acc'>.COM</span></div>")
    return page(site, w, h, body, css)


def avatar_html(site: Path, s: int) -> str:
    css = f"body{{background:{ACC};color:#0a0a0a;display:flex;align-items:center;justify-content:center}}" \
          f".big{{font-size:{int(s * 0.5)}px;line-height:1;margin-top:{int(s * 0.03)}px}}"
    return page(site, s, s, "<div class='big'>GS</div>", css)


def browser(p):
    exe = os.environ.get("CHROME_PATH") or next(iter(glob.glob("/opt/pw-browsers/chromium-*/chrome-linux*/chrome")), None)
    return p.chromium.launch(**({"executable_path": exe} if exe else {}))


def shoot(b, doc: str, w: int, h: int, out: Path):
    pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
    pg.set_content(doc, wait_until="load")
    pg.evaluate("document.fonts.ready.then(() => window.fitTitles && window.fitTitles())")
    out.parent.mkdir(parents=True, exist_ok=True)
    pg.screenshot(path=str(out), type="jpeg", quality=90, clip={"x": 0, "y": 0, "width": w, "height": h})
    pg.close()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--site", required=True, type=Path)
    ap.add_argument("--avatar", type=Path, help="also write the 1080x1080 profile picture here")
    args = ap.parse_args(argv)
    plan = json.loads(PLAN.read_text())
    w, h = plan["size"]
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = browser(pw)
        for p in plan["projects"]:
            if args.slugs and p["slug"] not in args.slugs:
                continue
            d = OUT / p["slug"]
            for old in d.glob("slide-*.jpg"):
                old.unlink()
            total = len(p["gallery"]) + 2
            shoot(b, cover_html(args.site, p, w, h), w, h, d / "slide-01.jpg")
            for i, item in enumerate(p["gallery"]):
                shoot(b, gallery_html(args.site, p, item, i + 2, total, w, h), w, h, d / f"slide-{i + 2:02d}.jpg")
            shoot(b, end_html(args.site, p, w, h), w, h, d / f"slide-{total:02d}.jpg")
            print(f"{p['slug']}: {total} slides")
        if args.avatar:
            shoot(b, avatar_html(args.site, 1080), 1080, 1080, args.avatar)
            print(f"avatar: {args.avatar}")
        b.close()


if __name__ == "__main__":
    main()
