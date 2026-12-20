"""Lane accounts (publish/accounts.py): a lane post can never reach the main account, a main post can
never reach a lane, and a lane with no connection waits quietly. No network: everything is scripted."""
import contextlib
import io
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import pytest

from publish import accounts, captions, facebook, goal, instagram, links, metaauth, preview, run as runmod
from publish import social_report as sr, zernio
from publish.common import PermanentError, PublishError, SkipForNow
from publish.http import FakeResponse, Http

ROOT = Path(__file__).resolve().parent.parent
NOW = datetime(2026, 12, 21, 1, 30, tzinfo=timezone.utc)            # 12:30 Melbourne, 21 Dec
MAIN_PAGE, MAIN_IG = metaauth.EXPECTED_PAGE_ID, metaauth.EXPECTED_IG_ID
ENV = ("FB_USER_TOKEN", "FB_PAGE_ID", "FB_PAGE_TOKEN", "IG_USER_ID", "IG_ACCESS_TOKEN", "IG_HOST", "SWIPE_TOKEN",
       "SWIPE_IG_USER_ID", "ZERNIO_API_KEY", "ZERNIO_YOUTUBE_ACCOUNT_ID", "ZERNIO_TIKTOK_ACCOUNT_ID",
       "ZERNIO_YOUTUBE_USERNAME", "ZERNIO_TIKTOK_USERNAME", "GITHUB_ACTIONS")


def lanes_cfg(**targets):
    """A config with the three lanes; targets like motels={"facebook": "111"}."""
    rows = {}
    for lane, name in (("motels", "Motel Website Fixes"), ("parks", "Park and B&B Website Fixes"),
                       ("trades", "Tradie Website Fixes")):
        t = {"facebook": "", "instagram": "", "youtube": "", "tiktok": ""} | targets.get(lane, {})
        rows[lane] = {"name": name, "reader": "x", "targets": t}
    return {"lanes": rows}


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    """Point the code at a throwaway config/accounts.json and a clean environment."""
    for k in ENV:
        monkeypatch.delenv(k, raising=False)
    metaauth._LANES.clear()
    path = tmp_path / "accounts.json"

    def write(**targets):
        path.write_text(json.dumps(lanes_cfg(**targets)))
    write()
    monkeypatch.setattr(accounts, "CONFIG", path)
    with mock.patch.dict(os.environ):       # metaauth.setup writes to the environment: put it all back after
        yield write
    metaauth._LANES.clear()


def spec(sid="2026-12-21-motels-test", account="motels", fmt="scene-video", schedule=None):
    s = {"id": sid, "format": fmt, "design": 2,
         "schedule": schedule or {"facebook": "2026-12-21T12:00:00+11:00", "youtube": "2026-12-21T12:00:00+11:00"},
         "captions": {"facebook": "Check yours. Free website check: prycedigital.com/audit",
                      "youtube": {"title": "T", "description": "Free website check: prycedigital.com/audit"}},
         "data": {"audience": "Motel owners"}, "published": {}}
    if account:
        s["account"] = account
    return s


def put(queue: Path, s: dict, folder: str | None = "auto") -> Path:
    lane = s.get("account") if folder == "auto" else folder
    d = queue / "lanes" / lane if lane else queue
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{s['id']}.json"
    f.write_text(json.dumps(s))
    return f


class Assets:
    kind = "video"
    slides = []
    video = type("P", (), {"name": "video.mp4"})()
    cover = None
    urls = {"video.mp4": "https://pages/video.mp4"}

    def url(self, p):
        return self.urls[p.name]


class Transport:
    def __init__(self):
        self.routes, self.calls = [], []

    def on(self, method, pattern, response):
        self.routes.append((method, re.compile(pattern), response))
        return self

    def __call__(self, method, url, **kw):
        self.calls.append(dict(kw, method=method, url=url))
        for m, pat, r in self.routes:
            if m == method and pat.search(url):
                return r
        raise AssertionError(f"unexpected request {method} {url}")


# ---------------------------------------------------------------- the config and where specs live

def test_the_real_config_has_its_lanes_and_no_tokens():
    cfg = accounts.load(ROOT / "config" / "accounts.json")
    assert list(cfg) == ["motels", "parks", "trades", "sissons"]
    assert [cfg[k]["name"] for k in cfg] == ["Motel Website Fixes", "Park and B&B Website Fixes", "Tradie Website Fixes",
                                             "Sissons Design"]
    assert cfg["sissons"]["byline"] == ""   # Graham's own portfolio: never "by Pryce Digital"
    text = (ROOT / "config" / "accounts.json").read_text()
    assert not re.search(r"EAA|token\"\s*:|secret", text.split('"lanes"')[1], re.I)   # ids only, never a token


def test_main_ids_match_metaauth():
    assert accounts.MAIN_IDS == {"facebook": MAIN_PAGE, "instagram": MAIN_IG}


def test_account_of(cfg):
    assert accounts.account_of({"id": "a"}) == "main"
    assert accounts.account_of({"id": "a", "account": "parks"}) == "parks"
    for bad in ("main", "nope", "", 3, ["motels"]):
        with pytest.raises(PermanentError):
            accounts.account_of({"id": "a", "account": bad})


def test_folder_and_account_must_agree(cfg, tmp_path):
    q = tmp_path / "queue"
    ok = put(q, spec())
    in_main = put(q, spec("2026-12-21-x"), folder=None)                         # lane spec in queue/
    wrong_lane = put(q, spec("2026-12-21-y", account="parks"), folder="trades")
    no_account = put(q, spec("2026-12-21-z", account=None), folder="motels")    # main spec in a lane folder
    unknown = put(q, spec("2026-12-21-u", account="hotels"), folder="hotels")
    assert accounts.placement_problem(ok, json.loads(ok.read_text()), q) is None
    for f in (in_main, wrong_lane, no_account, unknown):
        assert accounts.placement_problem(f, json.loads(f.read_text()), q)
    with contextlib.redirect_stderr(io.StringIO()) as err:
        loaded = [s["id"] for _, s in runmod.load_specs(q)]
    assert loaded == ["2026-12-21-motels-test"]
    assert err.getvalue().count("not posted anywhere") == 4


def test_a_lane_id_that_is_the_main_accounts_or_shared_is_refused(cfg, monkeypatch):
    cfg(motels={"facebook": MAIN_PAGE, "instagram": MAIN_IG, "youtube": "yt-main"},
        parks={"facebook": "222", "tiktok": "tt-1"}, trades={"facebook": "222"})
    monkeypatch.setenv("ZERNIO_YOUTUBE_ACCOUNT_ID", "yt-main")
    assert accounts.target("motels", "facebook") == ""
    assert accounts.target("motels", "instagram") == ""
    assert accounts.target("motels", "youtube") == ""
    assert accounts.target("parks", "facebook") == "" and accounts.target("trades", "facebook") == ""
    assert accounts.target("parks", "tiktok") == "tt-1"
    assert "main account" in accounts.waiting_reason(spec(), "facebook")
    monkeypatch.setenv("FB_PAGE_ID", "333")
    cfg(motels={"facebook": "333"})
    assert accounts.target("motels", "facebook") == ""          # the FB_PAGE_ID override is the main account too


# ---------------------------------------------------------------- the publish run

def run_queue(q, tmp_path, pubs=None, now=NOW, **kw):
    calls = []

    def pub(platform):
        def f(http, s, assets):
            calls.append((s["id"], platform))
            return {"id": "P", "url": "u"}
        return f
    pubs = pubs or {p: pub(p) for p in runmod.PUBLISHERS}
    renders = []

    def runner(cmd, **k):
        renders.append(cmd)
        return mock.Mock(returncode=1, stdout="", stderr="no render in tests")
    out = io.StringIO()
    with mock.patch.dict(runmod.PUBLISHERS, pubs), contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        summary = runmod.run(q, tmp_path / "out", now, http=object(), runner=runner,
                             media_host_factory=lambda h: mock.Mock(), **kw)
    return summary, calls, renders, out.getvalue()


def test_unconnected_lane_waits_quietly_and_nothing_is_called(cfg, tmp_path):
    q = tmp_path / "queue"
    f = put(q, spec())
    before = f.read_text()
    summary, calls, renders, log = run_queue(q, tmp_path)
    assert calls == [] and renders == []                                    # no publisher, no render (no voice)
    assert summary["published"] == [] and summary["failed"] == [] and summary["gave_up"] == []
    assert {(r["platform"], r["reason"].split(" (")[0]) for r in summary["skipped"]} == \
        {("facebook", "waiting: account not connected"), ("youtube", "waiting: account not connected")}
    assert f.read_text() == before                                          # no "failed", no "published" written
    assert "waiting: account not connected: motels" in log
    # and it is not "due", so the workflow's publish job (and its renders) never starts for it
    assert runmod.due_slots(runmod.load_specs(q), NOW) == []
    with contextlib.redirect_stdout(io.StringIO()):
        staged = runmod.stage_media(q, tmp_path / "out", tmp_path / "_media", NOW,
                                    runner=lambda *a, **k: pytest.fail("rendered an unconnected lane post"))
    assert staged["ids"] == [] and staged["failed"] == []


def test_waiting_lane_post_is_never_retried_into_the_main_account(cfg, tmp_path, monkeypatch):
    """The main account is fully configured; the lane is not. The real Facebook and Zernio publishers get nothing."""
    monkeypatch.setenv("FB_PAGE_ID", MAIN_PAGE)
    monkeypatch.setenv("FB_PAGE_TOKEN", "EAAmain")
    monkeypatch.setenv("ZERNIO_API_KEY", "zk")
    for s in (spec(), spec("2026-12-21-parks-a", "parks"), spec("2026-12-21-trades-a", "trades")):
        for platform, fn in (("facebook", facebook.publish), ("instagram", instagram.publish),
                             ("youtube", zernio.publish_youtube), ("tiktok", zernio.publish_tiktok)):
            t = Transport()
            with mock.patch("requests.request", t), pytest.raises(SkipForNow, match="waiting: account not connected"):
                fn(Http(dry_run=False), s, Assets())
            assert t.calls == [], f"{platform} sent something for an unconnected lane"


def test_connected_lane_goes_only_to_its_own_page(cfg, tmp_path, monkeypatch):
    cfg(motels={"facebook": "111"})
    monkeypatch.setenv("FB_PAGE_ID", MAIN_PAGE)
    monkeypatch.setenv("FB_PAGE_TOKEN", "EAAmain")
    metaauth.resolve_lanes([{"id": "111", "name": "Motel Website Fixes", "access_token": "EAAlane"},
                            {"id": MAIN_PAGE, "name": "Pryce Digital", "access_token": "EAAmain"}], out=lambda *_: None)
    t = Transport()
    t.on("POST", r"/111/video_reels$", FakeResponse(200, {"video_id": "V1", "upload_url": facebook.RUPLOAD + "/v27.0/V1", "success": True}))
    t.on("POST", r"rupload\.facebook\.com", FakeResponse(200, {"success": True}))
    t.on("GET", r"/V1$", FakeResponse(200, {"status": {"video_status": "ready"}, "permalink_url": "/reel/V1"}))
    with mock.patch("requests.request", t):
        res = facebook.publish(Http(dry_run=False), spec(), Assets())
    assert res["id"] == "V1"
    assert t.calls and all(MAIN_PAGE not in c["url"] for c in t.calls)
    auth = {c["headers"]["Authorization"].split()[-1] for c in t.calls}
    assert auth == {"EAAlane"}                                              # never the main Page token
    # the lane token is not in the environment, so nothing written for the main account can pick it up
    assert "EAAlane" not in os.environ.values()


def test_lane_with_a_page_id_the_login_does_not_cover_waits(cfg, monkeypatch):
    cfg(motels={"facebook": "111"})
    monkeypatch.setenv("FB_PAGE_ID", MAIN_PAGE)
    monkeypatch.setenv("FB_PAGE_TOKEN", "EAAmain")
    metaauth.resolve_lanes([{"id": MAIN_PAGE, "name": "Pryce Digital", "access_token": "EAAmain"},
                            {"id": "999", "name": "Someone else", "access_token": "EAAother"}], out=lambda *_: None)
    t = Transport()
    with mock.patch("requests.request", t), pytest.raises(SkipForNow, match="does not include"):
        facebook.publish(Http(dry_run=False), spec(), Assets())
    assert t.calls == []


def test_main_post_never_goes_to_a_lane(cfg, monkeypatch):
    cfg(motels={"facebook": "111", "instagram": "555", "youtube": "yt-lane", "tiktok": "tt-lane"})
    main = spec("2026-12-21-main", account=None)
    # 1. normal: the main post uses the main Page from the environment, not the lane's
    monkeypatch.setenv("FB_PAGE_ID", MAIN_PAGE)
    monkeypatch.setenv("FB_PAGE_TOKEN", "EAAmain")
    out = io.StringIO()
    facebook.publish(Http(dry_run=True, out=out), main, Assets())
    assert f"/{MAIN_PAGE}/video_reels" in out.getvalue() and "/111/" not in out.getvalue()
    # 2. a mis-set secret that points the main account at a lane's Page, Instagram or Zernio id is refused
    monkeypatch.setenv("FB_PAGE_ID", "111")
    with pytest.raises(PermanentError, match="listed for a lane"):
        facebook.publish(Http(dry_run=True, out=io.StringIO()), main, Assets())
    monkeypatch.setenv("IG_USER_ID", "555")
    monkeypatch.setenv("IG_ACCESS_TOKEN", "EAAmain")
    with pytest.raises(PermanentError, match="listed for a lane"):
        instagram.publish(Http(dry_run=True, out=io.StringIO()), main, Assets())
    monkeypatch.setenv("ZERNIO_API_KEY", "zk")
    monkeypatch.setenv("ZERNIO_YOUTUBE_ACCOUNT_ID", "yt-lane")
    with pytest.raises(PermanentError, match="listed for a lane"):
        zernio.Zernio(Http(dry_run=True, out=io.StringIO())).account_id("youtube")


def test_main_zernio_lookup_never_picks_a_lane_channel(cfg):
    rows = [{"_id": "yt-main", "platform": "youtube", "username": "prycedigital", "isActive": True},
            {"_id": "yt-lane", "platform": "youtube", "username": "motelwebsitefixes", "isActive": True}]
    with pytest.raises(PermanentError, match="ZERNIO_YOUTUBE_USERNAME"):   # as before: two channels, no way to tell
        zernio.pick_account(rows, "youtube")
    cfg(motels={"youtube": "yt-lane"})
    assert zernio.pick_account(rows, "youtube") == "yt-main"                # the lane's channel is never a candidate
    with pytest.raises(SkipForNow):
        zernio.pick_account(rows, "youtube", "motelwebsitefixes")           # not even when named


def test_lane_youtube_uses_only_its_configured_zernio_account(cfg, monkeypatch):
    cfg(trades={"youtube": "yt-trades"})
    monkeypatch.setenv("ZERNIO_API_KEY", "zk")
    rows = {"accounts": [{"_id": "yt-main", "platform": "youtube", "username": "prycedigital", "isActive": True},
                         {"_id": "yt-trades", "platform": "youtube", "username": "tradiefixes", "isActive": True}]}
    t = Transport()
    t.on("GET", r"/api/v1/accounts$", FakeResponse(200, rows))
    t.on("POST", r"/api/v1/posts$", FakeResponse(201, {"post": {"_id": "P1", "status": "published", "platforms": [
        {"platform": "youtube", "status": "published", "platformPostUrl": "https://youtube.com/shorts/x"}]}}))
    s = spec("2026-12-21-trades-a", "trades")
    with mock.patch("requests.request", t):
        zernio.publish_youtube(Http(dry_run=False), s, Assets())
    body = [c for c in t.calls if c["method"] == "POST"][0]["json"]
    assert body["platforms"][0]["accountId"] == "yt-trades"
    assert "prycedigital.com/go/yt/trades" in body["content"]
    # the id is listed but Zernio does not have it (or has it under another platform): wait, send nothing
    cfg(trades={"youtube": "yt-gone"})
    t2 = Transport().on("GET", r"/api/v1/accounts$", FakeResponse(200, rows))
    with mock.patch("requests.request", t2), pytest.raises(SkipForNow, match="waiting"):
        zernio.publish_youtube(Http(dry_run=False), s, Assets())
    assert [c["method"] for c in t2.calls] == ["GET"]
    # a main override equal to the lane id never lets the lane through as "main" either
    cfg(trades={"youtube": "yt-trades"})
    monkeypatch.setenv("ZERNIO_YOUTUBE_ACCOUNT_ID", "yt-trades")
    with mock.patch("requests.request", Transport()), pytest.raises(SkipForNow):
        zernio.publish_youtube(Http(dry_run=False), s, Assets())


def test_run_sends_each_account_to_its_own_target(cfg, tmp_path, monkeypatch):
    """One main post and one lane post due at the same time, through the real Facebook publisher (dry run)."""
    cfg(motels={"facebook": "111"})
    monkeypatch.setenv("FB_PAGE_ID", MAIN_PAGE)
    monkeypatch.setenv("FB_PAGE_TOKEN", "EAAmain")
    q = tmp_path / "queue"
    only_fb = {"facebook": "2026-12-21T12:00:00+11:00"}
    put(q, spec("2026-12-21-main", account=None, schedule=only_fb), folder=None)
    put(q, spec("2026-12-21-motels-a", schedule=only_fb))
    put(q, spec("2026-12-21-parks-a", "parks", schedule=only_fb))
    seen = {}

    def fb(http, s, assets):
        out = io.StringIO()
        res = facebook.publish(Http(dry_run=True, out=out), s, Assets())
        seen[s["id"]] = out.getvalue()
        return res
    for sid in ("2026-12-21-main", "2026-12-21-motels-a"):
        d = tmp_path / "out" / sid
        d.mkdir(parents=True)
        (d / "video.mp4").write_bytes(b"v")
    summary, _, renders, _ = run_queue(q, tmp_path, pubs={"facebook": fb})
    assert set(seen) == {"2026-12-21-main", "2026-12-21-motels-a"}
    assert f"/{MAIN_PAGE}/video_reels" in seen["2026-12-21-main"] and "/111/" not in seen["2026-12-21-main"]
    assert "/111/video_reels" in seen["2026-12-21-motels-a"] and MAIN_PAGE not in seen["2026-12-21-motels-a"]
    assert [r["id"] for r in summary["skipped"]] == ["2026-12-21-parks-a"]
    assert renders == []


def test_lane_scheduled_on_a_platform_lanes_do_not_have_never_posts(cfg, tmp_path):
    cfg(motels={"facebook": "111"})
    q = tmp_path / "queue"
    put(q, spec(schedule={"linkedin": "2026-12-21T12:00:00+11:00"}))
    summary, calls, renders, _ = run_queue(q, tmp_path)
    assert calls == [] and renders == [] and summary["skipped"][0]["platform"] == "linkedin"


# ---------------------------------------------------------------- Meta login

class Session:
    def __init__(self, rows):
        self.rows = rows

    def get(self, url, headers=None, params=None, timeout=None):
        r = mock.Mock(status_code=200)
        r.json.return_value = {"data": self.rows}
        return r


def page(pid, token, ig=None, user=None, name="P"):
    return {"id": pid, "name": name, "access_token": token,
            "instagram_business_account": {"id": ig, "username": user} if ig else None}


def test_metaauth_main_is_unchanged_and_lanes_resolve_only_to_their_listed_page(cfg, monkeypatch):
    cfg(motels={"facebook": "111", "instagram": "555"}, parks={"facebook": "222"})
    monkeypatch.setenv("FB_USER_TOKEN", "EAAuser")
    rows = [page("111", "EAAmotels", ig="555", user="motelwebsitefixes"), page("999", "EAAstranger"),
            page(MAIN_PAGE, "EAApage", ig=MAIN_IG, user="madebypryce")]
    msgs = []
    res = metaauth.setup(session=Session(rows), out=msgs.append)
    assert res == {"page_id": MAIN_PAGE, "ig_id": MAIN_IG,
                   "filled": ["FB_PAGE_ID", "FB_PAGE_TOKEN", "IG_USER_ID", "IG_ACCESS_TOKEN", "SWIPE_IG_USER_ID", "SWIPE_TOKEN"]}
    assert os.environ["FB_PAGE_TOKEN"] == "EAApage" and os.environ["FB_PAGE_ID"] == MAIN_PAGE
    assert metaauth.lane_page("motels") == ("111", "EAAmotels")
    assert metaauth.lane_instagram("motels") == ("555", "EAAmotels")
    with pytest.raises(SkipForNow):
        metaauth.lane_page("parks")                 # listed, but the login does not cover page 222
    with pytest.raises(SkipForNow):
        metaauth.lane_page("trades")                # nothing listed
    with pytest.raises(SkipForNow):
        metaauth.lane_page("main")
    assert not any("EAA" in m for m in msgs)        # no token is ever printed
    assert all(v not in ("EAAmotels", "EAAstranger") for v in os.environ.values())


def test_metaauth_main_still_refuses_when_only_lane_pages_are_in_the_token(cfg, monkeypatch):
    cfg(motels={"facebook": "111"})
    monkeypatch.setenv("FB_USER_TOKEN", "EAAuser")
    assert metaauth.setup(session=Session([page("111", "EAAmotels")]), out=lambda *_: None) is None
    assert not os.environ.get("FB_PAGE_TOKEN") and not os.environ.get("IG_ACCESS_TOKEN")
    assert metaauth.lane_page("motels") == ("111", "EAAmotels")


def test_metaauth_lane_instagram_needs_the_listed_account_linked(cfg, monkeypatch):
    cfg(motels={"facebook": "111", "instagram": "555"})
    metaauth.resolve_lanes([page("111", "EAAmotels", ig="777", user="other")], out=lambda *_: None)
    assert metaauth.lane_page("motels")[0] == "111"
    with pytest.raises(SkipForNow):
        metaauth.lane_instagram("motels")
    cfg(motels={"facebook": MAIN_PAGE, "instagram": MAIN_IG})          # a lane may never claim the main pair
    metaauth.resolve_lanes([page(MAIN_PAGE, "EAApage", ig=MAIN_IG, user="madebypryce")], out=lambda *_: None)
    for fn in (metaauth.lane_page, metaauth.lane_instagram):
        with pytest.raises(SkipForNow):
            fn("motels")


# ---------------------------------------------------------------- links

def test_lane_links_carry_the_account_tag_and_main_links_do_not_change():
    assert links.tracked("facebook", "2026-12-21-x") == "https://prycedigital.com/go/fb/2026-12-21-x"
    assert links.short("youtube") == "prycedigital.com/yt"
    assert links.tracked("facebook", "2026-12-21-x", account="motels") == "https://prycedigital.com/go/fb/2026-12-21-x?a=motels"
    assert links.tracked("facebook", "motels", "bio", account="motels") == "https://prycedigital.com/go/fb/motels?p=bio&a=motels"
    assert links.short("youtube", account="parks") == "prycedigital.com/go/yt/parks"
    assert links.short("youtube", "/book", account="parks") == "prycedigital.com/go/yt/parks?to=/book"
    once = links.tag_text("Free website check: prycedigital.com/audit", "youtube", "p", account="trades")
    assert once == "Free website check: prycedigital.com/go/yt/trades"
    assert links.tag_text(once, "youtube", "p", account="trades") == once   # tagging twice changes nothing


def test_captions_tag_by_lane(cfg):
    s = spec()
    assert facebook.facebook_caption(s)[0].endswith("https://prycedigital.com/go/fb/2026-12-21-motels-test?a=motels")
    assert captions.youtube_meta(s)[1] == "Free website check: prycedigital.com/go/yt/motels"
    m = spec(account=None)
    assert facebook.facebook_caption(m)[0].endswith("https://prycedigital.com/go/fb/2026-12-21-motels-test")
    assert captions.youtube_meta(m)[1] == "Free website check: prycedigital.com/yt"


# ---------------------------------------------------------------- report and goal

def test_report_reads_lanes_counts_them_and_splits_by_account(cfg, tmp_path):
    cfg(motels={"facebook": "111", "youtube": "yt-m"})
    q = tmp_path / "queue"
    main = spec("2026-12-20-main", account=None)
    main["published"] = {"youtube": {"id": "Z1", "url": "u", "at": "2026-12-21T01:00:00Z"}}
    lane = spec("2026-12-21-motels-a")
    lane["published"] = {"youtube": {"id": "Z2", "url": "u", "at": "2026-12-21T01:05:00Z"}}
    waiting = spec("2026-12-21-parks-a", "parks", schedule={"facebook": "2026-12-21T18:00:00+11:00"})
    put(q, main, folder=None), put(q, lane), put(q, waiting)
    put(q, spec("2026-12-21-stray"), folder=None)                           # wrong folder: left out
    specs = sr.load_queue(q)
    assert [s["id"] for s in specs] == ["2026-12-20-main", "2026-12-21-motels-a", "2026-12-21-parks-a"]
    s = sr.summarise(specs, NOW)
    assert [(r["id"], r["account"]) for r in s["posted"]] == [("2026-12-20-main", "main"), ("2026-12-21-motels-a", "motels")]
    assert s["upcoming"] == []                                              # the unconnected lane is not "upcoming"
    totals, by = {}, {}
    views = {"Z1": 1000, "Z2": 40}
    with mock.patch.dict(os.environ, {"ZERNIO_API_KEY": "zk"}), \
            mock.patch("publish.review.metrics_for", lambda http, key, pid: {"views": views[pid]}):
        z, _ = sr.zernio_numbers(object(), s["week"], by)
    assert z["youtube"]["views"] == 1040 and z["youtube"]["posts"] == 2     # lane views are in the total
    text = sr.build(s, z, {}, [], NOW, by_account=by)
    assert "By account: Pryce Digital 1 post, 1,000 views; Motel Website Fixes 1 post, 40 views." in text
    assert "YouTube [Motel Website Fixes]: motels-a" in text
    # with only the main account posting, the report reads exactly as before
    assert "By account" not in sr.build(s, z, {}, [], NOW, by_account={"main": by["main"]})
    assert "By account" not in sr.build(s, z, {}, [], NOW)


def test_goal_counts_lane_views_and_shows_them_per_account(cfg):
    cfgg = {"target": 1000000, "start": datetime(2026, 12, 20, tzinfo=timezone.utc),
            "end": datetime(2027, 2, 1, tzinfo=timezone.utc), "platforms": goal.PLATFORMS}
    main = spec("2026-12-20-main", account=None)
    main["published"] = {"youtube": {"id": "Z1", "at": "2026-12-20T02:00:00Z"}}
    lane = spec("2026-12-21-trades-a", "trades")
    lane["published"] = {"youtube": {"id": "Z2", "at": "2026-12-21T01:05:00Z"}}
    rows = goal.window_posts([main, lane], cfgg)
    assert {r["account"] for r in rows} == {"main", "trades"}
    read = {"2026-12-20-main/youtube": 900, "2026-12-21-trades-a/youtube": 100}
    st = goal.tally(cfgg, rows, read, {}, {"days": [], "posts": {}}, NOW)
    assert st["total"] == 1000
    text = "\n".join(goal.lines(st))
    assert "By account: Pryce Digital 900 from 1 post; Tradie Website Fixes 100 from 1 post." in text
    assert goal.record({"days": [], "posts": {}}, st)["days"][0]["accounts"] == {"main": 900, "trades": 100}
    only_main = goal.tally(cfgg, rows[:1], read, {}, {"days": [], "posts": {}}, NOW)
    assert "By account" not in "\n".join(goal.lines(only_main))
    assert "accounts" not in goal.record({"days": [], "posts": {}}, only_main)["days"][0]


def test_goal_reads_a_lane_facebook_post_with_the_lane_token_only(cfg, monkeypatch):
    cfg(motels={"facebook": "111"})
    monkeypatch.setenv("FB_PAGE_TOKEN", "EAAmain")
    lane = spec()
    lane["published"] = {"facebook": {"id": "V9", "at": "2026-12-21T01:05:00Z"}}
    cfgg = {"target": 10, "start": datetime(2026, 12, 20, tzinfo=timezone.utc),
            "end": datetime(2027, 2, 1, tzinfo=timezone.utc), "platforms": goal.PLATFORMS}
    rows = goal.window_posts([lane], cfgg)
    used = []
    monkeypatch.setattr(goal, "fb_views", lambda http, token, oid: used.append(token) or 7)
    monkeypatch.setattr(metaauth, "setup", lambda **k: None)
    read, _ = goal.fetch(object(), rows, {}, NOW.date())                    # the login does not cover the lane
    assert read == {} and used == []                                        # not read with the main token
    monkeypatch.setattr(metaauth, "setup", lambda **k: metaauth._LANES.update(
        motels={"page_id": "111", "token": "EAAlane", "ig_id": ""}))
    read, _ = goal.fetch(object(), rows, {}, NOW.date())
    assert read == {"2026-12-21-motels-test/facebook": 7} and used == ["EAAlane"]


# ---------------------------------------------------------------- PR preview, mix

def test_preview_never_renders_an_unconnected_lane_draft(cfg, tmp_path, monkeypatch):
    q = tmp_path / "queue"
    f = put(q, spec())
    with mock.patch.object(preview, "ROOT", tmp_path):
        assert preview.specs_to_render(["queue/lanes/motels/2026-12-21-motels-test.json"], q) == []
        assert preview.lane_specs(["queue/lanes/motels/2026-12-21-motels-test.json", "queue/x.json"], q) == [f]
    s = json.loads(f.read_text())
    assert not preview.lane_ready(f, s, q)
    cfg(motels={"tiktok": "tt"})
    assert not preview.lane_ready(f, s, q)          # connected, but not for a platform this post is scheduled on
    cfg(motels={"youtube": "yt"})
    assert preview.lane_ready(f, s, q)
    cfg()
    cmds = []

    def runner(cmd, **kw):
        cmds.append(cmd)
        return mock.Mock(returncode=0, stdout="", stderr="")
    md, failed = preview.lane_section(f, s, q, tmp_path / "out", None, 1, runner=runner)
    assert not failed and "stills only, not voiced" in md and "Motel Website Fixes" in md
    assert len(cmds) == 1 and cmds[0][1] == "engine/still.py" and "engine/render.py" not in cmds[0]


def test_preview_fails_a_lane_draft_in_the_wrong_place(cfg, tmp_path):
    q = tmp_path / "queue"
    f = put(q, spec(account="parks"), folder="motels")
    md, failed = preview.lane_section(f, json.loads(f.read_text()), q, tmp_path / "out", None, 1,
                                      runner=lambda *a, **k: pytest.fail("ran stills"))
    assert failed and "not be posted anywhere" in md


def test_mix_and_grid_judge_each_account_on_its_own():
    sys.path.insert(0, str(ROOT / "engine"))
    import grid
    import mix

    def v(sid, account=None):
        s = {"id": sid, "format": "scene-video", "data": {"scene": "kinetic", "beats": [{"vo": sid}]},
             "schedule": {"facebook": "2026-12-21T12:00:00+11:00"}}
        return s | ({"account": account} if account else {})
    assert mix.problems([v("a"), v("b", "motels"), v("c", "parks")]) == []       # one each: no clash across accounts
    both = mix.problems([v("a"), v("b", "motels"), v("d", "motels")])
    assert len(both) == 1 and "b, d" in both[0]
    assert len(mix.problems([v("a"), v("b")])) == 1                              # the main account: as before

    def c(sid, account=None):
        s = {"id": sid, "format": "list-carousel", "design": 2, "data": {"cover": {"bg": "ink"}},
             "schedule": {"instagram": f"2026-12-2{sid[-1]}T19:00:00+11:00"}}
        return s | ({"account": account} if account else {})
    assert grid.rotation_problems([c("m1"), c("l2", "motels")]) == []
    assert grid.rotation_problems([c("m1"), c("m2")])


# ---------------------------------------------------------------- the lane drafts in the repo

def lane_files():
    return sorted((ROOT / "queue" / "lanes").glob("*/*.json"))


def test_every_lane_draft_is_in_the_right_place_with_its_own_id():
    files = lane_files()
    main_ids = {json.loads(p.read_text())["id"] for p in (ROOT / "queue").glob("*.json")}
    ids = set()
    for f in files:
        s = json.loads(f.read_text())
        assert accounts.placement_problem(f, s, ROOT / "queue") is None, f.name
        assert s["id"] == f.stem and s["id"] not in ids and s["id"] not in main_ids, f.name
        ids.add(s["id"])


PORTFOLIO_LANES = {"sissons"}


def test_sissons_portfolio_posts():
    """The Sissons Design lane posts Graham's finished portfolio carousels (engine/portfolio.py): Instagram only,
    every slide built, no Pryce wording, one post per project."""
    from PIL import Image
    files = [f for f in lane_files() if f.parent.name == "sissons"]
    assert files
    projects = set()
    for f in files:
        s = json.loads(f.read_text())
        assert s["account"] == "sissons" and s["format"] == "photo-carousel", f.name
        assert set(s["schedule"]) == {"instagram"}, f.name
        assert not s.get("published") and not s.get("failed"), f.name
        slides = s["data"]["slides"]
        assert 2 <= len(slides) <= 10 and len(s["alt"]) == len(slides), f.name
        assert {Image.open(ROOT / p).size for p in slides} == {(1080, 1350)}, f.name
        text = f.read_text().lower()
        assert "pryce" not in text and "\u2014" not in text, f.name
        assert "grahamsissons.com" in s["captions"]["instagram"], f.name
        assert s["data"]["project"] not in projects, f.name
        projects.add(s["data"]["project"])


def test_lane_drafts_follow_the_lane_rules():
    cfg = accounts.load(ROOT / "config" / "accounts.json")
    shapes = {"question", "list", "test-yourself", "before/after", "which-would-you-pick", "how-it-is-made", "number"}
    scripts = {}
    for f in lane_files():
        s = json.loads(f.read_text())
        lane, d, text = s["account"], s["data"], f.read_text()
        if lane in PORTFOLIO_LANES:   # Graham's own portfolio posts: test_sissons_portfolio_posts
            continue
        assert d.get("audience") in cfg[lane]["audience"], f"{f.name}: reader {d.get('audience')!r}"
        assert s.get("funnel") in ("top", "middle", "bottom"), f.name
        e = s.get("experiment") or {}
        assert e.get("breadth") == "niche" and e.get("topic") and e.get("hookShape") in shapes, f.name
        video = "video" in s["format"]
        assert set(s["schedule"]) == ({"facebook", "youtube"} if video else {"facebook"}), f.name
        assert not s.get("published") and not s.get("failed"), f.name
        hooks = s.get("hooks") or []
        assert len(hooks) == 5 and sum(1 for h in hooks if h.get("picked")) == 1, f.name
        assert "\u2014" not in text and "Brunswick West" not in text and "Brunswick East" not in text, f.name
        assert not re.search(r"\b(concept|fictional)\b", text, re.I), f.name
        caps = json.dumps(s.get("captions"))
        if s["funnel"] == "top":
            assert "prycedigital.com" not in caps and "Comment AUDIT" not in text, f"{f.name}: top of funnel has no pitch"
        else:
            assert "prycedigital.com/audit" in caps, f"{f.name}: ends on the plain address"
            assert not re.search(r"Comment [A-Z]{3,}", text), f"{f.name}: lanes have no comment replies yet"
        sys.path.insert(0, str(ROOT / "engine"))
        import mix
        words = mix.script(s)
        assert words and words not in scripts, f"{f.name} repeats {scripts.get(words)}"
        scripts[words] = f.name
    # no lane draft repeats the script of a post in the main queue either
    # (a post MOVED to a lane names its original in "movedFrom"; while that original is still in the main queue
    # the publisher refuses the lane copy, see test_a_moved_lane_post_waits_until_its_original_leaves_main)
    moved = {json.loads(f.read_text()).get("movedFrom") for f in lane_files()}
    for p in (ROOT / "queue").glob("*.json"):
        import mix
        main = json.loads(p.read_text())
        if main.get("id") in moved:
            continue
        assert mix.script(main) not in scripts, p.name


def test_a_moved_lane_post_waits_until_its_original_leaves_main(tmp_path, capsys):
    q = tmp_path / "queue"
    (q / "lanes" / "motels").mkdir(parents=True)
    main = {"id": "original", "format": "scene-video", "schedule": {"facebook": "2026-12-21T12:00:00+11:00"}}
    lane = {"id": "moved-copy", "account": "motels", "movedFrom": "original", "format": "scene-video",
            "schedule": {"facebook": "2026-12-21T12:00:00+11:00"}}
    (q / "original.json").write_text(json.dumps(main))
    (q / "lanes" / "motels" / "moved-copy.json").write_text(json.dumps(lane))
    assert [s["id"] for _, s in runmod.load_specs(q)] == ["original"]
    assert "still in the main queue" in capsys.readouterr().err
    (q / "original.json").unlink()
    assert [s["id"] for _, s in runmod.load_specs(q)] == ["moved-copy"]
