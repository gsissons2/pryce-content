"""Top of funnel posts: save and follow endings for videos and lists, label overrides, and the two broad examples."""
import copy
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))

import clarity  # noqa: E402
import factcheck  # noqa: E402
import prepost  # noqa: E402
import render  # noqa: E402

EX = ROOT / "queue" / "examples"
TOF = [EX / "tof-list-small-business-website.json", EX / "tof-kinetic-website-looks-old.json"]
SAVE = {"mode": "save", "headline": "Save this.", "sub": "Check your own website tonight."}


def load(name):
    return json.loads((EX / name).read_text())


def rules(spec):
    return {f["rule"] for f in prepost.run(spec)["fixes"]}


def vo_words(spec):
    return sum(len(clarity.TAG.sub(" ", b["vo"]).split()) for b in spec["data"]["beats"])


# ---- the two examples ----
@pytest.mark.parametrize("path", TOF, ids=lambda p: p.stem)
def test_examples_are_top_of_funnel(path):
    text, spec = path.read_text(), json.loads(path.read_text())
    d = spec["data"]
    assert spec["funnel"] == "top" and spec["schedule"] == {} and spec["published"] == {} and spec["design"] == 2
    assert d["audience"] == "Business owners" and d["cta"]["mode"] == "save"
    # no pitch: no comment word, no audit or booking link, no price, nothing about us
    assert not re.search(r"\bcomment\b|audit|prycedigital|free review|link in bio|\$", json.dumps({"c": spec["captions"], "a": spec["alt"], "cta": d["cta"]}), re.I)
    assert "—" not in text and "Brunswick West" not in text
    assert not re.search(r"concept|fictional|not a client", text, re.I)
    assert not re.search(r"\b(optimi[sz]e|utili[sz]e|leverage|color|center)\b", text, re.I)
    hooks = spec["hooks"]
    assert len(hooks) == 5 and [h.get("picked") for h in hooks].count(True) == 1 and all(isinstance(h["score"], int) for h in hooks)
    assert factcheck.check(spec) == []
    r = prepost.run(spec)
    assert r["score"] >= 80 and not [f for f in r["fixes"] if f["pts"]], r["fixes"]
    shown = "\n".join(clarity.shown(spec))
    assert "BUSINESS OWNERS:" in shown and "Save this" in shown.replace("SAVE THIS", "Save this") and "COMMENT" not in shown.upper()


def test_examples_are_not_where_the_publisher_looks():
    assert not set(TOF) & set((ROOT / "queue").glob("*.json"))


def test_list_example_rules():
    spec = json.loads(TOF[0].read_text())
    d = spec["data"]
    items = [it for g in d["groups"] for it in g["items"]]
    assert int(re.match(r"(\d+) ", d["hook"]).group(1)) == len(items) == 20
    for it in items:
        assert 1 <= len(it["name"].split()) <= 5 and 3 <= len(it["why"].split()) <= 12, it
        assert not re.search(r"\d", it["name"] + it["why"]), it
    screens = {it["visual"]["screen"].split("-")[0] for it in items if "screen" in it.get("visual", {})} | {n.split("-")[0] for n in d["cover"]["screens"]}
    assert {"fernleaf", "corrabelle"} & screens and {"southgate", "coppervane", "tarrowby"} & screens and {"wattlecreek", "kelpwater"} & screens
    assert len(spec["alt"]) == len(d["groups"]) + 2


def test_video_example_rules():
    spec = json.loads(TOF[1].read_text())
    d = spec["data"]
    assert spec["format"] == "scene-video" and d["scene"] == "kinetic" and d["phone"]["screen"] == "fernleaf-before"
    assert 35 <= vo_words(spec) <= 50
    assert any((b.get("phone") or {}).get("screen") == "fernleaf-after" for b in d["beats"])
    assert spec["hooks"][0]["text"] == d["beats"][0]["text"].replace("*", "")


# ---- pre-post ----
def test_top_of_funnel_is_not_marked_down_for_having_no_comment_word():
    spec = load("scene-kinetic-welcome.json")
    spec["captions"] = {"instagram": "Business owners: three signs."}
    spec["data"]["cta"] = dict(SAVE)
    assert "cta.no_ask" in rules(spec)  # still asked of every other post
    spec["funnel"] = "top"
    assert "cta.no_ask" not in rules(spec)
    spec["funnel"] = "middle"
    assert "cta.no_ask" in rules(spec)


def test_a_list_that_ends_on_save_does_not_ask_for_audit():
    spec = load("list-tradie-website.json")
    spec["captions"] = {"instagram": "Tradies: 15 things."}
    spec["data"]["cta"] = {"mode": "save"}
    assert "cta.no_ask" in rules(spec)
    spec["funnel"] = "top"
    assert not {"cta.no_ask", "cta.dead_keyword"} & rules(spec)


# ---- the clarity pack matches the render ----
def test_pack_end_card_modes():
    assert clarity.comment_card({"cta": {"word": "DATES", "sub": "x"}}) == ["Want yours checked?", "COMMENT DATES", "x"]
    assert clarity.comment_card({}) == ["Want yours checked?", "COMMENT AUDIT"]
    assert clarity.comment_card({"cta": SAVE}) == ["Worth keeping", "SAVE THIS.", "Check your own website tonight."]
    assert clarity.comment_card({"cta": "save"}) == ["Worth keeping", "SAVE THIS."]
    assert clarity.comment_card({"cta": {"mode": "follow"}}) == ["More like this", "FOLLOW FOR MORE."]
    assert clarity.comment_card({"cta": {"headline": "Send this to a mate."}}) == ["Worth keeping", "SEND THIS TO A MATE."]


def test_pack_race_end_card_only_when_it_renders():
    spec = load("race-thistlewick.json")
    d = spec["data"]
    assert any(b.get("focus") == "end" for b in d["beats"])
    assert any(t.startswith("COMMENT ") for t in clarity.race_lines(d))
    d2 = copy.deepcopy(d)
    d2["beats"] = [b for b in d2["beats"] if b.get("focus") != "end"]
    lines = clarity.race_lines(d2)
    assert not any("COMMENT" in t or "Want yours checked?" in t for t in lines)
    d2["mode"], d2["counterLabel"] = "walk", "presses"
    assert "[a counter above each phone, counting presses]" in clarity.race_lines(d2)
    d2.pop("counterLabel")
    assert "[a tap counter above each phone]" in clarity.race_lines(d2)


def test_pack_statement_body_and_up_close_kicker():
    assert clarity.stat_slide({"type": "statement", "kicker": "Why", "title": "T", "body": "The body line."}) == ["WHY", "T", "The body line."]
    spec = load("fernleaf-cafe.json")
    spec["data"]["closeup"] = {"before": 0, "after": 0, "kicker": "Look closer"}
    s2 = clarity.redesign_slides(spec["data"], True)[1]
    assert s2[0] == "LOOK CLOSER"
    spec["data"]["closeup"].pop("kicker")
    assert clarity.redesign_slides(spec["data"], True)[1][0] == "UP CLOSE"


def test_pack_list_last_slide_in_save_mode_has_no_link_box():
    d = load("list-tradie-website.json")["data"]
    d["cta"] = {"mode": "save", "sub": "Follow for more."}
    last = clarity.list_slides(d)[-1]
    assert last[:3] == ["WORTH KEEPING", "Save this.", "Follow for more."] and not any("AUDIT" in t.upper() for t in last)


# ---- the browser ----
@pytest.fixture(scope="module")
def browser():
    pw = pytest.importorskip("playwright.sync_api")
    try:
        p = pw.sync_playwright().start()
        b = p.chromium.launch(**render.chrome_kwargs())
    except Exception as e:  # no browser on this machine
        pytest.skip(f"no Chrome: {e}")
    yield b
    b.close()
    p.stop()


def video(browser, spec, tmp_path):
    f = tmp_path / "v.json"
    f.write_text(json.dumps(spec))
    pg = browser.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
    pg.goto(render.KIT.as_uri())
    meta = pg.evaluate("(s) => window.prepareVideo(s)", render.load_spec(f))
    return pg, meta


def slide(browser, spec, tmp_path, n):
    f = tmp_path / "c.json"
    f.write_text(json.dumps(spec))
    pg = browser.new_page(viewport={"width": render.SLIDE_W, "height": render.SLIDE_H}, device_scale_factor=1)
    pg.goto(render.KIT.as_uri())
    checks = pg.evaluate("([s, p]) => window.boot(s, p)", [render.load_spec(f), {"slide": n}])
    return pg, checks


def errors(checks):
    return [c["msg"] for c in checks if c["level"] == "error"]


def test_scene_end_card_default_and_save(browser, tmp_path):
    spec = load("scene-kinetic-welcome.json")
    pg, meta = video(browser, spec, tmp_path)
    assert pg.inner_text("#endc .pill .w").upper() == "COMMENT AUDIT" and not pg.eval_on_selector("#endc", "e => e.classList.contains('free')")
    pg.close()
    spec["data"]["cta"] = dict(SAVE)
    pg, meta = video(browser, spec, tmp_path)
    assert not errors(meta["checks"])
    assert pg.inner_text("#endc .pill .w").upper() == "SAVE THIS." and "comment" not in pg.inner_text("#endc").lower()
    assert pg.inner_text("#endc .pill .mono") == "Worth keeping" and pg.inner_text("#endc .sub") == SAVE["sub"]
    pg.evaluate("(t) => window.frame(t)", meta["duration"] - 0.05)
    assert float(pg.eval_on_selector("#endc", "e => getComputedStyle(e).opacity")) > 0.9
    pg.close()
    # a long free line wraps inside the safe width instead of running off the frame
    spec["data"]["cta"] = {"mode": "save", "headline": "Save this and check your own website tonight."}
    pg, meta = video(browser, spec, tmp_path)
    assert not errors(meta["checks"]) and pg.eval_on_selector("#endc .pill", "e => e.offsetWidth") <= 888
    pg.close()


def test_race_end_card_save_and_counter_label(browser, tmp_path):
    spec = load("walk-thistlewick.json")
    pg, meta = video(browser, spec, tmp_path)
    assert pg.inner_text("#tcL span") == "taps" and pg.inner_text("#endc .pill .w").upper().startswith("COMMENT ")
    pg.close()
    spec["data"]["counterLabel"], spec["data"]["cta"] = "presses", dict(SAVE)
    pg, meta = video(browser, spec, tmp_path)
    assert not errors(meta["checks"])
    assert pg.inner_text("#tcL span") == pg.inner_text("#tcR span") == "presses"
    assert pg.inner_text("#endc .pill .w").upper() == "SAVE THIS." and "comment" not in pg.inner_text("#endc").lower()
    pg.close()


def test_story_cover_pill_and_up_close_kicker(browser, tmp_path):
    spec = load("tidewhistle-story.json")
    pg, _ = video(browser, spec, tmp_path)
    assert pg.text_content("#vcover .vpill") == "Website redesign"
    pg.close()
    spec["data"].setdefault("cover", {})["pill"] = "Same website, fixed"
    pg, _ = video(browser, spec, tmp_path)
    assert pg.text_content("#vcover .vpill") == "Same website, fixed"
    pg.close()
    car = next(json.loads(p.read_text()) for p in sorted((ROOT / "queue").glob("*.json"))
               if json.loads(p.read_text())["format"] == "redesign-carousel" and json.loads(p.read_text())["data"].get("closeup"))
    pg, _ = slide(browser, car, tmp_path, 2)
    assert pg.text_content(".close .kick") == "Up close"
    pg.close()
    car["data"]["closeup"]["kicker"] = "Look closer"
    pg, checks = slide(browser, car, tmp_path, 2)
    assert pg.text_content(".close .kick") == "Look closer" and not errors(checks)
    pg.close()


def test_list_last_slide_save_mode(browser, tmp_path):
    spec = json.loads(TOF[0].read_text())
    n = len(spec["data"]["groups"]) + 2
    for k in range(1, n + 1):
        pg, checks = slide(browser, spec, tmp_path, k)
        assert not errors(checks), (k, errors(checks))
        if k == n:
            assert pg.query_selector(".cta .card") is None and "comment" not in pg.inner_text(".slide").lower()
            assert "Save this." in pg.inner_text(".cta h2")
        pg.close()
    old = load("list-tradie-website.json")
    pg, _ = slide(browser, old, tmp_path, len(old["data"]["groups"]) + 2)
    assert "prycedigital.com/audit" in pg.inner_text(".cta .card").lower()
    pg.close()


def test_video_example_is_clean_and_shows_the_site_then_the_fix(browser, tmp_path):
    spec = json.loads(TOF[1].read_text())
    pg, meta = video(browser, spec, tmp_path)
    assert not [c for c in meta["checks"] if c["level"] in ("error", "warn")], meta["checks"]
    assert 10 <= meta["duration"] <= 20.5
    assert pg.inner_text("#audw").strip().upper() == "BUSINESS OWNERS:"
    assert pg.eval_on_selector_all("#sph .spl", "els => els.length") == 2
    pg.close()
