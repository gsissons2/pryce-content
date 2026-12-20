#!/usr/bin/env python3
"""How a run of posts will look on the Instagram profile grid, and whether it repeats itself.

    python engine/grid.py queue/2026-12-1*.json --out out/grid.jpg            # covers from out/<id>/
    python engine/grid.py queue/2026-12-1*.json --out out/grid.jpg --render   # render covers first

Posts are ordered by their Instagram time (newest first, top left, like the app). Each cover is
cropped to 3:4, the shape of a profile grid tile. Reels with "instagramGrid": false stay off the grid.

Rules (docs/WRITER.md, "Grid variety"), in posting order:
- neighbours never share a cover layout or a background;
- no layout twice within three posts in a row;
- posts 3 apart (stacked in the 3-column grid) and posts 4 apart never share a background;
- the same business never shows twice within 6 posts;
- at most 1 video in any 3 posts;
- a business's carousel and video go out at least 2 days apart (all platforms, grid or not).
A video's background is measured from its rendered cover (brightness, then the nearest brand colour).
Only posts that are design 2 and not yet on Instagram are judged; older posts count as neighbours.
Exits 1 if a rule is broken, so the writer can fix the plan before rendering.
"""
from __future__ import annotations

import argparse, json, os, sys
from datetime import date
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = Path(__file__).resolve().parent.parent
VIDEOS = {"redesign-video", "stat-video", "story-video", "race-video", "scene-video"}
TILE_W, TILE_H, GAP = 360, 480, 6
PALETTE = {"ink": (11, 11, 11), "blue": (141, 200, 232), "paper": (244, 241, 234), "amber": (245, 184, 65)}


def measured_bg(path: Path) -> str | None:
    """The brand colour a cover reads as in the grid: each pixel of the 3:4 tile votes for the nearest
    brand colour (anything dark counts as ink), and the most common wins."""
    try:
        from PIL import Image
        im = Image.open(path).convert("RGB")
        w, h = im.size
        nh = min(h, round(w * 4 / 3))
        small = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh)).resize((45, 60))
        px = list(small.get_flattened_data() if hasattr(small, "get_flattened_data") else small.getdata())
    except Exception:
        return None
    votes = dict.fromkeys(PALETTE, 0)
    for r, g, b in px:
        if 0.2126 * r + 0.7152 * g + 0.0722 * b < 70:
            votes["ink"] += 1
        else:
            votes[min(PALETTE, key=lambda k: sum((a - c) ** 2 for a, c in zip((r, g, b), PALETTE[k])))] += 1
    return max(votes, key=votes.get)


def cover_style(spec: dict, renders: Path | None = None) -> tuple[str, str]:
    """(layout, background) of the post's grid tile."""
    f, v2 = spec.get("format", ""), (spec.get("design") or 1) >= 2
    cover = (spec.get("data") or {}).get("cover") or {}
    if f in VIDEOS:
        bg = measured_bg(cover_file(spec, renders)) if renders else None
        return "video", bg or cover.get("bg") or "ink"
    if f == "stat-carousel":
        return ("stat-" + (cover.get("layout") or "number"), cover.get("bg") or "blue") if v2 else ("stat-v1", "ink")
    if f == "list-carousel":  # one cover: the count in a pill over a wall of phones
        return "list", cover.get("bg") or "ink"
    if f == "redesign-carousel":
        if not v2:
            return "redesign-v1", "ink"
        layout = cover.get("layout") or "phone"
        return layout, cover.get("bg") or ("blue" if layout == "type" else "ink")
    return f or "?", "ink"


def ig_time(spec: dict) -> str:
    return (spec.get("schedule") or {}).get("instagram") or ""


def on_grid(spec: dict) -> bool:
    return bool(ig_time(spec)) and spec.get("instagramGrid", True) is not False


def grid_order(specs: list[dict]) -> list[dict]:
    """Posts on the Instagram grid, newest first."""
    return sorted([s for s in specs if on_grid(s)], key=ig_time, reverse=True)


def judged(spec: dict) -> bool:
    return (spec.get("design") or 1) >= 2 and not (spec.get("published") or {}).get("instagram")


def first_day(spec: dict) -> date | None:
    times = [t for t in (spec.get("schedule") or {}).values() if isinstance(t, str) and len(t) >= 10]
    return min(date.fromisoformat(t[:10]) for t in times) if times else None


def rotation_problems(specs: list[dict], renders: Path | None = None) -> list[str]:
    """Problems in posting order (oldest first), so the messages read in the order people see them.
    Each account has its own grid: specs with a different top-level "account" (a lane) are judged apart."""
    groups: dict[str, list[dict]] = {}
    for sp in specs:
        groups.setdefault(str(sp.get("account") or ""), []).append(sp)
    if len(groups) > 1:
        return [m for key in sorted(groups) for m in rotation_problems(groups[key], renders)]
    seq = list(reversed(grid_order(specs)))
    st = [cover_style(s, renders) for s in seq]
    biz = [((s.get("data") or {}).get("business") or "").strip().lower() for s in seq]
    vid = [s.get("format") in VIDEOS for s in seq]
    out = []

    def flag(i, j, msg):
        if judged(seq[i]) or judged(seq[j]):
            out.append(f"{seq[i]['id']} and {seq[j]['id']} {msg}")

    for j in range(1, len(seq)):
        i = j - 1
        if st[i][0] == st[j][0]:
            flag(i, j, f"are next to each other with the same cover layout ({st[j][0]})")
        if st[i][1] == st[j][1]:
            flag(i, j, f"are next to each other on the same background ({st[j][1]})")
    for j in range(2, len(seq)):
        if st[j - 2][0] == st[j][0] != st[j - 1][0]:
            flag(j - 2, j, f"use the same cover layout ({st[j][0]}) two posts apart")
    for gap, where in ((3, "sit on top of each other in the grid"), (4, "are 4 posts apart")):
        for j in range(gap, len(seq)):
            if st[j - gap][1] == st[j][1]:
                flag(j - gap, j, f"{where} on the same background ({st[j][1]})")
    for j in range(len(seq)):
        for i in range(max(0, j - 5), j):
            if biz[i] and biz[i] == biz[j]:
                flag(i, j, f"show the same business within 6 posts ({j - i} apart)")
    for j in range(len(seq)):
        for i in range(max(0, j - 2), j):
            if vid[i] and vid[j]:
                flag(i, j, "are two videos within 3 posts")
    # carousel and video of one business: 2 days apart on every platform, on the grid or not
    by_biz: dict[str, list[dict]] = {}
    for s in specs:
        b = ((s.get("data") or {}).get("business") or "").strip().lower()
        if b:
            by_biz.setdefault(b, []).append(s)
    for group in by_biz.values():
        cars = [s for s in group if s.get("format") not in VIDEOS]
        vids = [s for s in group if s.get("format") in VIDEOS]
        for c in cars:
            for v in vids:
                dc, dv = first_day(c), first_day(v)
                if dc and dv and abs((dc - dv).days) < 2 and (judged(c) or judged(v)):
                    out.append(f"{c['id']} and {v['id']} are the same business less than 2 days apart")
    return out


def cover_file(spec: dict, out: Path) -> Path:
    d = Path(out) / spec["id"]
    return d / ("cover.jpg" if spec.get("format") in VIDEOS else "slide-01.jpg")


def compose(paths: list[Path], dest: Path, cols: int = 3) -> Path:
    from PIL import Image, ImageDraw
    rows = max(1, (len(paths) + cols - 1) // cols)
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
    """Only the grid tile of each post: slide 1, or the Reel cover (no voice, no encode)."""
    from playwright.sync_api import sync_playwright
    from render import KIT, SLIDE_H, chrome_kwargs, load_spec
    with sync_playwright() as p:
        browser = p.chromium.launch(**chrome_kwargs())
        for s in specs:
            spec = load_spec(Path(s["_path"]))
            video = spec["format"] in VIDEOS
            page = browser.new_page(viewport={"width": 1080, "height": 1920 if video else SLIDE_H}, device_scale_factor=1)
            page.goto(KIT.as_uri())
            dest = cover_file(spec, out); dest.parent.mkdir(parents=True, exist_ok=True)
            if video:
                meta = page.evaluate("(s) => window.prepareVideo(s)", spec)
                page.evaluate("(t) => window.frame(t)", meta.get("coverAt", 1.0))
                if meta.get("coverMode"):
                    page.evaluate("() => window.showCover()")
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
        print(f"  {ig_time(s):25} {s['id']:45} {'/'.join(cover_style(s, Path(args.renders)))}{'' if judged(s) else '  (not judged)'}")
    probs = rotation_problems(specs, Path(args.renders))
    for m in probs:
        print(f"warn: {m}")
    return 1 if probs else 0


if __name__ == "__main__":
    sys.exit(main())
