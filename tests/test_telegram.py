import unittest

from publish import telegram


class FakeBot(telegram.Bot):
    def __init__(self, updates=None):
        self.calls = []
        self.updates = updates or []
        super().__init__("123:SECRET", post=self._post, sleep=lambda s: None)

    def _post(self, url, payload, timeout):
        method = url.rsplit("/", 1)[1]
        self.calls.append((method, payload))
        if method == "getUpdates":
            return 200, {"ok": True, "result": [] if "offset" in payload else self.updates}
        return 200, {"ok": True, "result": {}}

    def methods(self):
        return [m for m, _ in self.calls]


class FakeGitHub:
    def __init__(self, state="success", merged=False, open_=True, ref="week/2026-12-14"):
        self.state, self.merged_flag, self.open_, self.ref = state, merged, open_, ref
        self.merged, self.comments = [], []

    def pr(self, n):
        return {"merged": self.merged_flag, "state": "open" if self.open_ else "closed", "head": {"sha": "abc", "ref": self.ref}}

    def preview_state(self, sha):
        return self.state

    def merge(self, n, sha):
        self.merged.append((n, sha))

    def set_hold(self, n, on):
        pass

    def comment(self, n, body):
        self.comments.append(n)

    def feedback_issue(self):
        return 12

    def preview_summary(self, n):
        return {"posts": [{"id": "a", "status": "PASS", "images": ["https://i/1.jpg"], "caption": "hi"}]}

    def open_prs(self):
        return [{"number": 7, "title": "Posts", "html_url": "https://x/7", "user": {"login": "a"}, "head": {"ref": "week/2026-12-14"}},
                {"number": 8, "title": "Code", "html_url": "https://x/8", "user": {"login": "a"}, "head": {"ref": "fix"}}]


def tap(data, chat=42):
    return {"update_id": 5, "callback_query": {"id": "cb", "data": data, "message": {"chat": {"id": chat}}}}


class TestNotify(unittest.TestCase):
    def test_album_and_buttons(self):
        bot = FakeBot()
        summary = {"posts": [
            {"id": "a", "format": "stat-carousel", "status": "PASS", "schedule": {"instagram": "2026-12-08T08:00"},
             "caption": "hi", "images": ["https://i/1.jpg", "https://i/2.jpg"], "video": ""},
            {"id": "b", "format": "stat-video", "status": "PASS", "schedule": {}, "caption": "",
             "images": ["https://i/c.jpg"], "video": "https://i/v.mp4"}]}
        telegram.notify(bot, "42", 9, summary, "https://github.com/r/pull/9")
        self.assertEqual(bot.methods(), ["sendMessage", "sendMediaGroup", "sendMessage", "sendVideo", "sendMessage"])
        kb = bot.calls[-1][1]["reply_markup"]["inline_keyboard"]
        self.assertEqual(kb[0][0]["callback_data"], "approve:9")

    def test_failed_batch_has_no_approve_button(self):
        bot = FakeBot()
        telegram.notify(bot, "42", 9, {"posts": [{"id": "a", "status": "FAIL", "images": []}]}, "u")
        self.assertNotIn("approve:9", str(bot.calls[-1][1]))

    def test_each_platform_caption_shown(self):
        bot = FakeBot()
        post = {"id": "a", "status": "PASS", "images": ["https://i/1.jpg"],
                "captions": {"instagram": "same", "tiktok": "same", "linkedin": "longer one"}}
        telegram.notify(bot, "42", 9, {"posts": [post]})
        texts = [p.get("text", "") for m, p in bot.calls if m == "sendMessage"]
        self.assertTrue(any(t.startswith("Instagram / TikTok caption") for t in texts))
        self.assertTrue(any(t.startswith("LinkedIn caption") and "longer one" in t for t in texts))


class TestPoll(unittest.TestCase):
    def test_approve_merges(self):
        bot, gh = FakeBot([tap("approve:9")]), FakeGitHub()
        telegram.poll(bot, gh, "42")
        self.assertEqual(gh.merged, [(9, "abc")])
        self.assertEqual(bot.calls[-1], ("getUpdates", {"offset": 6, "timeout": 0}))

    def test_code_pr_cannot_be_approved(self):
        bot, gh = FakeBot([tap("approve:9")]), FakeGitHub(ref="video-story")
        telegram.poll(bot, gh, "42")
        self.assertEqual(gh.merged, [])
        self.assertIn("isn't a batch", str(bot.calls))

    def test_other_chat_cannot_approve(self):
        bot, gh = FakeBot([tap("approve:9", chat=99)]), FakeGitHub()
        telegram.poll(bot, gh, "42")
        self.assertEqual(gh.merged, [])

    def test_failed_checks_block_merge(self):
        bot, gh = FakeBot([tap("approve:9")]), FakeGitHub(state="failure")
        telegram.poll(bot, gh, "42")
        self.assertEqual(gh.merged, [])
        self.assertIn("can't be approved", str(bot.calls))

    def test_hold_does_not_merge(self):
        bot, gh = FakeBot([tap("hold:9")]), FakeGitHub()
        telegram.poll(bot, gh, "42")
        self.assertEqual(gh.merged, [])

    def test_pending_resends_full_batch(self):
        bot = FakeBot([{"update_id": 1, "message": {"chat": {"id": 42}, "text": "/pending"}}])
        telegram.poll(bot, FakeGitHub(), "42")
        self.assertIn("sendPhoto", bot.methods())
        self.assertIn("approve:7", str(bot.calls))
        self.assertNotIn("approve:8", str(bot.calls))

    def test_reply_to_post_saved_as_feedback(self):
        msg = {"chat": {"id": 42}, "text": "Make the hook bigger",
               "reply_to_message": {"caption": "2026-12-08-pennycress-house (redesign-carousel)\nInstagram: x"}}
        bot, gh = FakeBot([{"update_id": 1, "message": msg}]), FakeGitHub()
        telegram.poll(bot, gh, "42")
        self.assertEqual(gh.comments, [12])
        self.assertIn("2026-12-08-pennycress-house", bot.calls[1][1]["text"])
        self.assertEqual(gh.merged, [])

    def test_setup_mode_replies_with_chat_id(self):
        bot = FakeBot([{"update_id": 1, "message": {"chat": {"id": 555}, "text": "/start"}}])
        telegram.poll(bot, None, None)
        self.assertIn("555", bot.calls[1][1]["text"])

    def test_rate_limit_waits_and_retries(self):
        replies = [(429, {"ok": False, "parameters": {"retry_after": 3}}), (200, {"ok": True, "result": 1})]
        waits = []
        bot = telegram.Bot("1:X", post=lambda u, p, t: replies.pop(0), sleep=waits.append)
        self.assertEqual(bot.call("sendMessage", {}), 1)
        self.assertEqual(waits, [3.5])

    def test_token_never_in_errors(self):
        bot = telegram.Bot("123:SECRET", post=lambda u, p, t: (401, {"ok": False, "description": "bad 123:SECRET"}))
        with self.assertRaises(telegram.TelegramError) as e:
            bot.call("getMe", {})
        self.assertNotIn("SECRET", str(e.exception))


if __name__ == "__main__":
    unittest.main()


class FakeResp:
    def __init__(self, data, code=200):
        self.data, self.status_code = data, code

    def json(self):
        return self.data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise telegram.requests.HTTPError(response=self)


class FakeSession:
    def __init__(self):
        self.headers, self.urls = {}, []

    def get(self, url, timeout):
        self.urls.append(url)
        ok = url.startswith("https://api.github.com/repos/o/r/issues?")
        return FakeResp([] if ok else {}, 200 if ok else 404)

    def post(self, url, timeout, json=None):
        self.urls.append(url)
        return FakeResp({"number": 3})


class TestFeedbackIssue(unittest.TestCase):
    def test_finds_or_creates_issue_on_the_right_paths(self):
        sess = FakeSession()
        gh = telegram.GitHub("o/r", "t", session=sess)
        self.assertEqual(gh.feedback_issue(), 3)
        self.assertEqual(sess.urls[1], "https://api.github.com/repos/o/r/issues")


class AutoGitHub(FakeGitHub):
    def __init__(self, done_hours_ago=25, labels=(), draft=False, state="success", ref="week/2026-12-14"):
        super().__init__(state=state, ref=ref)
        from datetime import datetime, timedelta, timezone
        self.now = datetime(2026, 12, 18, 0, 0, tzinfo=timezone.utc)
        self.done = self.now - timedelta(hours=done_hours_ago)
        self.labels, self.draft, self.holds = list(labels), draft, []

    def open_prs(self):
        return [{"number": 64, "title": "Posts", "draft": self.draft, "labels": [{"name": n} for n in self.labels],
                 "head": {"ref": self.ref, "sha": "abc"}}]

    def preview_check(self, sha):
        return self.state, (self.done if self.state == "success" else None)

    def set_hold(self, n, on):
        self.holds.append((n, on))


class TestAutoApprove(unittest.TestCase):
    def run_poll(self, gh, updates=None):
        bot = FakeBot(updates)
        telegram.poll(bot, gh, "42", now=gh.now)
        return bot

    def test_merges_after_24_hours(self):
        gh = AutoGitHub(done_hours_ago=25)
        bot = self.run_poll(gh)
        self.assertEqual(gh.merged, [(64, "abc")])
        self.assertIn("posted automatically", str(bot.calls))

    def test_waits_before_24_hours(self):
        gh = AutoGitHub(done_hours_ago=23)
        self.run_poll(gh)
        self.assertEqual(gh.merged, [])

    def test_hold_label_blocks(self):
        gh = AutoGitHub(labels=["on-hold"])
        self.run_poll(gh)
        self.assertEqual(gh.merged, [])

    def test_hold_tap_sets_label(self):
        gh = AutoGitHub(done_hours_ago=1)
        self.run_poll(gh, [tap("hold:64")])
        self.assertEqual(gh.holds, [(64, True)])

    def test_failed_checks_never_auto_merge(self):
        gh = AutoGitHub(state="failure")
        self.run_poll(gh)
        self.assertEqual(gh.merged, [])

    def test_code_and_draft_prs_skipped(self):
        for gh in (AutoGitHub(ref="fix"), AutoGitHub(draft=True)):
            self.run_poll(gh)
            self.assertEqual(gh.merged, [])

    def test_off_switch(self):
        import os
        os.environ["AUTO_APPROVE_HOURS"] = "off"
        try:
            gh = AutoGitHub()
            self.run_poll(gh)
            self.assertEqual(gh.merged, [])
        finally:
            del os.environ["AUTO_APPROVE_HOURS"]
