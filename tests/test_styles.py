"""Video style families: rotation check, number flash fact-check and pre-post, hook variants in the review."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))

import factcheck  # noqa: E402
import mix  # noqa: E402
import prepost  # noqa: E402
from publish import review  # noqa: E402
from publish.common import kind_of  # noqa: E402


def vid(sid, day, hour="12:30", fmt="scene-video", scene="kinetic", vo=None, platforms=("instagram",)):
    data = {"beats": [{"text": "x", "vo": vo or f"Line for {sid}."}]}
    if fmt == "scene-video":
        data["scene"] = scene
    return {"id": sid, "format": fmt, "schedule": {p: f"2026-12-{day:02d}T{hour}:00+11:00" for p in platforms}, "data": data}


def test_family_names():
    assert mix.family(vid("a", 21, scene="chat")) == "scene-video:chat"
    assert mix.family(vid("a", 21, fmt="race-video")) == "race-video"
    assert mix.family({"format": "stat-carousel"}) is None


def test_clean_week_has_no_warnings():
    scenes = ["kinetic", "chat", "receipt", "lock", "flash", "kinetic", "chat"]
    specs = [vid(f"m{d}", 21 + d, "07:30", scene=scenes[d]) for d in range(7)]
    specs += [vid(f"l{d}", 21 + d, "12:30", fmt="race-video" if d % 2 else "story-video") for d in range(0, 7, 2)]
    assert mix.problems(specs) == []


def test_same_family_twice_in_a_day():
    out = mix.problems([vid("a", 21, "07:30"), vid("b", 21, "20:30"), vid("c", 21, "12:30", scene="chat")])
    assert len(out) == 1 and "scene-video:kinetic is used 2 times in one day" in out[0] and "a, b" in out[0]


def test_same_slot_two_days_running():
    out = mix.problems([vid("a", 21, "07:30", scene="lock"), vid("b", 22, "07:15", scene="lock"), vid("c", 23, "12:30", scene="lock")])
    assert len(out) == 1 and "morning slot two days running" in out[0]


def test_more_than_five_in_a_week():
    specs = [vid(f"k{d}", 21 + d, ["07:30", "12:30"][d % 2]) for d in range(6)]  # Mon 21 to Sat 26 Dec 2026
    out = mix.problems(specs)
    assert any("used 6 times, 5 at most" in m for m in out)
    assert not any("5 at most" in m for m in mix.problems(specs[:5]))
    # the week runs Monday to Sunday: five either side of a Sunday night is fine
    split = [vid(f"s{d}", 24 + d, ["07:30", "12:30"][d % 2]) for d in range(6)]
    assert not any("5 at most" in m for m in mix.problems(split))


def test_same_script_twice_on_one_platform():
    a = vid("a", 21, vo="[dry] Stop opening with Welcome to.", platforms=("instagram", "youtube"))
    b = vid("b", 25, scene="chat", vo="Stop opening with 'welcome to'", platforms=("instagram", "tiktok"))
    out = mix.problems([a, b])
    assert len(out) == 1 and "on instagram twice" in out[0]
    assert mix.problems([a, b], only={"zzz"}) == []
    assert mix.problems([a, b], only={"b"}) == out


def test_same_rendered_file_twice(tmp_path):
    a, b = vid("a", 21), vid("b", 25, scene="chat")
    for s in (a, b):
        (tmp_path / s["id"]).mkdir()
        (tmp_path / s["id"] / "video.mp4").write_bytes(b"same bytes")
    assert any("same rendered file" in m for m in mix.problems([a, b], tmp_path))


def flash_spec(**flash):
    f = {"hook": "Your website is probably this slow.", "value": "3 in 4", "qualifier": "Nearly", "share": 74.3,
         "line": "small-business sites took over 4 seconds to load on a phone.",
         "source": "Pryce Digital study, 12,621 Australian sites, 2026. Exact figure: 74.3%."}
    f.update(flash)
    return {"id": "f", "format": "scene-video", "sources": ["study"], "captions": {"instagram": "Comment AUDIT"},
            "data": {"scene": "flash", "flash": f, "vo": "Nearly three in four took over four seconds.", "secs": 7}}


def test_flash_numbers_are_fact_checked():
    assert factcheck.check(flash_spec()) == []
    bad = factcheck.check(flash_spec(value="9 in 10", line="87.6% of sites were slow."))
    assert any('"87.6"' in c["msg"] for c in bad) and all(c["level"] == "error" for c in bad)
    no_src = flash_spec()
    no_src["sources"] = []
    assert any("no sources" in c["msg"] for c in factcheck.check(no_src))
    # other scene videos are not stat posts
    assert factcheck.check({"format": "scene-video", "data": {"scene": "receipt", "beats": [{"text": "$987"}]}}) == []


def test_flash_prepost():
    good = prepost.run(flash_spec())
    assert good["score"] >= 90 and not good["hold"], good["fixes"]
    weak = prepost.run(flash_spec(hook="Loading times vary a great deal between different kinds of small business", source=""))
    rules = {f["rule"] for f in weak["fixes"]}
    assert {"hook.long", "hook.no_pull", "flash.no_source"} <= rules


def test_example_specs_are_videos_and_score_above_the_hold_line():
    for name in ("flash-four-seconds", "race-thistlewick", "scene-kinetic-welcome", "scene-chat-enquiry",
                 "scene-receipt-commission", "scene-lock-overnight", "walk-thistlewick"):
        path = ROOT / "queue" / "examples" / f"{name}.json"
        if not path.is_file():
            continue
        spec = json.loads(path.read_text())
        assert kind_of(spec) == "video", name
        assert prepost.run(spec)["score"] >= 60, name
        assert factcheck.check(spec) == [], name
        assert "—" not in path.read_text(), name


def row(sid, platform, views, variant_of=None, hook="h"):
    return {"id": sid, "platform": platform, "format": "scene-video", "variant": None, "hook": hook,
            "variantOf": variant_of, "m": {"views": views, "likes": 0}}


def test_review_groups_variants_and_names_the_winner():
    rows = [row("a", "instagram", 400, hook="Why $24 never reaches you"), row("a", "youtube", 200, hook="Why $24 never reaches you"),
            row("a2", "instagram", 2000, "a", hook="You pay 15% for your own guest"), row("z", "instagram", 50)]
    text = "\n".join(review.variant_section(rows))
    assert "Idea `a`" in text and "`a2` (variant" in text and "`a` (first edit" in text
    assert 'Winner: `a2`, "You pay 15% for your own guest"' in text
    assert "`z`" not in text
    assert "Hook variants" in review.report(rows, 7)


def test_review_variant_without_its_original():
    text = "\n".join(review.variant_section([row("b2", "tiktok", 10, "b")]))
    assert "posted before this window" in text and "Nothing to compare" in text
    assert review.variant_section([row("x", "tiktok", 10)]) == []


def test_hook_of():
    assert review.hook_of({"data": {"flash": {"hook": "F"}}}) == "F"
    assert review.hook_of({"data": {"beats": [{"text": "", "vo": "Spoken"}]}}) == "Spoken"
    assert review.hook_of({"data": {"hook": "H"}}) == "H"
