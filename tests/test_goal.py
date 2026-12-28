"""The impressions goal (publish/goal.py): the sums, the pace, the verdict, missing platforms, one snapshot a day."""
import json
from datetime import datetime, timezone

import pytest

from publish import goal, social_report as sr
from publish.http import FakeResponse, Http

CFG = {"target": 1000000, "start": "2026-12-20T00:00:00+11:00", "end": "2027-02-01T00:00:00+11:00"}
NOW = datetime(2026, 12, 27, 22, 0, tzinfo=timezone.utc)   # Mon 28 Dec, 9am Melbourne


class FakeHttp(Http):
    """Answers by post id: Instagram and Facebook insights and Zernio v2 metrics, with no network."""

    def __init__(self, views, status=None):
        super().__init__(dry_run=False)
        self.views, self.status, self.calls = views, status or {}, []

    def request(self, method, url, *, params=None, **kw):
        self.calls.append((url, dict(params or {})))
        for host, code in self.status.items():
            if host in url:
                return FakeResponse(code, {"error": "no"})
        if "zernio.com" in url:
            v = self.views.get(params["postId"])
            return FakeResponse(404, {}) if v is None else FakeResponse(200, {
                "data": [{"postId": (params or {}).get("postId"), "metrics": {"views": v, "likes": 1, "saves": None}}],
                "pagination": {"nextCursor": None, "hasMore": False}})
        post_id = url.split("/")[-2]
        v = self.views.get(post_id)
        if v is None or (isinstance(v, dict) and params["metric"] not in v):
            return FakeResponse(400, {"error": {"message": "unsupported"}})
        value = v[params["metric"]] if isinstance(v, dict) else v
        return FakeResponse(200, {"data": [{"name": params["metric"], "values": [{"value": value}]}]})


def post(sid, at, fmt="scene-video", hook="Why $24 of every $160 room never reaches you.", scene=None, **published):
    data = {"beats": [{"text": hook}]} if "video" in fmt else {"hook": hook}
    if scene:
        data["scene"] = scene
    return {"id": sid, "format": fmt, "data": data,
            "published": {p: {"id": i, "at": at, **({"platform_id": "v_inbox_url~1"} if i == "draft" else {})}
                          for p, i in published.items()}}


SPECS = [
    post("2026-12-19-before", "2026-12-19T08:00:00Z", instagram="ig-old"),                      # before the window
    post("2026-12-21-receipt", "2026-12-21T01:30:00Z", scene="receipt", instagram="ig-1", facebook="111", youtube="yt-1", tiktok="tt-1"),
    post("2026-12-22-cover", "2026-12-22T08:00:00Z", fmt="stat-carousel", hook="2 in 3 motel sites show no price.",
         instagram="ig-2", facebook="900_22", tiktok="draft"),
    post("2026-12-26-flash", "2026-12-26T01:30:00Z", scene="flash", hook="Four seconds.", instagram="ig-3", youtube="yt-3"),
]
VIEWS = {"ig-1": 4000, "ig-2": 900, "ig-3": 300, "ig-old": 99999,
         "111": {"fb_reels_total_plays": 250}, "900_22": {"post_impressions": 60},   # the newer names are refused
         "yt-1": 1200, "yt-3": 150, "tt-1": 700}


@pytest.fixture
def env(tmp_path, monkeypatch):
    for k in ("FB_USER_TOKEN", "IG_HOST"):
        monkeypatch.delenv(k, raising=False)
    for k in ("IG_ACCESS_TOKEN", "FB_PAGE_TOKEN", "ZERNIO_API_KEY"):
        monkeypatch.setenv(k, "test-" + k.lower())
    cfg = tmp_path / "goal.json"
    cfg.write_text(json.dumps(CFG))
    return {"config_path": cfg, "data_path": tmp_path / "goal-progress.json", "hand_path": tmp_path / "tiktok-views.json"}


def run(env, http=None, now=NOW, specs=SPECS, **kw):
    return goal.section(http or FakeHttp(VIEWS), specs, now, **env, **kw)


def test_cumulative_is_lifetime_views_of_posts_in_the_window(env):
    http = FakeHttp(VIEWS)
    text = "\n".join(run(env, http))
    # 4000+900+300 Instagram, 250+60 Facebook, 1200+150 YouTube, 700 TikTok. The 19 Dec post and the draft are out.
    assert "7,560 so far, 0.8%" in text
    assert "Instagram 5,200 from 3 posts" in text and "Facebook 310 from 2 posts" in text
    assert "TikTok 700 from 1 post;" in text and "YouTube 1,350 from 2 posts" in text
    assert not any("ig-old" in url or p.get("postId") == "draft" for url, p in http.calls)
    day = json.loads(env["data_path"].read_text())["days"][0]
    assert day == {"date": "2026-12-28", "total": 7560, "views": {"instagram": 5200, "facebook": 310, "tiktok": 700, "youtube": 1350},
                   "posts": {"instagram": 3, "facebook": 2, "tiktok": 1, "youtube": 2}}


def test_pace_gain_and_behind_verdict(env):
    env["data_path"].write_text(json.dumps({"days": [{"date": "2026-12-21", "total": 560},
                                                     {"date": "2026-12-27", "total": 6560}]}))
    text = run(env)
    # 34.625 days left (9am on 28 Dec to midnight on 1 Feb); 992,440 to go
    assert "35 days left. Needs 28,663 a day from today." in text
    assert "Yesterday: +1,000. Average 1,000 a day over the last 7 days." in text
    assert "Behind: at this pace we finish at about 42,000 by 1 Feb." in text


def test_on_track_and_reached(env):
    env["data_path"].write_text(json.dumps({"days": [{"date": "2026-12-27", "total": 1000}]}))
    big = dict(VIEWS, **{"ig-1": 60000})          # +62,560 since yesterday
    assert any(l.startswith("On track: at this pace we finish at about 2,") for l in run(env, FakeHttp(big)))
    assert "Goal reached." in run(env, FakeHttp(dict(VIEWS, **{"ig-1": 1000000})))


def test_first_day_has_no_pace_yet(env):
    text = "\n".join(run(env, now=datetime(2026, 12, 19, 22, 0, tzinfo=timezone.utc), specs=[]))   # 9am on 20 Dec
    assert "0 so far, 0.0%" in text and "Too early for a pace" in text and "Behind" not in text


def test_before_the_start_nothing_is_read_or_recorded(env):
    http = FakeHttp(VIEWS)
    out = run(env, http, now=datetime(2026, 12, 19, 2, 0, tzinfo=timezone.utc))
    assert out == ["Goal: 1,000,000 views by 1 Feb. Counting starts Sun 20 Dec.", ""]
    assert not http.calls and not env["data_path"].exists()


def test_unreadable_platform_is_no_data_never_zero(env, monkeypatch):
    monkeypatch.delenv("FB_PAGE_TOKEN")
    text = "\n".join(run(env, FakeHttp(VIEWS, status={"zernio.com": 402})))
    assert "5,200 so far, 0.5% (without Facebook or TikTok or YouTube: no data)" in text
    assert "Facebook no data (no Facebook Page token)" in text
    assert "YouTube no data (Zernio's Analytics add-on is off)" in text
    assert "Facebook 0" not in text and "YouTube 0" not in text
    assert json.loads(env["data_path"].read_text())["days"][0]["views"]["facebook"] is None


def test_a_platform_that_fails_today_keeps_its_last_reading(env):
    run(env)
    text = "\n".join(run(env, FakeHttp(VIEWS, status={"graph.instagram.com": 500, "graph.facebook.com": 500}),
                         now=datetime(2026, 12, 28, 22, 0, tzinfo=timezone.utc)))
    assert "7,560 so far" in text and "Instagram 5,200 from 3 posts, last read 28 Dec" in text
    assert "Yesterday: +0." in text


def test_two_runs_on_one_day_record_one_snapshot(env):
    run(env)
    run(env, FakeHttp(dict(VIEWS, **{"yt-1": 1700})), now=datetime(2026, 12, 28, 6, 0, tzinfo=timezone.utc))  # 5pm, same day
    data = json.loads(env["data_path"].read_text())
    assert [d["date"] for d in data["days"]] == ["2026-12-28"] and data["days"][0]["total"] == 8060
    run(env, now=datetime(2026, 12, 28, 22, 0, tzinfo=timezone.utc))
    assert [d["date"] for d in json.loads(env["data_path"].read_text())["days"]] == ["2026-12-28", "2026-12-29"]


def test_print_mode_writes_nothing(env):
    run(env, write=False)
    assert not env["data_path"].exists()


def test_top_posts_and_style_families(env):
    out = run(env)
    top = out[out.index("Top posts:") + 1:][:3]
    assert top[0] == '1. 6,150: "Why $24 of every $160 room never reaches you." (scene-video:receipt, 21 Dec)'
    assert top[1].startswith('2. 960: "2 in 3 motel sites show no price." (stat-carousel')
    assert "Views a post, by style: scene-video:receipt 6,150 (1); stat-carousel 960 (1); scene-video:flash 450 (1)." in out


def test_after_the_end_the_last_snapshot_stands(env):
    env["data_path"].write_text(json.dumps({"days": [{"date": "2027-01-31", "total": 1200000}]}))
    http = FakeHttp(VIEWS)
    out = run(env, http, now=datetime(2027, 2, 2, 22, 0, tzinfo=timezone.utc))
    assert "Finished on 1,200,000, 120%. Reached." in out[1] and not http.calls


def test_goal_lines_sit_at_the_top_of_the_report():
    s = sr.summarise([], NOW)
    s["goal"] = ["Goal: 1,000,000 views by 1 Feb", ""]
    lines = sr.build(s, {}, {}, [], NOW).splitlines()
    assert lines[2] == "Goal: 1,000,000 views by 1 Feb" and lines[4].startswith("Went out")
    assert "Goal" not in sr.build(sr.summarise([], NOW), {}, {}, [], NOW)


def test_hand_posted_tiktok_counts_from_the_views_file(env):
    """A TikTok inbox draft posted by hand has no API numbers: its views come from data/tiktok-views.json."""
    env["hand_path"].write_text(json.dumps({"videos": {"2026-12-22-cover": {
        "url": "https://www.tiktok.com/@x/video/1", "views": 108, "read": "2026-12-28", "posted": "2026-12-23T09:00:00Z"}}}))
    http = FakeHttp(VIEWS)
    text = "\n".join(run(env, http))
    assert "TikTok 808 from 2 posts;" in text and "7,668 so far" in text
    assert not any(p.get("postId") == "draft" for _, p in http.calls)   # never asked Zernio for the draft
    assert json.loads(env["data_path"].read_text())["posts"]["2026-12-22-cover/tiktok"]["views"] == 108


def test_marked_posted_without_a_reading_is_counted_but_not_read(env):
    specs = [dict(s) for s in SPECS]
    specs[2] = json.loads(json.dumps(SPECS[2]))
    specs[2]["published"]["tiktok"]["handPosted"] = "2026-12-23T09:00:00Z"
    text = "\n".join(run(env, specs=specs))
    assert "TikTok 700 from 2 posts, 1 not read yet" in text


def test_facebook_no_data_says_what_meta_refused(env):
    http = FakeHttp({k: v for k, v in VIEWS.items() if k not in ("111", "900_22")})
    text = "\n".join(run(env, http))
    assert "Facebook no data (Meta 400: unsupported)" in text
