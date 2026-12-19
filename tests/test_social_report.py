from datetime import datetime, timezone

from publish import social_report as sr

NOW = datetime(2026, 12, 19, 22, 0, tzinfo=timezone.utc)


def spec(sid, schedule, published=None, failed=None):
    return {"id": sid, "format": "redesign-carousel", "schedule": schedule,
            "published": published or {}, "failed": failed or {}}


def test_summary_counts_posted_failed_upcoming_and_mirror():
    specs = [
        spec("2026-12-20-a", {"instagram": "2026-12-20T19:00:00+11:00", "tiktok": "2026-12-20T19:30:00+11:00"}),
        spec("2026-12-19-b", {"instagram": "2026-12-19T19:00:00+11:00", "tiktok": "2026-12-19T19:30:00+11:00"},
             published={"instagram": {"id": "1", "url": "u", "at": "2026-12-19T08:53:00Z"}},
             failed={"tiktok": {"at": "2026-12-19T08:53:00Z", "error": "nope"}}),
        spec("2027-01-03-c", {"instagram": "2027-01-03T19:00:00+11:00"}),
    ]
    s = sr.summarise(specs, NOW)
    assert [(r["id"], r["platform"]) for r in s["posted"]] == [("2026-12-19-b", "instagram")]
    assert s["failed"][0]["why"] == "nope"
    assert {r["platform"] for r in s["upcoming"]} == {"instagram", "facebook", "tiktok"}
    assert s["last_slot"].date().isoformat() == "2027-01-03"
    # b's facebook mirror slot is in the past and unpublished: not upcoming
    text = sr.build(s, {"instagram": {"posts": 1, "views": 120, "likes": 4, "comments": 1, "shares": 0, "saves": 0}},
                    {"instagram": 30}, [], NOW)
    assert "Instagram 1" in text and "120 views" in text and "30 followers" in text and "Queue runs to Sun 3 Jan" in text


def test_empty_queue_is_flagged():
    text = sr.build(sr.summarise([], NOW), {}, {}, [], NOW)
    assert "EMPTY" in text and "nothing" in text


def test_draft_detection():
    assert sr.is_draft({"platform_id": "v_inbox_url~v2.1"})
    assert not sr.is_draft({"platform_id": "7720"})


def test_trial_reel_outcome_is_shown():
    specs = [spec("2026-12-19-b", {"instagram": "2026-12-19T12:30:00+11:00"},
                  published={"instagram": {"id": "1", "url": "u", "at": "2026-12-19T08:53:00Z", "trial": "refused"}}),
             spec("2026-12-19-c", {"instagram": "2026-12-19T12:30:00+11:00"},
                  published={"instagram": {"id": "2", "url": "u", "at": "2026-12-19T08:54:00Z", "trial": "on"}})]
    text = sr.build(sr.summarise(specs, NOW), {}, {}, [], NOW)
    assert "b (Trial Reel refused, posted off the grid)" in text and "c (Trial Reel) u" in text
