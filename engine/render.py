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
    # SwiftShader gives headless Chrome WebGL for the 3D phones
    kw = {"args": ["--no-sandbox", "--font-render-hinting=none", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]}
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


_P3D = {}


def phone3d_page(browser):
    """A page with engine/phone3d/phone.html, served over local http (ES modules don't load from file://)."""
    if "page" not in _P3D:
        import http.server, threading, functools
        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass
        h = functools.partial(Quiet, directory=str(ROOT / "engine"))
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        pg = browser.new_page(viewport={"width": 800, "height": 800})
        pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/phone3d/phone.html")
        pg.wait_for_function("window.__ready === true", timeout=60000)
        _P3D.update(page=pg, srv=srv)
    return _P3D["page"]


def pose_phones(page, checks):
    """Swap every phone marked data-pose for a 3D render of the same screen at that pose."""
    import base64
    jobs = page.evaluate("""() => [...document.querySelectorAll('.bezel[data-pose]')].map(b => b.id)""")
    for bid in jobs:
        try:
            rect = page.evaluate("""(id) => { const b = document.getElementById(id); b.classList.add('cap');
                document.querySelectorAll('.slide,#stage').forEach(e => e.style.overflow = 'visible');
                const r = b.querySelector('.scr').getBoundingClientRect();
                return {x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height,
                        s: parseFloat(b.querySelector('.scr').dataset.s), pose: JSON.parse(b.dataset.pose),
                        paper: !!b.closest('.paper')}; }""", bid)
            # element screenshots capture beyond the viewport, so a phone bleeding off the slide still comes out whole
            png = page.locator(f"#{bid} .scr").screenshot(type="png", animations="disabled")
            p3 = phone3d_page(page.context.browser)
            pose = rect["pose"]
            out = p3.evaluate("(o) => window.renderPhone(o)", {
                "screen": "data:image/png;base64," + base64.b64encode(png).decode(), "s": rect["s"],
                "rx": pose.get("rx", 0), "ry": pose.get("ry", 0), "rz": pose.get("rz", 0),
                "finish": "silver" if rect["paper"] else "black", "shadow": 0.38, "lift": 70})
            page.evaluate("""([id, o, dim]) => { const b = document.getElementById(id); b.classList.remove('cap'); b.classList.add('is3d');
                document.querySelectorAll('.slide,#stage').forEach(e => e.style.overflow = '');
                const im = new Image(); im.className = 'p3d'; im.src = o.png; im.width = o.w; im.height = o.h;
                im.style.left = `${b.offsetWidth / 2 - o.w / 2}px`; im.style.top = `${b.offsetHeight / 2 - o.h / 2}px`;
                if (dim) im.style.filter = 'saturate(.8) brightness(.92)';
                b.appendChild(im);
                // the label chip follows the phone's real top edge
                const chip = b.parentElement.querySelector(':scope > .chip');
                if (chip) { const ox = b.offsetLeft + b.offsetWidth / 2 - o.w / 2, oy = b.offsetTop + b.offsetHeight / 2 - o.h / 2;
                  const [x1, y1] = o.tl, [x2, y2] = o.tr, ang = Math.atan2(y2 - y1, x2 - x1) * 180 / Math.PI;
                  chip.style.left = `${ox + x1}px`; chip.style.top = `${oy + y1 - chip.offsetHeight - 14}px`;
                  chip.style.transform = `rotate(${ang}deg)`; chip.style.transformOrigin = '0 100%'; }
                return im.decode(); }""", [bid, out, bool(pose.get("dim"))])
        except Exception as e:  # keep the post: fall back to the flat 2D angle
            checks.append({"level": "warn", "msg": f"3D phone failed ({str(e)[:120]}); used the flat frame"})
            page.evaluate("""(id) => { const b = document.getElementById(id); b.classList.remove('cap');
                document.querySelectorAll('.slide,#stage').forEach(e => e.style.overflow = '');
                document.querySelectorAll('.cover-tilt .covph, .cover-type .covph, .cover-pair .p').forEach(el => el.classList.add('angled')); }""", bid)


def render_carousel(spec, outdir: Path, page):
    checks, files = [], []
    for i in range(1, slide_count(spec) + 1):
        res = page.evaluate("([s, p]) => window.boot(s, p)", [spec, {"slide": i}])
        for c in res:
            c["slide"] = i
        checks += res
        pose_phones(page, checks)
        el = page.query_selector(".slide")
        fn = outdir / f"slide-{i:02d}.jpg"
        el.screenshot(path=str(fn), type="jpeg", quality=92)
        files.append(fn)
    # LinkedIn document post
    from PIL import Image
    ims = [Image.open(f).convert("RGB") for f in files]
    ims[0].save(outdir / "carousel.pdf", save_all=True, append_images=ims[1:], resolution=96)
    return checks


def render_video(spec, outdir: Path, page, silent=False, ctx=None):
    # Deterministic: window.renderVideo(spec) prepares, window.frame(t) draws time t.
    voice, vchecks = [], []
    if spec["format"] == "story-video":
        from voiceover import synthesize
        voice, vchecks = synthesize(spec, ROOT / "out" / ".vo-cache", silent=silent)
        if voice:
            spec["data"]["voDurations"] = [v["secs"] if v else None for v in voice]
            spec["data"]["voWords"] = [v.get("words") if v else None for v in voice]
    meta = page.evaluate("(s) => window.prepareVideo(s)", spec)
    checks = vchecks + meta.get("checks", [])
    if ctx is not None:  # timing for the pre-post check (engine/prepost.py)
        ctx.update(meta=meta, voice=voice)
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
        cmd += ["-shortest", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-maxrate", "7M", "-bufsize", "14M", "-pix_fmt", "yuv420p",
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
            ctx = {}
            checks = render_carousel(spec, outdir, page) if fmt in CAROUSELS else render_video(spec, outdir, page, silent=args.silent, ctx=ctx)
            from factcheck import check as factcheck
            checks += factcheck(spec)
            import prepost  # score and fixes, shown in the PR preview; never fails the render itself
            pp = prepost.run(spec, checks, ctx.get("meta"), ctx.get("voice"))
            (outdir / "prepost.json").write_text(json.dumps(pp, indent=1, ensure_ascii=False))
            page.close()
            (outdir / "checks.json").write_text(json.dumps(checks, indent=1, ensure_ascii=False))
            errs = [c for c in checks if c["level"] == "error"]
            warns = [c for c in checks if c["level"] == "warn"]
            status = "FAIL" if errs else "ok"
            print(f"{status}  {spec['id']}  ({len(errs)} errors, {len(warns)} warnings, pre-post {pp['score']}/100)")
            for c in errs + warns:
                where = f"slide {c['slide']}: " if "slide" in c else ""
                print(f"   {c['level']}: {where}{c['msg']}")
            failed |= bool(errs)
        browser.close()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
