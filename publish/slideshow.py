"""Turn a carousel's slides into a short silent video.

TikTok has been refusing photo posts through the API (public, private and as drafts) since
19 Dec 2026, while videos go through. So every carousel also gets slideshow.mp4, made when its
media is staged, and the TikTok publisher sends that instead of the photos.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

SECONDS_PER_SLIDE = 3.5
FPS = 30


def make_slideshow(slides: list[Path], out: Path, seconds: float = SECONDS_PER_SLIDE,
                   runner=subprocess.run) -> Path:
    """Write slides (in order) to out as an H.264 MP4 with a silent AAC track.

    Each slide is held for `seconds`. The frame size is the first slide's, rounded down to even numbers.
    Raises RuntimeError when ffmpeg fails."""
    if not slides:
        raise RuntimeError("no slides")
    out = Path(out)
    tmp = out.with_suffix(".part.mp4")
    lst = out.with_suffix(".txt")
    lines = []
    for s in slides:
        lines += [f"file '{Path(s).resolve()}'", f"duration {seconds}"]
    lines.append(f"file '{Path(slides[-1]).resolve()}'")   # concat demuxer needs the last file twice
    lst.write_text("\n".join(lines) + "\n")
    total = seconds * len(slides)
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "concat", "-safe", "0", "-i", str(lst),
           "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
           "-vf", f"scale=trunc(iw/2)*2:trunc(ih/2)*2,fps={FPS},format=yuv420p",
           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "128k",
           "-t", f"{total:.2f}", "-movflags", "+faststart", str(tmp)]
    try:
        r = runner(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"ffmpeg failed: {(r.stderr or '').strip()[-400:]}")
        Path(tmp).replace(out)
    finally:
        lst.unlink(missing_ok=True)
        Path(tmp).unlink(missing_ok=True)
    return out
