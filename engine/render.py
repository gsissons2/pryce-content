#!/usr/bin/env python3
"""Render a post spec into finished files.

    python engine/render.py queue/2026-11-17-fernleaf-cafe.json --out out/

Writes out/<id>/slide-01.jpg ... carousel.pdf (carousels), video.mp4 + cover.jpg (videos)
and out/<id>/checks.json. Exits 1 if any layout check fails.
"""
import argparse, json, os, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "engine" / "kit" / "render.html"
CAROUSELS = {"redesign-carousel", "stat-carousel"}
VIDEOS = {"redesign-video", "stat-video", "story-video"}


def load_spec(path: Path) -> dict:
    spec = json.loads(path.read_text())
    d = spec.get("data", {})
    for side in ("before", "after"):  # inline phone screens
        if isinstance(d.get(side, {}).get("screen"), str):
            d[side]["screen"] = json.loads((ROOT / d[side]["screen"]).read_text())
    return spec


def chrome_kwargs():
    exe = os.environ.get("CHROME_PATH") or ("/usr/bin/google-chrome" if Path("/usr/bin/google-chrome").exists() else None)
    kw = {"args": ["--no-sandbox", "--font-render-hinting=none"]}
    if exe:
        kw["executable_path"] = exe
    return kw


def slide_count(spec):
    f = spec["format"]
    v2 = (spec.get("design") or 1) >= 2
    if f == "redesign-carousel":
        return 6 if v2 else 5
    if f == "stat-carousel":
        return len(spec["data"]["slides"]) + (1 if v2 and spec["data"].get("hook") else 0)
    raise ValueError(f"not a carousel: {f}")


def render_carousel(spec, outdir: Path, page):
    checks, files = [], []
    for i in range(1, slide_count(spec) + 1):
        res = page.evaluate("([s, p]) => window.boot(s, p)", [spec, {"slide": i}])
        for c in res:
            c["slide"] = i
        checks += res
        el = page.query_selector(".slide")
        fn = outdir / f"slide-{i:02d}.jpg"
        el.screenshot(path=str(fn), type="jpeg", quality=92)
        files.append(fn)
    # LinkedIn document post
    from PIL import Image
    ims = [Image.open(f).convert("RGB") for f in files]
    ims[0].save(outdir / "carousel.pdf", save_all=True, append_images=ims[1:], resolution=96)
    return checks


def render_video(spec, outdir: Path, page, silent=False):
    # Deterministic: window.renderVideo(spec) prepares, window.frame(t) draws time t.
    voice, vchecks = [], []
    if spec["format"] == "story-video":
        from voiceover import synthesize
        voice, vchecks = synthesize(spec, ROOT / "out" / ".vo-cache", silent=silent)
        if voice:
            spec["data"]["voDurations"] = [v["secs"] if v else None for v in voice]
    meta = page.evaluate("(s) => window.prepareVideo(s)", spec)
    checks = vchecks + meta.get("checks", [])
    fps, dur = meta["fps"], meta["duration"]
    tmp = Path(tempfile.mkdtemp(prefix="frames_"))
    try:
        n = int(round(dur * fps))
        for k in range(n):
            page.evaluate("(t) => window.frame(t)", k / fps)
            page.screenshot(path=str(tmp / f"f{k:05d}.jpg"), type="jpeg", quality=92,
                            clip={"x": 0, "y": 0, "width": 1080, "height": 1920})
        page.evaluate("(t) => window.frame(t)", meta.get("coverAt", 1.0))
        if meta.get("coverMode"):
            page.evaluate("() => window.showCover()")  # design 2: a designed Reel cover, not a frame
        page.screenshot(path=str(outdir / "cover.jpg"), type="jpeg", quality=92,
                        clip={"x": 0, "y": 0, "width": 1080, "height": 1920})
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(tmp / "f%05d.jpg"),
               "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
        starts = meta.get("starts") or []
        clips = [(v["path"], starts[i]) for i, v in enumerate(voice) if v and i < len(starts)]
        for k, at in enumerate(meta.get("sfx") or []):
            # a short low hit on the cold-open cut (design 2), made here so there is no audio asset to keep
            hit = tmp / f"hit{k}.wav"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                            "sine=frequency=70:duration=0.32:sample_rate=48000", "-f", "lavfi", "-i",
                            "anoisesrc=color=pink:duration=0.08:sample_rate=48000:amplitude=0.5", "-filter_complex",
                            "[0]volume=1.4,afade=t=out:st=0.02:d=0.3[a];[1]highpass=f=1500,afade=t=out:st=0:d=0.08[b];"
                            "[a][b]amix=inputs=2:normalize=0,volume=0.55", "-ac", "2", str(hit)], check=True)
            clips.append((hit, at - 0.02))
        if clips:
            # each spoken line starts a moment after its beat, mixed over silence to the video's length
            parts = []
            for k, (path, start) in enumerate(clips):
                cmd += ["-i", str(path)]
                ms = int(round((start + 0.02) * 1000))
                parts.append(f"[{k + 2}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={ms}|{ms}[a{k}]")
            mix = "".join(f"[a{k}]" for k in range(len(clips)))
            parts.append(f"[1:a]{mix}amix=inputs={len(clips) + 1}:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=11[aout]")
            cmd += ["-filter_complex", ";".join(parts), "-map", "0:v", "-map", "[aout]"]
        cmd += ["-shortest", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(outdir / "video.mp4")]
        subprocess.run(cmd, check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return checks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("specs", nargs="+")
    ap.add_argument("--out", default="out")
    ap.add_argument("--silent", action="store_true", help="story-video without voiceover (local previews only)")
    args = ap.parse_args()
    from playwright.sync_api import sync_playwright

    failed = False
    with sync_playwright() as p:
        browser = p.chromium.launch(**chrome_kwargs())
        for sp in args.specs:
            spec = load_spec(Path(sp))
            outdir = Path(args.out) / spec["id"]
            outdir.mkdir(parents=True, exist_ok=True)
            fmt = spec["format"]
            if fmt in CAROUSELS:
                page = browser.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=1)
            elif fmt in VIDEOS:
                page = browser.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
            else:
                print(f"{sp}: unknown format {fmt}", file=sys.stderr)
                failed = True
                continue
            page.goto(KIT.as_uri())
            checks = render_carousel(spec, outdir, page) if fmt in CAROUSELS else render_video(spec, outdir, page, silent=args.silent)
            from factcheck import check as factcheck
            checks += factcheck(spec)
            page.close()
            (outdir / "checks.json").write_text(json.dumps(checks, indent=1, ensure_ascii=False))
            errs = [c for c in checks if c["level"] == "error"]
            warns = [c for c in checks if c["level"] == "warn"]
            status = "FAIL" if errs else "ok"
            print(f"{status}  {spec['id']}  ({len(errs)} errors, {len(warns)} warnings)")
            for c in errs + warns:
                where = f"slide {c['slide']}: " if "slide" in c else ""
                print(f"   {c['level']}: {where}{c['msg']}")
            failed |= bool(errs)
        browser.close()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
