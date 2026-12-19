"""Name the reader first, show the website: data.audience, data.phone, the pre-post rules and the clarity pack."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))

import clarity  # noqa: E402
import prepost  # noqa: E402
import render  # noqa: E402

QUEUE = sorted((ROOT / "queue").glob("*.json"))


def load(name):
    # a spec these tests use as a fixture may since have been parked in queue/paused/ (the publisher never reads it)
    path = ROOT / "queue" / name
    return json.loads((path if path.exists() else ROOT / "queue" / "paused" / name).read_text())


def kinetic(**data):
    d = {"scene": "kinetic", "cta": {"word": "AUDIT", "sub": "I’ll send a recording."},
         "beats": [{"tag": "3-second test", "text": "Tap your *own* number.", "vo": "[firm] Open your website. Tap your own number."},
                   {"big": "1", "text": "One tap should call you.", "vo": "One tap should call you.", "secs": 2.5},
                   {"text": "", "vo": "Want yours checked? Comment AUDIT."}]}
    d.update(data)
    return {"id": "t-kinetic", "format": "scene-video", "design": 2, "data": d, "captions": {"instagram": "Plumbers: does your number ring?"}}


# ---- the spec loader ----
def test_load_spec_swaps_phone_screen_names_for_the_screens(tmp_path):
    spec = kinetic(phone={"screen": "southgate-before", "side": "right"})
    spec["data"]["beats"][1]["phone"] = {"screen": "screens/southgate-after.json", "focus": "call"}
    spec["data"]["beats"][0]["phone"] = {"focus": 0.5}
    p = tmp_path / "s.json"
    p.write_text(json.dumps(spec))
    d = render.load_spec(p)["data"]
    assert d["phone"]["name"] == "southgate-before" and d["phone"]["screen"]["blocks"]
    assert d["beats"][1]["phone"]["name"] == "southgate-after" and d["beats"][1]["phone"]["screen"]["blocks"]
    assert d["beats"][0]["phone"] == {"focus": 0.5}


def test_every_screen_can_be_a_phone(tmp_path):
    for f in sorted((ROOT / "screens").glob("*.json")):
        p = tmp_path / "s.json"
        p.write_text(json.dumps(kinetic(phone={"screen": f.stem})))
        assert render.load_spec(p)["data"]["phone"]["screen"]["theme"]


# ---- pre-post ----
def test_opens_with_reader():
    R = prepost.READERS
    for yes in ("Motel owners: does your homepage show a price?", "Tradies, your number isn't tappable.", "Plumbers: tap your own number.",
                "Park owners: this booking.", "Caravan park owners: 3 taps.", "[firm] Plumbers: open your website.", "B&B owners: five taps."):
        assert prepost.opens_with_reader(yes, R), yes
    for no in ("Your motel loses $24 a night.", "Why motels hide the price.", "13 of 15 motel sites show no price.", "This booking: you lose $165.", ""):
        assert not prepost.opens_with_reader(no, R), no


def test_audience_earns_the_bonus_and_counts_as_naming_the_reader():
    plain = prepost.run(kinetic())
    named = prepost.run(kinetic(audience="Plumbers"))
    assert any(f["rule"] == "hook.no_reader" for f in plain["fixes"]) and not plain["bonuses"]
    assert any(f["rule"] == "hook.reader_not_first" and f["pts"] == 0 for f in plain["fixes"])
    assert [b["rule"] for b in named["bonuses"]] == ["hook.reader_first"] and named["bonuses"][0]["pts"] == 3
    assert not any(f["rule"] in ("hook.no_reader", "hook.reader_not_first") for f in named["fixes"])
    assert named["score"] > plain["score"]
    assert "done well (+3)" in prepost.markdown(named)


def test_hook_that_opens_on_the_reader_gets_the_smaller_bonus():
    spec = kinetic()
    spec["data"]["beats"][0]["text"] = "Plumbers: tap your *own* number."
    assert prepost.run(spec)["bonuses"][0]["pts"] == 2


def test_text_only_penalty_and_its_fix():
    bare = prepost.run(kinetic(audience="Plumbers"))
    f = [x for x in bare["fixes"] if x["rule"] == "visual.text_only"]
    assert len(f) == 1 and f[0]["pts"] == 3 and f[0]["msg"].startswith("Text only: no website on screen")
    shown = prepost.run(kinetic(audience="Plumbers", phone={"screen": "southgate-before"}))
    assert not any(x["rule"].startswith("visual.") for x in shown["fixes"]) and shown["score"] == bare["score"] + 3
    # a beat's own phone counts too
    spec = kinetic()
    spec["data"]["beats"][1]["phone"] = {"screen": "southgate-after"}
    assert prepost.shows_website(spec)


def test_scenes_that_cannot_show_a_site_get_advice_not_points():
    spec = kinetic(scene="lock", phone=None)
    r = prepost.run(spec)
    assert not any(x["rule"] == "visual.text_only" for x in r["fixes"])
    assert any(x["rule"] == "visual.no_website_scene" and x["pts"] == 0 for x in r["fixes"])
    for fmt in ("story-video", "race-video"):
        assert prepost.shows_website({"format": fmt, "data": {}})


def test_score_never_goes_over_100():
    assert all(prepost.run(json.loads(f.read_text()))["score"] <= 100 for f in QUEUE)


def test_new_rules_hold_nothing_in_the_queue():
    """Advisory sizes: with the bonus and the penalty, no queued post drops under the hold line (60)."""
    scores = {f.name: prepost.run(json.loads(f.read_text())) for f in QUEUE}
    assert min(r["score"] for r in scores.values()) >= 60
    assert not [n for n, r in scores.items() if r["hold"]]
    # the penalty alone can cost a post 3 points at most
    assert all(sum(x["pts"] for x in r["fixes"] if x["rule"].startswith("visual.")) <= 3 for r in scores.values())


# ---- clarity pack ----
LEAKS = {"0.7", "84", "hook", "before", "after", "end", "swipe", "flip", "form", "quote-form", "now", "Calendar", "both", "left", "right",
         "left-big", "right-big", "kinetic", "flash", "receipt", "lock", "chat", "walk", "ink", "blue", "paper", "amber", "problem", "fix",
         "number", "type", "pair", "crop", "tilt", "phone", "bio", "save", "comment", "review", "True", "False", "true", "false", "None"}


def test_pack_has_no_bare_non_display_values():
    for f in QUEUE + sorted((ROOT / "queue" / "examples").glob("*.json")):
        spec = json.loads(f.read_text())
        lines = clarity.shown(spec)
        assert lines, f.name
        bad = [t for t in lines if t in LEAKS or re.fullmatch(r"\d+\.\d+", t) or t.endswith((".json", ".jpg"))]
        assert not bad, (f.name, bad)
        for t in lines:
            assert "*" not in t and not re.search(r"\[(dry|firm|warm|flat|soft|calm|brisk|upbeat|serious)\]", t), (f.name, t)


def test_pack_leaves_out_timings_and_enum_values_from_a_spec_that_has_them():
    spec = kinetic(audience="Plumbers", phone={"screen": "southgate-before", "side": "right", "focus": 0.7}, endBg="amber", trialReel=True,
                   voice={"oneTake": True})
    spec["data"]["beats"][1].update(bg="amber", secs=2.5, phone={"focus": "quote-form"})
    lines = clarity.shown(spec)
    assert lines[0] == "PLUMBERS:" and lines[1] == "[phone showing southgate-before website]"
    assert lines[2:6] == ["3-SECOND TEST", "TAP YOUR OWN NUMBER.", "1", "ONE TAP SHOULD CALL YOU."]
    assert lines[-3:] == ["Want yours checked?", "COMMENT AUDIT", "I’ll send a recording."]
    for leak in ("0.7", "2.5", "amber", "right", "quote-form", "kinetic", "True"):
        assert leak not in lines
    assert clarity.spoken(spec) == ["Open your website. Tap your own number.", "One tap should call you.", "Want yours checked? Comment AUDIT."]
    text = clarity.pack(spec, 1)
    assert text.startswith("## Post 1 (Video)") and "> Plumbers: does your number ring?" in text and "t-kinetic" not in text


def test_pack_notes_a_change_of_phone_screen():
    spec = kinetic(phone={"screen": "southgate-before"})
    spec["data"]["beats"][1]["phone"] = {"screen": "southgate-after", "focus": "call"}
    lines = clarity.shown(spec)
    assert lines.index("[phone showing southgate-after website]") > lines.index("[phone showing southgate-before website]")
    # an inlined screen (after render.load_spec) keeps its name
    spec["data"]["phone"] = {"screen": {"business": "X", "blocks": []}, "name": "southgate-before"}
    assert "[phone showing southgate-before website]" in clarity.shown(spec)


def test_pack_ignores_a_phone_the_scene_cannot_show():
    spec = kinetic(scene="lock", phone={"screen": "southgate-before"}, lock={"date": "Friday 15 January"})
    spec["data"]["beats"][0].update(time="9:48", notes=[{"app": "Bookings", "title": "New direct booking", "body": "3 nights · $540", "ago": "now"}])
    lines = clarity.shown(spec)
    assert not any("southgate" in t for t in lines)
    assert "[phone lock screen] · Friday 15 January" in lines and "[notification] New direct booking: 3 nights · $540" in lines and "now" not in lines


def test_pack_flash_and_audience_first():
    spec = load("2026-12-28-flash-motel-price.json")
    spec["data"]["audience"] = "Motel owners:"
    spec["data"]["phone"] = {"screen": "reedmoor-before", "side": "left"}
    lines = clarity.shown(spec)
    assert lines[:3] == ["MOTEL OWNERS:", "[phone showing reedmoor-before website]", "We opened 15 motel websites"]
    assert "13" in lines and "[bar filled to 87 in 100]" in lines and "7" not in lines and "87" not in lines
    assert clarity.spoken(spec) == ["Thirteen of the fifteen motel websites we opened showed no room price at all."]


def test_pack_race_story_and_carousels_say_where_the_pictures_are():
    race = load("2026-12-29-race-new-years-phone.json")
    race["data"].pop("audience", None)  # the queued spec names its reader now; this line checks the picture note
    race = clarity.shown(race)
    assert race[0].startswith("[two phones side by side: gullhaven-before website") and "[a running clock, starting 21:02]" in race
    walk = load("2026-12-28-walk-motel-taps.json")
    walk["data"]["audience"] = "Motel owners"
    w = clarity.shown(walk)
    assert w[0] == "MOTEL OWNERS:" and "[a tap counter above each phone]" in w
    story = clarity.shown(load("2026-12-26-reedmoor-motor-inn-story.json"))
    assert "[phone showing reedmoor-before website, later reedmoor-after website]" in story[:2]  # after the reader label, if set
    car = load("2026-12-27-gullhaven-apartments.json")
    car["data"]["audience"] = "Apartment owners"
    c = clarity.shown(car)
    assert c[:2] == ["Slide 1:", "APARTMENT OWNERS:"] and c.count("Slide 6:") == 1 and any("gullhaven-before website" in t for t in c)
    stat = load("2026-12-22-how-to-load-faster.json")
    stat["data"]["audience"] = "Tradies"
    stat["data"]["coverKicker"] = "How to, in plain English"  # the queued spec's kicker is reworded now; this line checks the order
    st = clarity.shown(stat)
    assert st[:3] == ["Slide 1:", "TRADIES:", "HOW TO, IN PLAIN ENGLISH"]


def test_pack_cli_prints_the_key_on_stderr(capsys):
    assert clarity.main([str(QUEUE[0]), str(QUEUE[1])]) == 0
    out = capsys.readouterr()
    assert out.out.count("## Post ") == 2 and QUEUE[0].name not in out.out
    assert out.err.splitlines() == [f"1\t{QUEUE[0].name}", f"2\t{QUEUE[1].name}"]


# ---- the kit (needs Chrome; skipped where there is none) ----
@pytest.fixture(scope="module")
def page():
    pw = pytest.importorskip("playwright.sync_api")
    try:
        p = pw.sync_playwright().start()
        browser = p.chromium.launch(**render.chrome_kwargs())
    except Exception as e:  # no browser on this machine
        pytest.skip(f"no Chrome: {e}")
    pg = browser.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
    pg.goto(render.KIT.as_uri())
    yield pg
    browser.close()
    p.stop()


def prep(page, spec, tmp_path):
    f = tmp_path / "spec.json"
    f.write_text(json.dumps(spec))
    spec = render.load_spec(f)
    d = spec["data"]
    if spec["format"] == "scene-video" and d.get("scene") == "flash":
        d["beats"] = [{"text": d["flash"]["hook"], "vo": d.get("vo") or ""}]
    meta = page.evaluate("(s) => window.prepareVideo(s)", spec)
    return meta, [c for c in meta["checks"] if c["level"] == "error"]


BOX = """(sel) => { const e = document.querySelector(sel); if (!e) return null; const r = e.getBoundingClientRect();
          return {l: r.left, t: r.top, r: r.right, b: r.bottom, o: +getComputedStyle(e).opacity, text: e.textContent}; }"""


@pytest.mark.parametrize("name,aud", [
    ("2026-12-29-kinetic-plumber-number.json", "Plumbers"), ("2026-12-31-chat-sparky-closed.json", "Sparkies"),
    ("2026-12-29-receipt-holiday-week.json", "Caravan park owners"), ("2026-12-30-lock-kept-129.json", "Park owners"),
    ("2026-12-28-flash-motel-price.json", "Motel owners"), ("2026-12-29-race-new-years-phone.json", "Motel owners"),
    ("2026-12-28-walk-motel-taps.json", "Motel owners"), ("2026-12-26-reedmoor-motor-inn-story.json", "Motel owners")])
def test_audience_chip_is_on_frame_0_inside_the_safe_frame(page, tmp_path, name, aud):
    spec = load(name)
    spec["data"]["audience"] = aud
    meta, errors = prep(page, spec, tmp_path)
    assert not errors, errors
    for t in (0, meta["duration"] / 2):
        page.evaluate("(t) => window.frame(t)", t)
        b = page.evaluate(BOX, "[data-aud]")
        assert b and b["text"] == aud + ":" and b["o"] == 1
        assert b["l"] >= 36 and b["r"] <= 990 and 240 <= b["t"] and b["b"] <= 460, b


def test_no_audience_means_no_chip(page, tmp_path):
    for name in ("2026-12-29-kinetic-plumber-number.json", "2026-12-28-flash-motel-price.json", "2026-12-29-race-new-years-phone.json"):
        spec = load(name)
        for b in [spec["data"]] + [b for b in spec["data"].get("beats") or []]:  # the queued specs set both now
            b.pop("audience", None), b.pop("phone", None)
        prep(page, spec, tmp_path)
        assert page.evaluate(BOX, "[data-aud]") is None and page.evaluate(BOX, "#sph") is None


@pytest.mark.parametrize("side", ["right", "left", "center", "below"])
def test_kinetic_phone_keeps_words_off_the_phone(page, tmp_path, side):
    spec = load("2026-12-29-kinetic-plumber-number.json")
    spec["data"].update(audience="Plumbers", phone={"screen": "southgate-before", "side": side, "focus": "quote-form"})
    meta, errors = prep(page, spec, tmp_path)
    assert not errors, errors
    page.evaluate("(t) => window.frame(t)", 0)
    ph = page.evaluate(BOX, "#sph .bezel")
    words = page.evaluate("""() => [...document.querySelectorAll('#z .kin[data-b="0"] .ln span')].map(e => { const r = e.getBoundingClientRect(); return {l: r.left, t: r.top, r: r.right, b: r.bottom}; })""")
    assert ph and words
    for w in words:
        assert w["l"] >= 80 and w["r"] <= 1000 and w["b"] <= 1536
        assert w["r"] <= ph["l"] + 4 or w["l"] >= ph["r"] - 4 or w["b"] <= ph["t"] + 4, (side, w, ph)


def test_kinetic_beat_can_cut_to_another_screen(page, tmp_path):
    spec = load("2026-12-29-kinetic-plumber-number.json")
    spec["data"]["phone"] = {"screen": "southgate-before"}
    spec["data"]["beats"][3]["phone"] = {"screen": "southgate-after", "focus": "call"}
    meta, errors = prep(page, spec, tmp_path)
    assert not errors, errors
    shown = lambda: page.evaluate("""() => [...document.querySelectorAll('#sph .spl')].map(e => +e.style.opacity)""")
    page.evaluate("(t) => window.frame(t)", 0.1)
    assert shown() == [1, 0]
    page.evaluate("(t) => window.frame(t)", meta["starts"][3] + 0.6)
    assert shown() == [0, 1]


def test_unknown_focus_block_is_an_error(page, tmp_path):
    spec = load("2026-12-29-kinetic-plumber-number.json")
    spec["data"]["phone"] = {"screen": "southgate-before", "focus": "no-such-block"}
    _, errors = prep(page, spec, tmp_path)
    assert any('no block "no-such-block"' in e["msg"] for e in errors)


@pytest.mark.parametrize("side", ["right", "left"])
def test_flash_phone_stays_in_the_safe_box_and_clear_of_the_text(page, tmp_path, side):
    spec = load("2026-12-28-flash-motel-price.json")
    spec["data"].update(audience="Motel owners", phone={"screen": "reedmoor-before", "side": side})
    meta, errors = prep(page, spec, tmp_path)
    assert not errors, errors
    ph = page.evaluate(BOX, "#sph .bezel")
    assert 80 <= ph["l"] and ph["r"] <= 1000 and 260 <= ph["t"] and ph["b"] <= 1536


def test_receipt_phone_sits_above_the_paper(page, tmp_path):
    spec = load("2026-12-29-receipt-holiday-week.json")
    spec["data"].update(audience="Caravan park owners", phone={"screen": "kelpwater-before"})
    meta, errors = prep(page, spec, tmp_path)
    assert not errors, errors
    ph, rc, cap = page.evaluate(BOX, "#sph .bezel"), page.evaluate(BOX, "#z .rc"), page.evaluate(BOX, "#z .cap")
    assert cap["b"] <= ph["t"] + 12 and ph["t"] < rc["t"] and rc["b"] <= 1541


def test_lock_and_chat_warn_that_the_phone_is_ignored(page, tmp_path):
    spec = load("2026-12-30-lock-kept-129.json")
    spec["data"]["phone"] = {"screen": "kelpwater-after"}
    meta, errors = prep(page, spec, tmp_path)
    assert not errors and any("data.phone is ignored in the lock scene" in c["msg"] for c in meta["checks"])
    assert page.evaluate(BOX, "#sph") is None


@pytest.mark.parametrize("name,aud", [("2026-12-27-gullhaven-apartments.json", "Apartment owners"), ("2026-12-14-brindlow-bathrooms.json", "Renovators"),
                                      ("2026-12-22-how-to-load-faster.json", "Tradies"), ("2026-12-17-ten-seconds.json", "Motel owners")])
def test_carousel_cover_carries_the_chip_and_only_the_cover(page, tmp_path, name, aud):
    spec = load(name)
    spec["data"]["audience"] = aud
    f = tmp_path / "c.json"
    f.write_text(json.dumps(spec))
    spec = render.load_spec(f)
    page.set_viewport_size({"width": 1080, "height": 1350})
    try:
        checks = page.evaluate("([s, p]) => window.boot(s, p)", [spec, {"slide": 1}])
        assert not [c for c in checks if c["level"] == "error"], checks
        chip, h1 = page.evaluate(BOX, "[data-aud]"), page.evaluate(BOX, ".slide h1")
        assert chip["text"] == aud + ":" and chip["b"] <= h1["t"] and chip["l"] >= 86 and chip["r"] <= 994
        page.evaluate("([s, p]) => window.boot(s, p)", [spec, {"slide": 2}])
        assert page.evaluate(BOX, "[data-aud]") is None
    finally:
        page.set_viewport_size({"width": 1080, "height": 1920})
