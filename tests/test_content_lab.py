"""Content Lab (Graham, 22 Dec 2026): funnel mix 80/15/5, true top-of-funnel check, idea bank, daily breakouts scan."""
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT))

import ideas  # noqa: E402
import mix  # noqa: E402
from publish import swipe  # noqa: E402


def spec(i, funnel="top", day=None, said="Squint at your website tonight.", caption="Save this."):
    day = day or (date.today() + timedelta(days=7 - date.today().weekday()))  # next Monday
    return {"id": f"s{i}", "format": "scene-video", "funnel": funnel,
            "schedule": {"instagram": f"{day.isoformat()}T07:30:00+11:00"},
            "captions": {"instagram": caption}, "data": {"scene": "kinetic", "beats": [{"vo": said, "text": said}]}}


def test_week_off_the_mix_is_flagged_and_on_the_mix_is_not():
    good = [spec(i) for i in range(16)] + [spec(16, "middle"), spec(17, "middle"), spec(18, "middle"), spec(19, "bottom")]
    assert not [m for m in mix.funnel_problems(good) if "funnel mix" in m[2]]
    bad = [spec(i) for i in range(10)] + [spec(10 + i, "middle") for i in range(8)] + [spec(18, "bottom"), spec(19, "bottom")]
    msgs = [m[2] for m in mix.funnel_problems(bad)]
    assert any("funnel mix is 10 top / 8 middle / 2 bottom of 20" in m and "16 / 3 / 1" in m for m in msgs)


def test_top_post_with_commission_sum_reads_middle():
    s = spec(1, said="Booking.com kept $60 of this $400 weekend.")
    why = mix.not_top_reasons(s)
    assert any("money sum" in w for w in why) and any("commission" in w for w in why)
    assert mix.not_top_reasons(spec(2, caption="Follow Pryce Digital for one website fix a day.")) == []


def test_mock_up_price_is_not_a_money_sum():
    s = spec(3)
    s["data"]["receipt"] = {"title": "Queen room", "sub": "$278"}
    assert mix.not_top_reasons(s) == []


def test_missing_funnel_and_past_weeks():
    s = spec(1)
    del s["funnel"]
    assert any('has no "funnel"' in m[2] for m in mix.funnel_problems([s]))
    old = spec(2, said="$60 commission", day=date.today() - timedelta(days=30))
    assert mix.funnel_problems([old]) == []


def test_bank_seed_is_valid_and_mostly_top():
    bank = ideas.load()
    assert ideas.check(bank) == []
    live = [i for i in bank["ideas"] if i["status"] not in ("breakout", "dropped")]
    assert sum(i["funnel"] == "top" for i in live) / len(live) >= 0.75


def test_plan_follows_the_mix_and_spreads_pillars():
    picked = ideas.plan(ideas.load(), 20)
    assert [len(picked[lv]) for lv in ("top", "middle", "bottom")] == [16, 3, 1]
    pillars = [i["pillar"] for i in picked["top"]]
    assert max(pillars.count(p) for p in set(pillars)) <= 4


def test_breakouts_become_ideas_once_and_sync_marks_use():
    bank = {"pillars": {"tonight": "x"}, "ideas": [{"id": "idea-001", "title": "t", "funnel": "top", "pillar": "tonight",
            "bigQuestion": "q", "hooks": ["a", "b", "c"], "status": "new", "specs": [], "source": {}}]}
    rows = [{"account": "a", "url": "https://i/1", "ratio": 9.0, "hook": "Big one"}, {"account": "b", "url": "https://i/2", "ratio": 4.0, "hook": ""}]
    added = ideas.from_breakouts(bank, rows, "2026-12-22", threshold=0)  # relevance filter: tests/test_relevance.py
    assert [i["id"] for i in added] == ["idea-002", "idea-003"] and added[0]["status"] == "breakout"
    assert ideas.from_breakouts(bank, rows, threshold=0) == [] and ideas.check(bank) == []
    s = {"id": "p1", "idea": "idea-001", "funnel": "top", "schedule": {"instagram": "x"}, "published": {}}
    ideas.sync(bank, [s])
    assert bank["ideas"][0]["status"] == "scheduled" and bank["ideas"][0]["specs"] == ["p1"]
    s["published"] = {"instagram": {"id": "1"}}
    ideas.sync(bank, [s])
    assert bank["ideas"][0]["status"] == "posted"


def test_scan_takes_stale_accounts_first_then_candidates():
    now = datetime(2026, 12, 22, 5, tzinfo=timezone.utc)
    st = {"active": {"fresh": {"lastScan": (now - timedelta(hours=2)).isoformat()},
                     "stale": {"lastScan": (now - timedelta(hours=30)).isoformat()}, "never": {}},
          "candidates": ["c1", "c2", "c3"], "dropped": {}, "niche": {}}
    cfg = {"rescanHours": 20, "scanPerRun": 5, "tryPerRun": 2, "maxActive": 1000}
    assert swipe.due(st, cfg, now) == ["never", "stale", "c1", "c2"]


def test_breakouts_file_keeps_first_seen(tmp_path):
    path = tmp_path / "b.json"
    now = datetime(2026, 12, 22, 5, tzinfo=timezone.utc)
    row = {"account": "a", "url": "https://i/1", "ratio": 5.0, "at": "2026-12-20", "hook": "h"}
    assert len(swipe.keep_breakouts([row], now, path)) == 1
    later = now + timedelta(hours=3)
    assert swipe.keep_breakouts([dict(row, ratio=8.0)], later, path) == []
    saved = json.loads(path.read_text())["rows"][0]
    assert saved["ratio"] == 8.0 and saved["firstSeen"] == "2026-12-22T05:00Z"


def test_usage_header_is_read():
    h = {"x-app-usage": json.dumps({"call_count": 12, "total_time": 80}),
         "x-business-use-case-usage": json.dumps({"1": [{"call_count": 30, "type": "instagram"}]})}
    assert swipe.usage_of(h) == 80
    assert swipe.usage_of({}) == 0


def test_retry_pass_moves_invalid_ids_back_once(tmp_path, monkeypatch):
    state = tmp_path / "s.json"
    state.write_text(json.dumps({"active": {}, "candidates": [], "dropped": {"a": "x: tried, HTTP 400 Invalid user id", "b": "x: tried, fewer than 4 Reels"}}))
    monkeypatch.setattr(swipe, "STATE", state)
    st = swipe.load_state({"accounts": [], "broadAccounts": [], "block": []})
    assert st["candidates"] == ["a"] and "b" in st["dropped"] and st["retried"] == ["a"]
    st["candidates"].remove("a")
    st["dropped"]["a"] = "y: tried, HTTP 400 Invalid user id"
    state.write_text(json.dumps(st))
    st = swipe.load_state({"accounts": [], "broadAccounts": [], "block": []})
    assert "a" in st["dropped"] and "a" not in st["candidates"]
