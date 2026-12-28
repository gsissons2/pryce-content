import json
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image

from publish import zernio
from publish.common import Assets
from publish.run import add_slideshow
from publish.slideshow import make_slideshow

SPEC = {"id": "x-carousel", "format": "redesign-carousel",
        "captions": {"tiktok": "One. Two #web", "instagram": "One. Two"}}


def slides(d: Path, n=3):
    for i in range(n):
        Image.new("RGB", (1081, 1350), (i * 60, 20, 20)).save(d / f"slide-{i + 1}.jpg")
    return sorted(d.glob("slide-*.jpg"))


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_make_slideshow_real(tmp_path):
    out = make_slideshow(slides(tmp_path), tmp_path / "slideshow.mp4", seconds=1)
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height",
                            "-of", "json", str(out)], capture_output=True, text=True)
    info = json.loads(probe.stdout)
    assert {s["codec_type"] for s in info["streams"]} == {"video", "audio"}
    v = [s for s in info["streams"] if s["codec_type"] == "video"][0]
    assert (v["width"], v["height"]) == (1080, 1350)
    assert 2.8 < float(info["format"]["duration"]) < 3.3
    assert not list(tmp_path.glob("*.txt")) and not list(tmp_path.glob("*.part.mp4"))


def test_add_slideshow_only_for_tiktok_carousels(tmp_path):
    slides(tmp_path)
    made = []
    maker = lambda s, out: made.append(out) or out.write_bytes(b"x")
    assert add_slideshow(SPEC, ["instagram"], tmp_path, maker) is False
    assert add_slideshow({**SPEC, "format": "race-video"}, ["tiktok"], tmp_path, maker) is False
    assert add_slideshow(SPEC, ["tiktok", "instagram"], tmp_path, maker) is True
    assert add_slideshow(SPEC, ["tiktok"], tmp_path, maker) is False   # already there
    assert made == [tmp_path / "slideshow.mp4"]


def test_add_slideshow_failure_does_not_raise(tmp_path):
    slides(tmp_path)

    def boom(s, out):
        raise RuntimeError("no ffmpeg")
    assert add_slideshow(SPEC, ["tiktok"], tmp_path, boom) is False


def test_carousel_with_slideshow_posts_as_video(tmp_path):
    slides(tmp_path)
    (tmp_path / "slideshow.mp4").write_bytes(b"x")
    a = Assets.from_dir(SPEC, tmp_path)
    assert a.slideshow and a.slideshow in a.public_files()
    a.urls = {p.name: f"https://h/{p.name}" for p in a.public_files()}
    body, _ = zernio.tiktok_body(SPEC, a, "acc")
    data = body["platforms"][0]["platformOptions"]
    assert "mediaType" not in data and data["allowDuet"]   # v2: the media decides video or photo
    assert body["mediaItems"] == [{"type": "video", "url": "https://h/slideshow.mp4"}]
    assert body["content"].startswith("One. Two")


def test_carousel_without_slideshow_still_posts_photos(tmp_path):
    slides(tmp_path)
    a = Assets.from_dir(SPEC, tmp_path)
    assert a.slideshow is None and a.public_files() == a.slides
    a.urls = {p.name: f"https://h/{p.name}" for p in a.slides}
    body, _ = zernio.tiktok_body(SPEC, a, "acc")
    opts = body["platforms"][0]["platformOptions"]
    assert "mediaType" not in opts and opts["photoCoverIndex"] == 0
    assert [m["type"] for m in body["mediaItems"]] == ["image"] * len(a.slides)


def test_slideshow_uses_its_own_idempotency_key(tmp_path, monkeypatch):
    slides(tmp_path)
    (tmp_path / "slideshow.mp4").write_bytes(b"x")
    a = Assets.from_dir(SPEC, tmp_path)
    a.urls = {p.name: f"https://h/{p.name}" for p in a.public_files()}
    seen = {}

    class Z:
        def __init__(self, http):
            pass

        def account_id(self, *a):
            return "acc"

        def create_and_wait(self, body, platform, idem):
            seen["idem"] = idem
            return {"id": "1"}
    monkeypatch.setattr(zernio, "Zernio", Z)
    zernio.publish_tiktok(None, SPEC, a)
    assert seen["idem"] == "pryce-x-carousel-tiktok-1-video"
