"""Hooks first (docs/HOOKS.md): the pre-post check's hook rules for carousels and videos, the optional
"hooks" list, and every worked example in the rulebook."""
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
import calibrate  # noqa: E402
import prepost  # noqa: E402

from publish import preview  # noqa: E402

CAPTION = {"instagram": "Motel owners: this one is for you.\n\nComment AUDIT and I'll send the link."}


def video(text, vo, **data):
    return {"id": "v", "format": "scene-video", "captions": CAPTION,
            "data": {"scene": "kinetic", "beats": [{"text": text, "vo": vo}, {"text": "Then the fix.", "vo": "Then we fix it."}], **data}}


def cover(hook, sub="", stat="", fmt="stat-carousel"):
    return {"id": "c", "format": fmt, "captions": CAPTION,
            "data": {"hook": hook, "hookSub": sub, "coverStat": {"value": stat, "label": sub}}}


def rules(spec):
    return {f["rule"] for f in prepost.run(spec)["fixes"] if f["pts"]}


def test_cover_number_reader_and_banned_opener():
    good = cover("Why $24 of every $160 room never reaches you.", "Caravan parks: where it goes when your website sends the guest elsewhere.")
    assert not {r for r in rules(good) if r.startswith("cover.")}
    assert "cover.no_number" in rules(cover("Motels: your website hides the price."))
    assert "cover.no_number" not in rules(cover("Motels: your website hides the price.", stat="13 of 15"))
    assert "cover.no_reader" in rules(cover("Your website loses $60 a weekend."))
    assert "cover.no_reader" not in rules(cover("Your website loses $60 a weekend.", "Motel owners: here's the sum."))
    assert "cover.banned_opener" in rules(cover("Did you know 3 in 4 motel sites are slow?"))
    assert "cover.banned_opener" in rules(cover("Welcome to 5 tips for motel owners."))
    assert "cover.banned_opener" not in rules(cover("Cottage owners: drop the ‘Welcome to’. 1 line."))


def test_video_hook_rules():
    good = video("Your $400 weekend. $60 gone.", "Motel owners: your website cost you sixty dollars.")
    assert not {r for r in rules(good) if r.startswith("hook.")}
    assert "hook.no_frame0_text" in rules(video("", "Motel owners: your website cost you sixty dollars."))
    assert "hook.no_number" in rules(video("Your motel's website. Tonight.", "Motel owners: your website loses bookings."))
    assert "hook.no_reader" in rules(video("Your $400 weekend. $60 gone.", "Your website cost you sixty dollars."))
    assert "hook.banned_opener" in rules(video("Hi, I'm Graham.", "[warm] Hi, I'm Graham. Your motel website cost you sixty dollars."))
    assert "hook.banned_opener" in rules(video("$60 gone. Your motel's website.", "[warm] Did you know your website cost you sixty dollars?"))
    # a spoken number word counts, and so does a reader named only in the spoken line
    assert not {"hook.no_number", "hook.no_reader"} & rules(video("Your website. Gone.", "Sixty bucks. That's your motel's website."))


def test_fixes_are_plain_sentences():
    r = prepost.run(video("", "Welcome back. Your website loses bookings."))
    msgs = [f["msg"] for f in r["fixes"] if f["rule"].startswith("hook.")]
    assert msgs and all(m[0].isupper() and m.rstrip().endswith(".") and "—" not in m for m in msgs)


def test_comment_word_on_screen_counts_and_must_be_live():
    spec = video("Your $400 weekend. $60 gone.", "Motel owners: your website cost you sixty dollars.", cta={"word": "DATES"})
    spec["captions"] = {"instagram": "Motel owners: where the $60 goes."}
    assert not {"cta.no_ask", "cta.dead_keyword"} & rules(spec)
    spec["data"]["cta"] = {"word": "BANANA"}
    assert "cta.dead_keyword" in rules(spec)
    card = cover("Why $24 of every $160 room never reaches you.", "Caravan parks: your website.")
    card["captions"], card["data"]["cta"] = {"instagram": "Caravan parks: the sum."}, {"headline": "Comment AUDIT."}
    assert "cta.no_ask" not in rules(card)


def test_hooks_list_is_advice_only():
    spec = cover("Why $24 of every $160 room never reaches you.", "Caravan parks: your website.")
    base = prepost.run(spec)["score"]
    five = [{"text": f"hook {i}", "score": s} for i, s in enumerate((9, 8, 7, 7, 6))]
    five[0]["picked"] = True
    spec["hooks"] = five
    r = prepost.run(spec)
    assert r["score"] == base and not [f for f in r["fixes"] if f["area"] == "note"]
    spec["hooks"] = five[:3]
    assert "Write five" in [f for f in prepost.run(spec)["fixes"] if f["area"] == "note"][0]["msg"]
    spec["hooks"] = [dict(h, picked=(i == 2)) for i, h in enumerate(five)]
    assert "outscores" in [f for f in prepost.run(spec)["fixes"] if f["area"] == "note"][0]["msg"]
    assert prepost.run(spec)["score"] == base


def test_preview_shows_the_hooks_table():
    spec = {"hooks": [{"text": "second | best", "score": 8}, {"text": "best", "score": 9, "picked": True}, {"text": "third", "score": 7}]}
    out = preview.hooks_table(spec)
    assert out[4] == "| best | 9 | picked |" and out[5] == "| second \\| best | 8 | runner-up, ships as a variant |"
    assert preview.hooks_table({}) == []


def test_calibration_learns_the_new_rule_ids():
    now = datetime(2027, 1, 4, tzinfo=timezone.utc)
    hit = [{"id": f"a{i}", "platform": "instagram", "at": "2027-01-04", "rel": 0.4, "score": 80,
            "rules": ["cover.no_reader"], "base": {"cover.no_reader": 4}} for i in range(6)]
    miss = [{"id": f"b{i}", "platform": "instagram", "at": "2027-01-04", "rel": 1.6, "score": 90, "rules": [], "base": {}} for i in range(6)]
    cfg, notes = calibrate.tune(hit + miss, {"enabled": True, "holdBelow": 60, "readers": ["motel"]}, now)
    assert cfg["weights"]["cover.no_reader"] > 4 and cfg["readers"] == ["motel"]
    assert any("cover.no_reader" in n for n in notes)


def _tables(heading):
    """Rows of every table that follows a line starting with `heading` in docs/HOOKS.md, as lists of cells."""
    rows, on = [], False
    for line in (ROOT / "docs" / "HOOKS.md").read_text(encoding="utf-8").splitlines():
        if line.startswith(heading):
            on = True
        elif on and line.startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if not set(cells[0]) <= set("-: ") and cells[0] not in ("On screen, beat 1", "Cover hook"):
                rows.append(cells)
        elif on and line.strip() and not line.startswith("|"):
            on = False
    return rows


def test_every_video_example_in_the_rulebook_passes():
    rows = [r for r in _tables("Video examples:") if len(r) == 5]
    assert len(rows) == 18
    bad = {text: b for text, vo, *_ in rows
           if (b := {r for r in rules(video(text, vo)) if r.startswith("hook.") or r == "idea.screen_line"})}
    assert not bad


def test_every_cover_example_in_the_rulebook_passes():
    rows = [r for r in _tables("Cover examples") if len(r) == 4]
    assert len(rows) == 18
    bad = {hook: b for hook, stat, sub, _ in rows
           if (b := {r for r in rules(cover(hook, sub, stat, "redesign-carousel")) if r.startswith("cover.")} | ({"over 50 characters"} if len(hook) > 50 else set()))}
    assert not bad


def test_rulebook_has_no_em_dashes():
    assert "—" not in (ROOT / "docs" / "HOOKS.md").read_text(encoding="utf-8")
