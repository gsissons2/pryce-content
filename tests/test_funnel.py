from publish import captions, funnel, links, replies
from publish import social_report as sr
from datetime import datetime, timezone


def test_tracked_and_short_links():
    assert links.tracked("instagram", "2026-12-21-reedmoor", "dm", "/book") == \
        "https://prycedigital.com/go/ig/2026-12-21-reedmoor?p=dm&to=/book"
    assert links.tracked("letter", "B3 017", "qr") == "https://prycedigital.com/go/letter/b3-017?p=qr"
    assert links.short("tiktok") == "prycedigital.com/tt"
    assert links.short("youtube", "/book") == "prycedigital.com/yt/book"


def test_tag_text_leaves_emails_files_and_tagged_links_alone():
    t = "Mail studio@prycedigital.com or see prycedigital.com/ig/book and prycedigital.com/icon.png"
    assert links.tag_text(t, "instagram", "p") == t
    assert links.tag_text("Go to https://www.prycedigital.com/book.", "facebook", "p1") == \
        "Go to https://prycedigital.com/go/fb/p1?to=/book."
    assert links.tag_text("prycedigital.com", "instagram", "p1") == "prycedigital.com/ig"


def test_captions_are_tagged_for_the_platform_they_go_to():
    spec = {"id": "2026-12-21-x", "captions": {"instagram": "Free check at prycedigital.com/audit #webdesign",
                                                "youtube": {"title": "T", "description": "prycedigital.com/book"}}}
    assert "prycedigital.com/ig " in captions.instagram_caption(spec)[0]
    assert "prycedigital.com/tt " in captions.tiktok_caption(spec, "video")[0]["caption"]
    assert captions.youtube_meta(spec)[1] == "prycedigital.com/yt/book"
    from publish.facebook import facebook_caption
    assert "https://prycedigital.com/go/fb/2026-12-21-x " in facebook_caption(spec)[0]


def test_reply_links_name_the_post():
    reply = {"dmMessage": "Here:", "buttons": [{"title": "Book", "url": "https://prycedigital.com/book"}]}
    out = replies.tagged(reply, "instagram", "2026-12-21-x", "dm")
    assert replies.dm_text(out).endswith("Book: https://prycedigital.com/go/ig/2026-12-21-x?p=dm&to=/book")
    assert reply["buttons"][0]["url"] == "https://prycedigital.com/book"


REPORT = {"days": 7, "tracking_since": "2026-12-19T10:00:00Z",
          "day": {"totals": {"visits": 12, "link_clicks": 4},
                  "sources": [{"source": "instagram", "medium": "social", "visits": 5},
                              {"source": "google", "medium": "organic", "visits": 7}],
                  "actions": [{"name": "audit_completed", "source": "instagram", "n": 2}]},
          "period": {"totals": {"visits": 80, "link_clicks": 30},
                     "sources": [{"source": "instagram", "medium": "social", "visits": 20},
                                 {"source": "tiktok", "medium": "social", "visits": 5},
                                 {"source": "direct", "medium": "none", "visits": 55}],
                     "actions": [{"name": "audit_completed", "source": "instagram", "n": 3},
                                 {"name": "cal_booking", "source": "tiktok", "n": 1},
                                 {"name": "lead_form", "source": "direct", "n": 4}],
                     "links": [{"source": "instagram", "campaign": "2026-12-21-reedmoor", "content": "dm",
                                "clicks": 9, "visits": 8, "acted": 2},
                               {"source": "tiktok", "campaign": "profile", "content": "bio",
                                "clicks": 6, "visits": 5, "acted": 0}]}}


def test_section_reads_like_a_funnel():
    text = "\n".join(funnel.section(REPORT, "", 50000))
    assert "Website (last 24 h): 12 visits, 5 from socials, 4 taps on tagged links" in text
    assert "Instagram: reedmoor: 9 taps, 8 visits, 2 took an action" in text
    assert "TikTok: profile link: 6 taps" in text
    assert "50,000 views > 30 link taps > 25 site visits from socials > 4 enquiries. 1 visit per 2,000 views" in text


def test_report_says_why_when_site_numbers_are_missing():
    now = datetime(2026, 12, 19, 22, 0, tzinfo=timezone.utc)
    text = sr.build(sr.summarise([], now), {}, {}, [], now, (None, "Website numbers unavailable (site answered 503)."))
    assert "Website:" in text and "503" in text
