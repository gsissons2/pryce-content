"""list-carousel: "25 things to fix on your motel website" (engine/kit/list.js, docs/FORMATS.md)."""
import copy
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT))

import clarity  # noqa: E402
import factcheck  # noqa: E402
import grid  # noqa: E402
import mix  # noqa: E402
import prepost  # noqa: E402
import render  # noqa: E402
from publish.common import Assets, kind_of  # noqa: E402

EXAMPLES = [ROOT / "queue" / "examples" / "list-motel-website.json", ROOT / "queue" / "examples" / "list-tradie-website.json"]


def example(k=0):
    return json.loads(EXAMPLES[k].read_text())


def items_of(spec):
    return [it for g in spec["data"]["groups"] for it in g["items"]]


# ---- the two examples keep the writer's rules ----
@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.stem)
def test_examples_follow_the_list_rules(path):
    text, spec = path.read_text(), json.loads(path.read_text())
    d, items = spec["data"], items_of(spec)
    assert spec["format"] == "list-carousel" and spec["design"] == 2 and spec["schedule"] == {} and spec["published"] == {}
    assert int(re.match(r"(\d+) ", d["hook"]).group(1)) == len(items)  # the count in the title is the count shown
    assert d["audience"] and len(d["cover"]["screens"]) >= 4
    assert all(3 <= len(g["items"]) <= 6 for g in d["groups"]) and len(d["groups"]) + 2 <= 10
    for it in items:
        assert 1 <= len(it["name"].split()) <= 5, it["name"]
        assert 3 <= len(it["why"].split()) <= 12, it["why"]
        assert not re.search(r"\d", it["name"] + it["why"]), it  # advice, no statistics
    pictured = [g for g in d["groups"] if any("screen" in (it.get("visual") or {}) for it in g["items"])]
    assert len(pictured) * 2 >= len(d["groups"])
    assert "—" not in text and "Brunswick West" not in text
    assert not re.search(r"concept|fictional|not a client", text, re.I)
    assert not re.search(r"\b(optimi[sz]e|utili[sz]e|leverage|color|center)\b", text, re.I)
    assert len(spec["alt"]) == len(d["groups"]) + 2
    cap = spec["captions"]["instagram"]
    assert "prycedigital.com/audit" in cap and set(prepost.COMMENT_WORD.findall(cap)) <= prepost.live_keywords()
    assert factcheck.check(spec) == []
    r = prepost.run(spec)
    assert r["score"] >= 80 and not [f for f in r["fixes"] if f["pts"]], r["fixes"]


def test_examples_are_not_where_the_publisher_looks():
    """publish/run.py reads queue/*.json only, so queue/examples/ is never posted."""
    assert all(p.parent.name == "examples" for p in EXAMPLES)
    assert not set(EXAMPLES) & set((ROOT / "queue").glob("*.json"))
    assert 'glob("*.json")' in (ROOT / "publish" / "run.py").read_text()


# ---- loader, publishers, grid, mix ----
def test_load_spec_gathers_every_screen_the_list_names():
    spec = render.load_spec(EXAMPLES[0])
    d = spec["data"]
    assert render.slide_count(spec) == len(d["groups"]) + 2 == 7
    names = render.list_screens(d)
    assert names[0] == "wattlecreek-after" and "kelpwater-before" in names and len(names) == len(set(names))
    assert set(d["screens"]) == set(names) and all(sc["blocks"] for sc in d["screens"].values())
    assert d["cover"]["screens"][0] == "wattlecreek-after"  # the names stay names


def test_list_screens_takes_paths_and_skips_icons():
    d = {"cover": {"screens": ["screens/southgate-after.json"]},
         "groups": [{"items": [{"visual": {"icon": "phone"}}, {"visual": {"screen": "southgate-after", "focus": "call"}}, {}]}]}
    assert render.list_screens(d) == ["southgate-after"]


def test_it_publishes_as_a_carousel_of_images(tmp_path):
    spec = example()
    assert spec["format"] in render.CAROUSELS and kind_of(spec) == "carousel"
    for n in range(1, 8):
        (tmp_path / f"slide-{n:02d}.jpg").write_bytes(b"x")
    a = Assets.from_dir(spec, tmp_path)
    assert a.kind == "carousel" and len(a.slides) == 7 and a.public_files() == a.slides


def test_grid_and_mix_know_the_format():
    spec = example(1)
    assert grid.cover_style(spec) == ("list", "amber")
    assert grid.cover_style(example(0)) == ("list", "ink")
    assert mix.family(spec) is None  # a carousel: no video style family
    assert mix.script(spec).startswith("15 things your website needs")


# ---- pre-post ----
def rules(spec):
    return {f["rule"] for f in prepost.run(spec)["fixes"] if f["pts"]}


def test_prepost_count_must_match_the_items_shown():
    spec = example()
    spec["data"]["groups"][0]["items"].pop()
    assert "list.count_mismatch" in rules(spec)
    spec["data"]["hook"] = "Things to fix on your motel website"
    assert "list.no_count" in rules(spec)


def test_prepost_long_items_statistics_and_missing_pictures():
    spec = example()
    spec["data"]["groups"][0]["items"][0]["name"] = "Show a nightly price right at the top"
    spec["data"]["groups"][1]["items"][0]["why"] = "70% of guests leave when there is no price."
    assert {"list.item_long", "list.stat_in_item"} <= rules(spec)
    bare = example()
    for it in items_of(bare):
        it.pop("visual", None)
    assert "visual.list_few" in rules(bare)
    bare["data"]["cover"]["screens"] = []
    assert "visual.list_cover" in rules(bare)


def test_prepost_ten_slides_at_most():
    spec = example()
    g = spec["data"]["groups"]
    spec["data"]["groups"] = (g + copy.deepcopy(g))[:9]
    assert "list.too_many_slides" in rules(spec)
    spec["data"]["groups"] = spec["data"]["groups"][:8]
    assert "list.too_many_slides" not in rules(spec)


def test_prepost_comment_word_must_be_live():
    spec = example()
    spec["data"]["cta"]["headline"] = "Comment CHECKLIST."
    assert "cta.dead_keyword" in rules(spec)
    spec["data"].pop("cta")  # the built-in last slide asks for AUDIT
    spec["captions"] = {"instagram": "Motel owners: 25 things. prycedigital.com/audit"}
    assert not {"cta.dead_keyword", "cta.no_ask"} & rules(spec)


# ---- clarity pack ----
def test_pack_is_the_words_on_screen_plus_picture_notes():
    spec = example()
    lines = clarity.shown(spec)
    assert lines[:5] == ["Slide 1:", "MOTEL OWNERS:", "25", "THINGS TO FIX ON YOUR MOTEL WEBSITE",
                         "[a wall of small phones showing wattlecreek-after, reedmoor-after, kelpwater-after, pennycress-after, gullhaven-after, "
                         "tidewhistle-after, thistlewick-after, tanglefern-after, sallowmere-after websites]"]
    assert lines.count("Slide 7:") == 1 and "Slide 8:" not in lines
    assert "1 TO 5 of 25" in lines and "21 TO 25 of 25" in lines
    assert "01 Show a price: Put a nightly rate on the first screen, before any scrolling. [small picture: part of the wattlecreek-after website]" in lines
    assert "21 A number you can tap: On a phone, tapping it should start the call. [small icon]" in lines
    assert lines[-5:] == ["WANT YOURS CHECKED?", "Comment AUDIT.", "I’ll send you a link for a free homepage review. Plain English, no obligation.",
                          "OR GO STRAIGHT TO · PRYCEDIGITAL.COM/AUDIT", "Save this. Check yours tonight."]
    joined = "\n".join(lines)
    for leak in ("focus", '"at"', "photo-header", "visual", "example-list", ".json"):
        assert leak not in joined, leak
    pack = clarity.pack(spec, 1)
    assert "Swipe-through picture post" in pack and "Motel owners: 25 things to fix" in pack


def test_pack_uses_the_built_in_last_slide_when_cta_is_left_out():
    spec = example()
    spec["data"].pop("cta")
    assert "Comment AUDIT." in clarity.shown(spec) and "OR GO STRAIGHT TO · PRYCEDIGITAL.COM/AUDIT" in clarity.shown(spec)


# ---- the browser: layout ----
@pytest.fixture(scope="module")
def page():
    pw = pytest.importorskip("playwright.sync_api")
    try:
        p = pw.sync_playwright().start()
        browser = p.chromium.launch(**render.chrome_kwargs())
    except Exception as e:  # no browser on this machine
        pytest.skip(f"no Chrome: {e}")
    pg = browser.new_page(viewport={"width": render.SLIDE_W, "height": render.SLIDE_H}, device_scale_factor=1)
    pg.goto(render.KIT.as_uri())
    yield pg
    browser.close()
    p.stop()


def boot(page, spec, tmp_path, slide):
    f = tmp_path / "l.json"
    f.write_text(json.dumps(spec))
    return page.evaluate("([s, p]) => window.boot(s, p)", [render.load_spec(f), {"slide": slide}])


def errors(checks):
    return [c["msg"] for c in checks if c["level"] == "error"]


@pytest.mark.parametrize("k", [0, 1])
def test_every_slide_of_the_examples_is_clean(page, tmp_path, k):
    spec = example(k)
    for n in range(1, len(spec["data"]["groups"]) + 3):
        checks = boot(page, spec, tmp_path, n)
        assert not [c for c in checks if c["level"] in ("error", "warn")], (n, checks)


def test_cover_has_the_chip_the_count_pill_and_a_wall_of_websites(page, tmp_path):
    assert not errors(boot(page, example(), tmp_path, 1))
    got = page.evaluate("""() => { const q = s => document.querySelector(s), r = e => e.getBoundingClientRect();
        return {aud: q('[data-aud]').textContent, pill: q('.lpill').textContent, rest: q('.lrest').textContent,
                phones: document.querySelectorAll('.lwall .bezel .screen').length, swipe: q('.lsw').textContent,
                dots: document.querySelectorAll('.ldots i').length, textBottom: r(q('.lctop')).bottom, wallTop: r(q('.lwall .bezel')).top,
                pillL: r(q('.lpill')).left, restR: r(q('.lrest')).right}; }""")
    assert got["aud"] == "Motel owners:" and got["pill"] == "25" and got["rest"] == "things to fix on your motel website"
    assert got["phones"] == 12 and got["dots"] == 7 and got["swipe"].startswith("Swipe")
    assert got["pillL"] >= 86 and got["restR"] <= 994 and got["textBottom"] < 760


def test_item_slide_numbers_run_on_and_crops_show_their_block(page, tmp_path):
    assert not errors(boot(page, example(), tmp_path, 3))
    got = page.evaluate("""() => ({nums: [...document.querySelectorAll('.ln')].map(e => e.textContent), range: document.querySelector('.lrange').textContent,
        of: document.querySelector('.lof').textContent, on: [...document.querySelectorAll('.lbar i')].map(e => e.className),
        thumbs: [...document.querySelectorAll('.lthumb')].map(b => { const br = b.getBoundingClientRect(), f = b.dataset.focus,
            e = f && b.querySelector(`[data-block="${f}"]`), er = e && e.getBoundingClientRect();
            return {l: br.left, r: br.right, hit: !er || (er.left < br.right && er.right > br.left && er.top < br.bottom && er.bottom > br.top)}; })})""")
    assert got["nums"] == ["06", "07", "08", "09", "10"] and got["range"] == "6 to 10" and got["of"] == "of 25"
    assert got["on"] == ["done", "on", "", "", ""]
    assert len(got["thumbs"]) == 5 and all(t["hit"] and t["l"] >= 86 and t["r"] <= 994 for t in got["thumbs"])


def test_layout_errors(page, tmp_path):
    spec = example()
    spec["data"]["hook"] = "24 things to fix on your motel website"
    assert any("must equal the items shown" in m for m in errors(boot(page, spec, tmp_path, 1)))
    spec = example()
    spec["data"]["groups"][0]["items"][0]["why"] = "Put a nightly rate on the first screen where every single guest will see it straight away, long before they have to scroll or tap on anything."
    assert any("Too long" in m for m in errors(boot(page, spec, tmp_path, 2)))
    spec = example()
    spec["data"]["groups"][0]["items"][0]["name"] = "Show a nightly price right at the very top"
    assert any("Overflows sideways" in m or "Too long" in m for m in errors(boot(page, spec, tmp_path, 2)))
    spec = example()
    spec["data"]["groups"][0]["items"][0]["visual"] = {"screen": "wattlecreek-after", "focus": "nope"}
    assert any('no block "nope"' in m for m in errors(boot(page, spec, tmp_path, 2)))
    spec["data"]["groups"][0]["items"][0]["visual"] = {"icon": "unicorn"}
    assert any('unknown icon "unicorn"' in m for m in errors(boot(page, spec, tmp_path, 2)))
    spec["data"]["groups"][0]["items"][0]["visual"] = {"screen": "no-such-site", "focus": "x"}
    assert any('no screen "no-such-site"' in m for m in errors(boot(page, spec, tmp_path, 2)))
    spec = example()
    spec["data"]["groups"] = (spec["data"]["groups"] * 2)[:9]
    assert any("10 at most" in m for m in errors(boot(page, spec, tmp_path, 1)))
    spec = example()
    spec["data"]["groups"][0]["items"] = spec["data"]["groups"][0]["items"][:2]
    assert any("3 to 6 a slide" in m for m in errors(boot(page, spec, tmp_path, 1)))


def test_six_items_and_three_items_fit(page, tmp_path):
    spec = example()
    g = spec["data"]["groups"]
    six = {"title": "Six on one", "items": g[0]["items"] + g[1]["items"][:1]}
    three = {"title": "Three with room to breathe", "items": g[2]["items"][:3]}
    spec["data"]["groups"] = [six, three]
    spec["data"]["hook"] = "9 things to fix on your motel website"
    for n in (1, 2, 3, 4):
        assert not errors(boot(page, spec, tmp_path, n)), n
