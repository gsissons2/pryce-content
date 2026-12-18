import io
import json
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from publish import facebook, replies, run as runmod
from publish.http import Http
from publish.common import PublishError


class FakeAssets:
    def __init__(self, kind, n=3):
        self.kind = kind
        self.slides = [type("P", (), {"name": f"slide-{i}.jpg"})() for i in range(n)]
        self.video = type("P", (), {"name": "video.mp4"})()
        self.urls = {"video.mp4": "https://pages/video.mp4"}

    def url(self, p):
        return f"https://pages/{p.name}"


SPEC = {"id": "x", "captions": {"instagram": "Hello #web"}, "alt": ["a", "b", "c"]}


class TestFacebookPublish(unittest.TestCase):
    def dry(self, kind, n=3):
        out = io.StringIO()
        http = Http(dry_run=True, out=out)
        res = facebook.publish(http, SPEC, FakeAssets(kind, n))
        return res, out.getvalue()

    def test_multi_photo_post(self):
        res, log = self.dry("carousel")
        self.assertEqual(log.count("/photos"), 3)
        self.assertIn('"published": false', log)
        self.assertIn("/feed", log)
        self.assertIn("attached_media", log)
        self.assertEqual(res["id"], "DRY-POST")

    def test_single_photo(self):
        res, log = self.dry("carousel", 1)
        self.assertNotIn("/feed", log)
        self.assertIn('"published": true', log)

    def test_reel(self):
        res, log = self.dry("video")
        self.assertIn('"upload_phase": "start"', log)
        self.assertIn("rupload.facebook.com/video-upload", log)
        self.assertIn('"video_state": "PUBLISHED"', log)
        self.assertNotIn("<FB_PAGE_TOKEN>\"", log.replace("Bearer ***", ""))

    def test_caption_falls_back_to_instagram(self):
        self.assertEqual(facebook.facebook_caption(SPEC)[0], "Hello #web")
        own = dict(SPEC, captions={"instagram": "a", "facebook": "b"})
        self.assertEqual(facebook.facebook_caption(own)[0], "b")


class TestMirror(unittest.TestCase):
    def test_facebook_follows_instagram(self):
        spec = {"schedule": {"instagram": "2026-12-18T19:00:00+11:00", "tiktok": "2026-12-18T19:30:00+11:00"}}
        self.assertEqual(runmod.schedule_of(spec)["facebook"], "2026-12-18T19:00:00+11:00")

    def test_own_slot_wins_and_off_switch(self):
        spec = {"schedule": {"instagram": "2026-12-18T19:00:00+11:00", "facebook": "2026-12-18T20:00:00+11:00"}}
        self.assertEqual(runmod.schedule_of(spec)["facebook"], "2026-12-18T20:00:00+11:00")
        with mock.patch.dict(os.environ, {"FB_MIRROR_INSTAGRAM": "off"}):
            self.assertNotIn("facebook", runmod.schedule_of({"schedule": {"instagram": "2026-12-18T19:00:00+11:00"}}))

    def test_no_instagram_no_facebook(self):
        self.assertNotIn("facebook", runmod.schedule_of({"schedule": {"youtube": "2026-12-18T19:00:00+11:00"}}))


CFG = {"sets": [
    {"keywords": ["AUDIT"], "instagram": {"dmMessage": "Book here.", "commentReply": "Sent you a DM 👋",
                                          "buttons": [{"type": "url", "title": "Book", "url": "https://p/book"}]}},
    {"keywords": ["DATES", "DOGS"], "instagram": {"dmMessage": "Send your address.", "commentReply": "Sent you a DM 👋",
                                                  "buttons": [{"type": "url", "title": "Go", "url": "https://p/audit"}]}},
]}
NOW = datetime(2026, 12, 18, tzinfo=timezone.utc)


class FakePlatform:
    name = "instagram"

    def __init__(self, comments, answered=(), refuse_dm=False):
        self._comments, self.answered, self.refuse = comments, set(answered), refuse_dm
        self.dms, self.publics = [], []

    def posts(self, since):
        return ["p1"]

    def comments(self, post_id):
        return self._comments

    def already_answered(self, cid):
        return cid in self.answered

    def private_reply(self, cid, text):
        if self.refuse:
            raise PublishError("HTTP 403")
        self.dms.append((cid, text))

    def public_reply(self, cid, text):
        self.publics.append((cid, text))


def c(cid, text, days=1, mine=False):
    return {"id": cid, "text": text, "at": NOW - timedelta(days=days), "mine": mine}


class TestReplies(unittest.TestCase):
    def run_it(self, p):
        return replies.answer(p, CFG, NOW, out=lambda *a: None)

    def test_keyword_whole_word_any_case(self):
        p = FakePlatform([c("1", "dates please"), c("2", "auditor here"), c("3", "Love it"), c("4", "DOGS!")])
        self.assertEqual(self.run_it(p), 2)
        self.assertEqual([d[0] for d in p.dms], ["1", "4"])
        self.assertIn("https://p/audit", p.dms[0][1])
        self.assertEqual(p.publics[0], ("1", "Sent you a DM 👋"))

    def test_skips_answered_own_and_old(self):
        p = FakePlatform([c("1", "AUDIT"), c("2", "AUDIT", mine=True), c("3", "AUDIT", days=8)], answered={"1"})
        self.assertEqual(self.run_it(p), 0)

    def test_refused_dm_puts_link_in_public_reply(self):
        p = FakePlatform([c("1", "audit")], refuse_dm=True)
        self.run_it(p)
        self.assertEqual(p.dms, [])
        self.assertIn("https://p/book", p.publics[0][1])

    def test_dry_run_sends_nothing(self):
        out = io.StringIO()
        http = Http(dry_run=True, out=out)
        with mock.patch.dict(os.environ, {"IG_ACCESS_TOKEN": "t", "IG_USER_ID": "1"}):
            ig = replies.Instagram(http)
        self.assertEqual(replies.answer(ig, CFG, NOW, out=lambda *a: None), 0)
        self.assertIn("[dry-run] GET https://graph.instagram.com/", out.getvalue())


if __name__ == "__main__":
    unittest.main()


class TestTrialReel(unittest.TestCase):
    def test_strategy(self):
        from publish import instagram
        self.assertEqual(instagram.trial_strategy({"data": {"trialReel": True}}), "SS_PERFORMANCE")
        self.assertEqual(instagram.trial_strategy({"data": {"trialReel": "manual"}}), "MANUAL")
        self.assertIsNone(instagram.trial_strategy({"data": {}}))

    def test_container_body(self):
        from publish import instagram
        out = io.StringIO()
        ig = instagram.Instagram(Http(dry_run=True, out=out))
        ig.post_reel("cap", video_url="https://pages/v.mp4", mode="url", trial="SS_PERFORMANCE")
        self.assertIn('"graduation_strategy": "SS_PERFORMANCE"', out.getvalue())
        self.assertNotIn("share_to_feed", out.getvalue())
