"""Pre-post check, remix winners and swipe-file outliers (Ripping-style loop, 18 Dec 2026)."""
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "engine"))
import prepost  # noqa: E402
from publish import review, swipe  # noqa: E402


def story(first_vo, first_text="Your site hides the price.", caption="Comment DATES for a free recording."):
    beats = [{"show": "before", "focus": "hero", "text": first_text, "vo": first_vo},
             {"show": "after", "focus": "price", "text": "Price up top.", "vo": "So the price goes up top."},
             {"show": "after", "tap": "book", "text": "Booked direct.", "vo": "They book direct, and you keep the sixty bucks."}]
    return {"id": "t", "format": "story-video", "data": {"beats": beats}, "captions": {"instagram": caption}}


def test_good_hook_scores_high():
    r = prepost.run(story("Motels: your website hides the price. Guests go to Booking.com."))
    assert r["score"] >= 85 and not r["hold"]
    assert r["retention"] and r["retention"][0] <= 100


def test_slow_vague_hook_loses_points_pinned_to_seconds():
    vo = ("So there is this thing that happens a lot of the time when people look around online for somewhere "
          "nice and quiet to stay")
    r = prepost.run(story(vo, first_text="Somewhere to stay"))
    areas = [f["area"] for f in r["fixes"] if f["pts"]]
    assert areas.count("hook") >= 2
    assert all(f["at"] is not None for f in r["fixes"] if f["area"] == "hook")
    assert r["score"] < 85


def test_dead_keyword_is_flagged():
    r = prepost.run(story("Your website hides the price.", caption="Comment BANANA for a recording."))
    assert any("BANANA" in f["msg"] for f in r["fixes"])


def test_hold_below_threshold_and_override(monkeypatch):
    monkeypatch.setattr(prepost, "config", lambda: {"enabled": True, "holdBelow": 99})
    spec = story("Your website hides the price.", caption="no ask")
    assert prepost.run(spec)["hold"]
    spec["prepostOverride"] = "Graham ok'd"
    assert not prepost.run(spec)["hold"]


def test_measured_timing_uses_voice_words():
    spec = story("Your website hides the price.")
    voice = [{"secs": 4.5, "words": [["Your", 0.0], ["website", 0.3], ["hides", 3.6], ["the", 3.8], ["price.", 4.1]]},
             {"secs": 1.5, "words": []}, {"secs": 2.0, "words": []}]
    r = prepost.run(spec, [], {"starts": [0.5, 5.2, 7.0], "duration": 9.5}, voice)
    assert any(f["area"] == "hook" and "first sentence" in f["msg"] for f in r["fixes"])
    assert not any(f["area"] == "note" for f in r["fixes"])


def test_carousel_hook_rules():
    spec = {"id": "c", "format": "redesign-carousel", "captions": {"instagram": "Comment DATES"},
            "data": {"hook": "A very long hook that goes on and on about many things at once", "hookSub": "Motels: guests ask"}}
    r = prepost.run(spec)
    assert {f["area"] for f in r["fixes"]} >= {"hook"} and r["score"] <= 85
    assert "Pre-post check" in prepost.markdown(r)


def row(i, views, comments=0):
    return {"id": i, "platform": "tiktok", "format": "story-video", "variant": None, "hook": "h",
            "m": {"views": views, "comments": comments}}


def test_remix_picks_clear_winners_only():
    rows = [row("a", 2000, 3), row("b", 100), row("c", 120), row("d", 90)]
    assert [r["id"] for r in review.winners(rows)] == ["a"]
    text = review.report(rows, 7)
    assert "Remix these winners" in text and "`a`" in text and "carousel" in text
    assert review.winners([row("a", 100), row("b", 110)]) == []


def test_swipe_outliers_against_own_median():
    media = [{"media_product_type": "REELS", "view_count": v, "timestamp": "2026-12-10T00:00:00+0000",
              "caption": "Hook line\n#tag", "permalink": f"https://x/{v}"} for v in (100, 120, 90, 110, 900)]
    media.append({"media_product_type": "FEED", "like_count": 9999, "timestamp": "2026-12-10T00:00:00+0000"})
    out = swipe.outliers("acct", media, datetime(2026, 11, 1, tzinfo=timezone.utc), 2.0)
    assert [o["views"] for o in out] == [900] and out[0]["hook"] == "Hook line" and out[0]["ratio"] >= 8


def test_calibration_learns_weights_and_accuracy():
    import calibrate
    now = datetime(2026, 12, 21, tzinfo=timezone.utc)
    hist = []
    for k in range(12):  # rule "hook.no_pull" fires on the 6 posts that did badly
        bad = k < 6
        hist.append({"id": str(k), "platform": "tiktok", "at": "2026-12-14", "rel": 0.4 if bad else 1.6,
                     "score": 70 if bad else 95, "rules": ["hook.no_pull"] if bad else [], "base": {"hook.no_pull": 7}})
    cfg, notes = calibrate.tune(hist, {"enabled": True, "holdBelow": 60}, now)
    assert cfg["accuracy"]["correlation"] > 0.8
    assert cfg["weights"]["hook.no_pull"] > 7 and any("hook.no_pull" in n for n in notes)
    for h in hist:  # now the rule fires on the good posts: it should lose weight
        h["rules"] = [] if h["rules"] else ["hook.no_pull"]
    cfg2, _ = calibrate.tune(hist, {"weights": {"hook.no_pull": 7}}, now)
    assert cfg2["weights"]["hook.no_pull"] < 7


def test_calibration_switches_hold_off_when_score_is_useless():
    import calibrate
    now = datetime(2026, 12, 21, tzinfo=timezone.utc)
    hist = [{"id": str(k), "platform": "t", "at": "2026-12-14", "rel": 1.0 + (k % 2), "score": 90 - (k % 2) * 10,
             "rules": [], "base": {}} for k in range(24)]  # higher score, worse result
    cfg, notes = calibrate.tune(hist, {"enabled": True}, now)
    assert cfg["enabled"] is False and any("no longer holds" in n for n in notes)


def test_swipe_account_list_improves_itself():
    cfg = {"accounts": [], "maxActive": 30, "tryPerRun": 5, "dropAfterRuns": 2, "dropAfterErrors": 2}
    st = {"active": {"old": {"added": "x", "runs": 3, "outliers": 0, "lastOutlier": None, "errors": 0, "dry": 1}},
          "candidates": ["newgood", "newbad"], "dropped": {}}
    notes = swipe.update_state(st, cfg, {"newgood": {"reels": 10, "outliers": 1, "mentions": ["Studio.X"]},
                                         "newbad": {"error": "HTTP 400"}, "old": {"reels": 10, "outliers": 0}}, "2026-12-18")
    assert "newgood" in st["active"] and "newbad" in st["candidates"] and "old" in st["dropped"]  # an error gets a second try
    swipe.update_state(st, cfg, {"newbad": {"error": "HTTP 400"}}, "2026-12-19")
    assert "newbad" in st["dropped"]
    assert "studio.x" in st["candidates"] and notes


def test_calibration_skips_platforms_that_gave_no_numbers():
    import calibrate
    from datetime import datetime, timezone
    spec = {"id": "x", "format": "redesign-carousel", "data": {"hook": "Your site hides the price."}, "captions": {}}
    rows = [{"id": "a", "platform": "facebook", "m": {}, "spec": spec},
            {"id": "b", "platform": "tiktok", "m": {"views": 0, "likes": 0}, "spec": spec},
            {"id": "c", "platform": "instagram", "m": {"views": 40}, "spec": spec}]
    hist = calibrate.record(rows, review.score, prepost.run, datetime(2026, 12, 28, tzinfo=timezone.utc), [])
    assert [h["id"] for h in hist] == ["c"]


def test_winners_become_remix_ideas_once():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "engine"))
    import ideas
    bank = {"pillars": {"eyes": "x"}, "ideas": [{"id": "idea-007", "funnel": "top", "pillar": "eyes", "status": "posted",
                                                "bigQuestion": "Can guests find the price?", "hooks": ["a", "b", "c"]}]}
    spec = {"id": "s1", "format": "race-video", "funnel": "top", "idea": "idea-007",
            "hooks": [{"text": "Picked", "picked": True}, {"text": "Runner up"}]}
    w = [{"id": "s1", "platform": "instagram", "hook": "How many presses until a price?", "spec": spec, "score": 9}]
    added = ideas.from_winners(bank, w, "2027-01-04")
    assert len(added) == 1 and added[0]["pillar"] == "remix" and added[0]["status"] == "new"
    assert added[0]["bigQuestion"] == "Can guests find the price?" and added[0]["hooks"][0] == "Runner up"
    assert added[0]["id"] == "idea-008" and "remix" in bank["pillars"]
    assert ideas.from_winners(bank, w) == []  # never twice for the same winner
    assert not ideas.check(bank)
