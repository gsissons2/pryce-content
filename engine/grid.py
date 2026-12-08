#!/usr/bin/env python3
"""How a run of posts will look on the Instagram profile grid, and whether it repeats itself.

    python engine/grid.py queue/2026-12-1*.json --out out/grid.jpg            # covers from out/<id>/
    python engine/grid.py queue/2026-12-1*.json --out out/grid.jpg --render   # render covers first

Posts are ordered by their Instagram time (newest first, top left, like the app). Each cover is
cropped to 3:4, the shape of a profile grid tile. Rotation rules (docs/WRITER.md, "Grid variety"):
neighbouring posts never share a cover layout or a background, no layout repeats within any
three posts in a row, and posts three apart (one above the other in the grid) never share a background. Exits 1 if a rule is broken, so the writer can fix the plan before rendering.
"""
from __future__ import annotations

import argparse, json, os, sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = Path(__file__).resolve().parent.parent
VIDEOS = {"redesign-video", "stat-video", "story-video"}
TILE_W, TILE_H, GAP = 360, 480, 6


def cover_style(spec: dict) -> tuple[str, str]:
    """(layout, background) of the post's grid tile."""
    f, v2 = spec.get("format", ""), (spec.get("design") or 1) >= 2
    cover = (spec.get("data") or {}).get("cover") or {}
    if f in VIDEOS:
        return "video", "ink"
    if f == "stat-carousel":
        return ("stat-" + (cover.get("layout") or "number"), cover.get("bg") or "blue") if v2 else ("stat-v1", "ink")
    if f == "redesign-carousel":
        if not v2:
            return "redesign-v1", "ink"
        layout = cover.get("layout") or "phone"
        return layout, cover.get("bg") or ("blue" if layout == "type" else "ink")
    return f or "?", "ink"


def ig_time(spec: dict) -> str:
    return (spec.get("schedule") or {}).get("instagram") or ""


def grid_order(specs: list[dict]) -> list[dict]:
    """Instagram posts, newest first. Specs without an Instagram time keep their file order at the end."""
    timed = sorted([s for s in specs if ig_time(s)], key=ig_time, reverse=True)
    return timed + [s for s in specs if not ig_time(s)]


def rotation_problems(specs: list[dict]) -> list[str]:
    """Problems in posting order (oldest first), so the message reads in the order people see them."""
    seq = list(reversed(grid_order(specs)))
    styles = [cover_style(s) for s in seq]
    out = []
    for i in range(1, len(seq)):
        (la, ba), (lb, bb) = styles[i - 1], styles[i]
        if la == lb:
            out.append(f"{seq[i - 1]['id']} and {seq[i]['id']} are next to each other with the same cover layout ({la})")
        if ba == bb:
            out.append(f"{seq[i - 1]['id']} and {seq[i]['id']} are next to each other on the same background ({ba})")
    for i in range(3, len(seq)):
        # three apart = stacked in the same grid column
        if styles[i - 3][1] == styles[i][1]:
            out.append(f"{seq[i - 3]['id']} and {seq[i]['id']} sit on top of each other in the grid on the same background ({styles[i][1]})")
    for i in range(2, len(seq)):
        if styles[i - 2][0] == styles[i][0] != styles[i - 1][0]:
            out.append(f"{seq[i - 2]['id']} and {seq[i]['id']} use the same cover layout ({styles[i][0]}) two posts apart")
    return out


def cover_file(spec: dict, out: Path) -> Path:
    d = out / spec["id"]
    return d / ("cover.jpg" if spec.get("format") in VIDEOS else "slide-01.jpg")


def compose(paths: list[Path], dest: Path, cols: int = 3) -> Path:
    from PIL import Image, ImageDraw
    rows = (len(paths) + cols - 1) // cols
    W, H = cols * TILE_W + (cols - 1) * GAP, rows * TILE_H + (rows - 1) * GAP
    sheet = Image.new("RGB", (W, H), (255, 255, 255))
    for k, p in enumerate(paths):
        x, y = (k % cols) * (TILE_W + GAP), (k // cols) * (TILE_H + GAP)
        if p and p.is_file():
            im = Image.open(p).convert("RGB")
            # centre crop to 3:4, the profile grid's tile shape
            w, h = im.size
            if w / h > 3 / 4:
                nw = round(h * 3 / 4); im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
            else:
                nh = round(w * 4 / 3); im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
            sheet.paste(im.resize((TILE_W, TILE_H), Image.LANCZOS), (x, y))
        else:
            ImageDraw.Draw(sheet).rectangle((x, y, x + TILE_W, y + TILE_H), fill=(230, 230, 230))
    dest.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(dest, quality=90)
    return dest


def render_covers(specs: list[dict], out: Path) -> None:
    """Only the grid tile of each post: slide 1, or the video's cover frame (no voice, no encode)."""
    from playwright.sync_api import sync_playwright
    from render import KIT, chrome_kwargs, load_spec
    with sync_playwright() as p:
        browser = p.chromium.launch(**chrome_kwargs())
        for s in specs:
            spec = load_spec(Path(s["_path"]))
            video = spec["format"] in VIDEOS
            page = browser.new_page(viewport={"width": 1080, "height": 1920 if video else 1350}, device_scale_factor=1)
            page.goto(KIT.as_uri())
            dest = cover_file(spec, out); dest.parent.mkdir(parents=True, exist_ok=True)
            if video:
                meta = page.evaluate("(s) => window.prepareVideo(s)", spec)
                page.evaluate("(t) => window.frame(t)", meta.get("coverAt", 1.0))
                page.screenshot(path=str(dest), type="jpeg", quality=90, clip={"x": 0, "y": 0, "width": 1080, "height": 1920})
            else:
                page.evaluate("([s, p]) => window.boot(s, p)", [spec, {"slide": 1}])
                page.query_selector(".slide").screenshot(path=str(dest), type="jpeg", quality=90)
            page.close()
        browser.close()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("specs", nargs="+")
    ap.add_argument("--out", default="out/grid.jpg")
    ap.add_argument("--renders", default="out", help="folder with rendered posts (<id>/slide-01.jpg or cover.jpg)")
    ap.add_argument("--render", action="store_true", help="render each post's cover first")
    args = ap.parse_args(argv)
    specs = []
    for sp in args.specs:
        s = json.loads(Path(sp).read_text(encoding="utf-8")); s["_path"] = sp; specs.append(s)
    order = grid_order(specs)
    if args.render:
        render_covers(order, Path(args.renders))
    dest = compose([cover_file(s, Path(args.renders)) for s in order], Path(args.out))
    print(f"grid: {dest}")
    for s in order:
        print(f"  {ig_time(s) or '(no IG time)':25} {s['id']:45} {'/'.join(cover_style(s))}")
    probs = rotation_problems(specs)
    for m in probs:
        print(f"warn: {m}")
    return 1 if probs else 0


if __name__ == "__main__":
    sys.exit(main())
