#!/usr/bin/env python3
"""Style from a reference: measure a Reel or Short we like, so a new style can be built to match its feel.

Ripping-style "paste a reel, get a style", done our way: this measures the reference (length, cuts,
pace in the first 3 seconds, palette) and draws a contact sheet. A Claude Code session then builds
a new style family in engine/kit from the style card, in Pryce's own type, colours and phones.
Never copy the reference's footage, words, music, logo or exact layout: borrow pace and structure.

    python engine/reference.py clip.mp4 --name tidy-cuts            # a file Graham saved
    python engine/reference.py "https://youtube.com/shorts/..." --name tidy-cuts   # needs yt-dlp

Writes out/reference/<name>/contact.jpg and style-card.json, and prints the card.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def fetch(src: str, tmp: Path) -> Path:
    if Path(src).is_file():
        return Path(src)
    if not shutil.which("yt-dlp"):
        sys.exit("That's a link and yt-dlp isn't installed (pip install yt-dlp), or save the clip and pass the file.")
    out = tmp / "ref.mp4"
    subprocess.run(["yt-dlp", "-q", "-f", "mp4/best", "-o", str(out), src], check=True)
    return out


def duration(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def cuts(path: Path, threshold: float) -> list[float]:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-vf", f"select='gt(scene,{threshold})',showinfo",
                        "-an", "-f", "null", "-"], capture_output=True, text=True)
    return [round(float(t), 2) for t in re.findall(r"pts_time:([\d.]+)", r.stderr)]


def contact_sheet(path: Path, dur: float, dest: Path, every: float = 0.5, cols: int = 8):
    from PIL import Image
    with tempfile.TemporaryDirectory() as td:
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"fps={1 / every},scale=180:-2",
                        "-q:v", "4", f"{td}/f%04d.jpg"], check=True)
        frames = [Image.open(f).convert("RGB") for f in sorted(Path(td).glob("f*.jpg"))]
    if not frames:
        return []
    w, h = frames[0].size
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w, rows * h), "white")
    for k, im in enumerate(frames):
        sheet.paste(im, ((k % cols) * w, (k // cols) * h))
    sheet.save(dest, quality=85)
    small = sheet.resize((max(1, sheet.width // 4), max(1, sheet.height // 4)))
    pal = small.quantize(colors=6).getpalette()[:18]
    return ["#%02x%02x%02x" % tuple(pal[i:i + 3]) for i in range(0, 18, 3)]


def card(name: str, dur: float, cut_times: list[float], palette: list[str]) -> dict:
    shots = [b - a for a, b in zip([0.0] + cut_times, cut_times + [dur]) if b - a > 0.05]
    return {"name": name, "seconds": round(dur, 1), "cuts": len(cut_times),
            "cutsInFirst3s": sum(1 for t in cut_times if t <= 3), "avgShotSecs": round(sum(shots) / len(shots), 2) if shots else dur,
            "longestShotSecs": round(max(shots), 2) if shots else dur, "cutTimes": cut_times, "palette": palette,
            "build": "Match the pace (avg shot, cuts in the first 3 s, longest hold) and the structure. "
                     "Use Pryce type, colours and phones, never the reference's footage, words, music or layout."}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("src", help="video file, or a link if yt-dlp is installed")
    ap.add_argument("--name", required=True)
    ap.add_argument("--threshold", type=float, default=0.3, help="scene-change sensitivity (0.2 more cuts, 0.4 fewer)")
    args = ap.parse_args(argv)
    dest = ROOT / "out" / "reference" / args.name
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        path = fetch(args.src, Path(td))
        dur = duration(path)
        c = card(args.name, dur, cuts(path, args.threshold), contact_sheet(path, dur, dest / "contact.jpg"))
    (dest / "style-card.json").write_text(json.dumps(c, indent=1))
    print(json.dumps(c, indent=1))
    print(f"Contact sheet: {dest / 'contact.jpg'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
