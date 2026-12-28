"""Zernio API v2 (v1 is switched off on 7 Mar 2027): the shapes read back from the live API on 28 Dec 2026."""
from __future__ import annotations

import os
from unittest import mock

import pytest

from publish import comments, review, tokens, zernio
from publish.common import PublishError, UncertainError
from publish.http import FakeResponse as R, Http
from tests.test_publish import Transport, make_assets, make_spec

PAGE_END = {"nextCursor": None, "hasMore": False}


def http():
    return Http(sleep=lambda s: None)


def test_base_is_v2():
    assert zernio.BASE == "https://api.zernio.com/v2"


def test_accounts_follow_the_cursor_and_skip_turned_off_ones():
    t = Transport().on("GET", r"/v2/accounts$",
                       R(200, {"data": [{"id": "tt-off", "platform": "tiktok", "username": "prycedigital",
                                         "isActive": True, "isEnabled": False}],
                               "pagination": {"nextCursor": "c2", "hasMore": True}}),
                       R(200, {"data": [{"id": "yt1", "platform": "youtube", "username": "prycedigital",
                                         "isActive": True, "isEnabled": True}], "pagination": PAGE_END}))
    with mock.patch("requests.request", t):
        rows = zernio.list_accounts(http(), "zk")
    assert [r["id"] for r in rows] == ["tt-off", "yt1"]
    assert t.calls[0]["params"] == {"limit": 100}
    assert t.calls[1]["params"] == {"limit": 100, "cursor": "c2"}
    assert zernio.pick_account(rows, "youtube") == "yt1"
    with pytest.raises(PublishError, match="reconnecting"):
        zernio.pick_account(rows, "tiktok")     # connected but turned off in Zernio: not posted to


def test_post_body_is_v2_and_always_has_an_idempotency_key(tmp_path):
    t = Transport().on("POST", r"/v2/posts$", R(201, {"id": "P1", "status": "published", "platforms": [
        {"platform": "youtube", "status": "published", "platformPostId": "abc",
         "platformPostUrl": "https://www.youtube.com/watch?v=abc"}]}))
    with mock.patch("requests.request", t), mock.patch.dict(os.environ, {"ZERNIO_API_KEY": "zk",
                                                                         "ZERNIO_YOUTUBE_ACCOUNT_ID": "yt1"}):
        res = zernio.publish_youtube(http(), make_spec(fmt="redesign-video"), make_assets(tmp_path, "video"))
    call = t.calls[0]
    assert call["headers"]["Idempotency-Key"].startswith("pryce-")
    entry = call["json"]["platforms"][0]
    assert set(entry) == {"platform", "accountId", "platformOptions"}
    assert set(entry["platformOptions"]) <= {"title", "visibility", "madeForKids", "containsSyntheticMedia"}
    assert "platformSpecificData" not in str(call["json"]) and "tiktokSettings" not in str(call["json"])
    assert res == {"id": "P1", "platform_id": "abc", "url": "https://www.youtube.com/watch?v=abc", "warnings": []}


def test_tiktok_options_are_only_ones_v2_accepts(tmp_path):
    accepted = {"draft", "privacyLevel", "allowComment", "allowDuet", "allowStitch", "commercialContentType",
                "brandPartnerPromote", "isBrandOrganicPost", "contentPreviewConfirmed", "expressConsentGiven",
                "videoCoverTimestampMs", "thumbnailUrl", "photoCoverIndex", "autoAddMusic", "musicSoundInfo",
                "videoOriginalSoundVolume", "videoMadeWithAi", "locationId", "locationName", "isAdsOnly",
                "description"}   # Zernio's own list in its 400 unknown_field answer, 28 Dec 2026
    for kind in ("carousel", "video"):
        a = make_assets(tmp_path / kind, kind)
        body, _ = zernio.tiktok_body(make_spec(fmt="redesign-video" if kind == "video" else "redesign-carousel"),
                                     a, "tt1")
        assert set(body["platforms"][0]["platformOptions"]) <= accepted, kind


def test_rate_limit_waits_and_resends_with_the_same_key(tmp_path):
    slept = []
    t = Transport().on("POST", r"/v2/posts$",
                       R(429, {"error": {"code": "rate_limited", "type": "rate_limit_error", "message": "slow down",
                                         "retryable": True}}, {"Retry-After": "7"}),
                       R(201, {"id": "P9", "status": "published", "platforms": [
                           {"platform": "tiktok", "status": "published", "platformPostUrl": "https://t/9"}]}))
    with mock.patch("requests.request", t), mock.patch.dict(os.environ, {"ZERNIO_API_KEY": "zk",
                                                                         "ZERNIO_TIKTOK_ACCOUNT_ID": "tt1"}):
        res = zernio.publish_tiktok(Http(sleep=slept.append), make_spec(fmt="redesign-video"),
                                    make_assets(tmp_path, "video"))
    keys = [c["headers"]["Idempotency-Key"] for c in t.calls]
    assert len(keys) == 2 and keys[0] == keys[1]
    assert slept == [7.0] and res["url"] == "https://t/9"


def test_rate_limited_twice_is_uncertain_not_resent_forever(tmp_path):
    t = Transport().on("POST", r"/v2/posts$", R(429, {"error": {"code": "rate_limited", "message": "slow"}}))
    with mock.patch("requests.request", t), mock.patch.dict(os.environ, {"ZERNIO_API_KEY": "zk",
                                                                         "ZERNIO_TIKTOK_ACCOUNT_ID": "tt1"}), \
            pytest.raises(UncertainError):
        zernio.publish_tiktok(http(), make_spec(fmt="redesign-video"), make_assets(tmp_path, "video"))
    assert len(t.calls) == 2


def test_duplicate_shows_the_v2_error_message(tmp_path):
    t = Transport().on("POST", r"/v2/posts$", R(409, {"error": {"code": "duplicate_content",
                                                               "message": "Same content posted 2 h ago"}}))
    with mock.patch("requests.request", t), mock.patch.dict(os.environ, {"ZERNIO_API_KEY": "zk",
                                                                         "ZERNIO_TIKTOK_ACCOUNT_ID": "tt1"}), \
            pytest.raises(PublishError, match="Same content posted 2 h ago"):
        zernio.publish_tiktok(http(), make_spec(fmt="redesign-video"), make_assets(tmp_path, "video"))


def test_metrics_come_from_v2_metrics_posts():
    t = Transport().on("GET", r"/v2/metrics/posts$", R(200, {"data": [
        {"postId": "P1", "platform": "youtube", "syncStatus": "synced",
         "metrics": {"views": 4, "likes": 0, "comments": 0, "shares": None, "saves": None, "engagementRate": 0}}],
        "pagination": PAGE_END, "meta": {"entity": "posts"}}))
    with mock.patch("requests.request", t):
        m = review.metrics_for(http(), "zk", "P1")
    assert t.calls[0]["params"] == {"postId": "P1"}
    assert m == {"views": 4, "likes": 0, "comments": 0, "engagementRate": 0}   # not-yet-synced numbers left out


def test_metrics_not_synced_yet_is_empty():
    t = Transport().on("GET", r"/v2/metrics/posts$", R(200, {"data": [
        {"postId": "P2", "syncStatus": "pending", "metrics": {"views": None, "likes": None}}], "pagination": PAGE_END}))
    with mock.patch("requests.request", t):
        assert review.metrics_for(http(), "zk", "P2") == {}


def test_comment_automations_are_listed_from_v2_and_created_with_a_key(monkeypatch, capsys):
    monkeypatch.setenv("ZERNIO_API_KEY", "zk")
    monkeypatch.setattr(comments, "CONFIG", type("P", (), {"read_text": staticmethod(lambda: (
        '{"sets": [{"keywords": ["LISTINGS"], "tiktok": {"name": "LISTINGS keyword: reply", "commentReply": "hi"}},'
        ' {"keywords": ["AUDIT"], "tiktok": {"name": "AUDIT keyword: reply", "commentReply": "yo"}}]}'))}))
    t = (Transport()
         .on("GET", r"/v2/accounts$", R(200, {"data": [{"id": "tt1", "platform": "tiktok", "profileId": "p1",
                                                        "username": "prycedigital", "isActive": True}],
                                              "pagination": PAGE_END}))
         .on("GET", r"/v2/automations$", R(200, {"data": [{"id": "a1", "kind": "comment", "platform": "tiktok",
                                                           "name": "AUDIT keyword: reply", "status": "active"}],
                                                 "pagination": PAGE_END}))
         .on("POST", r"/v2/automations$", R(201, {"id": "a2", "status": "active", "kind": "comment"})))
    monkeypatch.setattr("requests.request", t)
    assert comments.main(["--apply"]) == 0
    assert t.find("GET", r"/v2/automations$")[0]["params"]["kind"] == "comment"
    posts = t.find("POST", r"/v2/automations$")
    assert len(posts) == 1 and posts[0]["json"]["name"] == "LISTINGS keyword: reply"
    assert posts[0]["headers"]["Idempotency-Key"]
    assert "created a2" in capsys.readouterr().out


def test_token_check_uses_capabilities_and_validation(monkeypatch, capsys):
    for k in list(os.environ):
        if k.startswith(("IG_", "FB_", "LINKEDIN", "SWIPE", "ZERNIO")):
            monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("ZERNIO_API_KEY", "zk")
    monkeypatch.setattr(zernio, "TIKTOK_DRAFT_MODE", "false")   # direct posts: the daily limit applies
    t = (Transport()
         .on("GET", r"/v2/accounts$", R(200, {"data": [
             {"id": "tt1", "platform": "tiktok", "username": "prycedigital", "isActive": True, "isEnabled": True},
             {"id": "yt1", "platform": "youtube", "username": "prycedigital", "isActive": True, "isEnabled": True}],
             "pagination": PAGE_END}))
         .on("GET", r"/v2/accounts/tt1/capabilities$", R(200, {"accountId": "tt1", "usable": True,
                                                                "unusableReason": None,
                                                                "posting": {"available": True}}))
         .on("POST", r"/v2/posts/validations$", R(200, {"valid": True, "issues": [], "destinations": [
             {"platform": "tiktok", "accountId": "tt1",
              "tiktokDirectPost": {"canPublish": False, "reason": "already posted 15 today"}}]})))
    monkeypatch.setattr("requests.request", t)
    problems = tokens.whoami(http())
    assert any("TikTok cannot publish right now: already posted 15 today" in p for p in problems)
    assert not t.find("POST", r"/v2/posts$")
    assert "posting available True" in capsys.readouterr().out


def test_preflight_draft_is_not_blocked_by_the_daily_limit(monkeypatch):
    # Live answer 28 Dec 2026 for a photo draft: canPublish false, "not subject to the daily limit".
    monkeypatch.setattr(zernio, "TIKTOK_DRAFT_MODE", "true")
    draft = {"valid": True, "issues": [], "destinations": [{"platform": "tiktok", "accountId": "tt1",
             "tiktokDirectPost": {"canPublish": False, "alreadyPostedToday": None,
                                  "reason": "Draft (Creator Inbox) \u2014 not subject to the daily limit."}}]}
    t = Transport().on("POST", r"/v2/posts/validations$", R(200, draft))
    with mock.patch("requests.request", t):
        res = zernio.tiktok_preflight(http(), "zk", "tt1", "https://x/s.jpg")
    assert res["canPublish"] is True and t.calls[0]["json"]["platforms"][0]["platformOptions"]["draft"] is True
    bad = {"valid": False, "issues": [{"severity": "error", "platform": "tiktok", "code": "x", "message": "too big"}],
           "destinations": []}
    t = Transport().on("POST", r"/v2/posts/validations$", R(200, bad))
    with mock.patch("requests.request", t):
        res = zernio.tiktok_preflight(http(), "zk", "tt1", "https://x/s.jpg")
    assert res["canPublish"] is False and res["issues"] == ["error: too big"]
