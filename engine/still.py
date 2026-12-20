#!/usr/bin/env python3
"""Stills of a post without rendering the whole thing: no voice, no ffmpeg, a second or two per frame.

    python engine/still.py queue/<spec>.json --at 0 mid --out out/stills/

Videos: one JPEG per time in --at (seconds, or "mid" for the middle, "end" for the last frame), timed
from word counts as a --silent render is. Carousels: --at is the slide number (default 1), or "all" for
every slide (a list-carousel has a cover, one slide per group and a last slide).
Writes out/stills/<id>-t<seconds>.jpg or <id>-slide-<n>.jpg and prints every layout error and warning.
"""
import argparse, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("specs", nargs="+")
    ap.add_argument("--at", nargs="*", default=None)
    ap.add_argument("--out", default="out/stills")
    args = ap.parse_args()
    from playwright.sync_api import sync_playwright
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(**render.chrome_kwargs())
        for sp in args.specs:
            spec = render.load_spec(Path(sp))
            fmt, d = spec["format"], spec["data"]
            if fmt in render.PHOTOS:   # finished pictures: the stills are the slides themselves
                tmp = out / f".{spec['id']}"
                tmp.mkdir(parents=True, exist_ok=True)
                for c in render.render_photos(spec, tmp):
                    print(f"   {c['level']}: {c['msg']}")
                every = list(range(1, render.slide_count(spec) + 1)) if "all" in (args.at or []) else []
                for n in every or [int(a) for a in (args.at or []) if a.isdigit() and int(a) >= 1] or [1]:
                    src = tmp / f"slide-{n:02d}.jpg"
                    if src.is_file():
                        fn = out / f"{spec['id']}-slide-{n}.jpg"
                        src.replace(fn)
                        print(fn)
                continue
            carousel = fmt in render.CAROUSELS
            page = browser.new_page(viewport={"width": 1080, "height": render.SLIDE_H if carousel else 1920}, device_scale_factor=1)
            page.goto(render.KIT.as_uri())
            checks = []
            if carousel:
                every = list(range(1, render.slide_count(spec) + 1)) if "all" in (args.at or []) else []
                for n in every or [int(a) for a in (args.at or []) if a.isdigit() and int(a) >= 1] or [1]:
                    checks += page.evaluate("([s, p]) => window.boot(s, p)", [spec, {"slide": n}])
                    render.pose_phones(page, checks)
                    fn = out / f"{spec['id']}-slide-{n}.jpg"
                    page.query_selector(".slide").screenshot(path=str(fn), type="jpeg", quality=90)
                    print(fn)
            else:
                if fmt == "scene-video" and d.get("scene") == "flash":
                    d["beats"] = [{"text": (d.get("flash") or {}).get("hook", ""), "vo": d.get("vo") or ""}]
                meta = page.evaluate("(s) => window.prepareVideo(s)", spec)
                checks += meta.get("checks", [])
                dur = meta["duration"]
                for a in (args.at or ["0", "mid"]):
                    t = dur / 2 if a == "mid" else max(0, dur - 1 / 30) if a == "end" else min(float(a), dur)
                    page.evaluate("(t) => window.frame(t)", t)
                    fn = out / f"{spec['id']}-t{t:04.1f}.jpg"
                    page.screenshot(path=str(fn), type="jpeg", quality=90, clip={"x": 0, "y": 0, "width": 1080, "height": 1920})
                    print(fn)
            for c in checks:
                if c.get("level") in ("error", "warn"):
                    print(f"   {c['level']}: {c['msg']}")
            page.close()
        browser.close()


if __name__ == "__main__":
    main()
