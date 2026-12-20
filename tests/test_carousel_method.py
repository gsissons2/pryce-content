"""Carousel method (Graham, 20 Dec 2026; docs/WRITER.md): 3:4 slides, 60 words a slide, slide 2 a second hook.
The pre-post checks are advisory: small points, never a HOLD on their own."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
import prepost  # noqa: E402
import render  # noqa: E402


def stat(slides, **data):
    return {"id": "t", "format": "stat-carousel", "captions": {"instagram": "Comment AUDIT #motels"},
            "data": dict({"audience": "Motel owners", "hook": "Your Book button does nothing.", "hookSub": "Motel websites",
                          "slides": slides}, **data)}


def rules(r):
    return {f["rule"]: f for f in r["fixes"]}


def test_slide_size_is_3x4_everywhere():
    assert (render.SLIDE_W, render.SLIDE_H) == (1080, 1440)
    css = (ROOT / "engine/kit/kit.css").read_text()
    assert re.search(r"\.slide\{[^}]*width:1080px;height:1440px", css)
    assert "const SLIDE_H = 1440" in (ROOT / "engine/kit/slides.js").read_text()
    assert json.loads((ROOT / "config/brand.json").read_text())["canvas"]["carousel"]["h"] == 1440
    for f in ("engine/render.py", "engine/still.py", "engine/grid.py", "engine/kit/slides.js", "engine/kit/kit.css"):
        assert "1350" not in (ROOT / f).read_text(), f


def test_slide_over_60_words_costs_small_points():
    long = " ".join(["word"] * 70)
    r = prepost.run(stat([{"type": "statement", "title": "A short headline.", "body": long}]))
    f = rules(r)["carousel.slide_words"]
    assert "slide 2 (73 words)" in f["msg"] and f["pts"] == 2
    ok = prepost.run(stat([{"type": "statement", "title": "A short headline.", "body": " ".join(["word"] * 50)}]))
    assert "carousel.slide_words" not in rules(ok)


def test_slide_words_points_are_capped():
    long = {"type": "statement", "title": "x", "body": " ".join(["word"] * 70)}
    f = rules(prepost.run(stat([long] * 6)))["carousel.slide_words"]
    assert f["pts"] == 6


def test_slide_two_intro_is_flagged():
    for title in ("Here's why.", "Let's look at your homepage.", "So, what happened?", "In this post: three fixes"):
        r = prepost.run(stat([{"type": "statement", "title": title}]))
        assert rules(r)["carousel.slide2_intro"]["pts"] == 3, title


def test_slide_two_hook_is_not_flagged():
    for title in ("The page appears. They tap Book. Nothing happens.", "Today’s hours, or the day you’re back.",
                  "43% of websites were slow to respond."):
        r = prepost.run(stat([{"type": "statement", "title": title}]))
        assert "carousel.slide2_intro" not in rules(r), title


def test_only_slide_two_is_read_for_intros():
    slides = [{"type": "statement", "title": "Nothing happens when they tap Book."}, {"type": "statement", "title": "Here's why."}]
    assert "carousel.slide2_intro" not in rules(prepost.run(stat(slides)))


def test_slides_per_format():
    lst = {"format": "list-carousel", "data": {"hook": "3 things", "groups": [
        {"title": "Here's the first screen", "items": [{"name": "Show a price", "why": "Put a rate up top.", "visual": {"screen": "x"}}]}]}}
    assert prepost.carousel_slides(lst)[1] == ["Here's the first screen", "Show a price", "Put a rate up top."]
    red = {"format": "redesign-carousel", "data": {"hook": "H", "hookSub": "S", "closeup": {"before": 0, "title": "Where does Book go?"},
                                                     "before": {"title": "B", "screen": "s", "items": [{"title": "t", "body": "b", "mark": "m"}]}}}
    s = prepost.carousel_slides(red)
    assert s[0] == ["H", "S"] and s[1] == ["Where does Book go?"] and s[2] == ["B", "t", "b"]
    assert prepost.carousel_slides(dict(red, data=dict(red["data"], design=1)))[1] == ["B", "t", "b"]


def test_method_alone_never_holds():
    long = {"type": "statement", "title": "Here's why.", "body": " ".join(["word"] * 70)}
    r = prepost.run(stat([long] * 8))
    assert sum(f["pts"] for f in r["fixes"] if f["rule"].startswith("carousel.")) <= 9


def test_long_list_slide_is_a_tip_without_points():
    items = [{"name": "Show a price now", "why": "Put a nightly rate on the first screen, before any scrolling at all.",
              "visual": {"screen": "x"}}] * 5
    spec = {"id": "t", "format": "list-carousel", "data": {"audience": "Motel owners", "hook": "5 things to fix",
                                                            "groups": [{"title": "Your first screen", "items": items}]}}
    f = rules(prepost.run(spec))["carousel.slide_words"]
    assert f["pts"] == 0 and f["area"] == "tip"
