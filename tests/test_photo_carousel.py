"""photo-carousel (engine/render.py render_photos): finished pictures are posted as they are, with checks."""
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
import render  # noqa: E402
from publish.common import Assets, kind_of  # noqa: E402


def pics(tmp_path, sizes, fmt="JPEG"):
    out = []
    for i, size in enumerate(sizes):
        p = tmp_path / f"p{i}.{'jpg' if fmt == 'JPEG' else 'png'}"
        Image.new("RGB", size, "white").save(p, fmt)
        out.append(str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p))
    return out


def spec(slides, alt=None):
    return {"id": "x", "format": "photo-carousel", "data": {"slides": slides}, "alt": alt if alt is not None else ["a"] * len(slides)}


def test_copies_slides_in_order_and_publishes_as_a_carousel(tmp_path, monkeypatch):
    monkeypatch.setattr(render, "ROOT", Path("/"))
    s = spec(pics(tmp_path, [(1080, 1350)] * 3))
    out = tmp_path / "out"
    out.mkdir()
    assert render.render_photos(s, out) == []
    assert [p.name for p in sorted(out.glob("slide-*.jpg"))] == ["slide-01.jpg", "slide-02.jpg", "slide-03.jpg"]
    assert kind_of(s) == "carousel" and len(Assets.from_dir(s, out).slides) == 3
    assert render.slide_count(s) == 3


def test_refuses_mixed_sizes_wrong_shape_png_and_one_slide(tmp_path, monkeypatch):
    monkeypatch.setattr(render, "ROOT", Path("/"))
    out = tmp_path / "out"
    out.mkdir()
    msgs = lambda s: " | ".join(c["msg"] for c in render.render_photos(s, out) if c["level"] == "error")
    assert "differ in size" in msgs(spec(pics(tmp_path, [(1080, 1350), (1080, 1080)])))
    assert "4:5 to 1.91:1" in msgs(spec(pics(tmp_path, [(1080, 1920), (1080, 1920)])))
    assert "not JPEG" in msgs(spec(pics(tmp_path, [(1080, 1350)] * 2, fmt="PNG")))
    assert "2 to 10 slides" in msgs(spec(pics(tmp_path, [(1080, 1350)])))
    assert "missing picture" in msgs(spec(["/nope/slide.jpg", "/nope/slide2.jpg"]))
