import json
import unittest
from pathlib import Path

from publish import linkintake, telegram
from tests.test_telegram import FakeBot, FakeGitHub

REEL = "https://www.instagram.com/reels/DhHzcfrNRPF/"
SHARE = "https://www.instagram.com/share/GpsPNiCDq"


class TestFindLinks(unittest.TestCase):
    def test_finds_each_platform_once_in_order(self):
        text = (f"look at this {SHARE}, and https://vm.tiktok.com/ZSabc123/ then "
                f"https://youtu.be/dQw4w9WgXcQ?si=x. Again {SHARE}")
        self.assertEqual(linkintake.find_links(text),
                         [SHARE, "https://vm.tiktok.com/ZSabc123/", "https://youtu.be/dQw4w9WgXcQ?si=x"])

    def test_ignores_other_sites_and_lookalikes(self):
        text = "https://example.com/instagram.com/reel/x https://notinstagram.com/reel/abcde https://prycedigital.com"
        self.assertEqual(linkintake.find_links(text), [])
        self.assertEqual(linkintake.platform_of("https://evilyoutube.com/watch?v=dQw4w9WgXcQ"), "")

    def test_plain_text_has_no_links(self):
        self.assertEqual(linkintake.find_links("Make the hook bigger"), [])
        self.assertEqual(linkintake.find_links(""), [])


class TestParse(unittest.TestCase):
    def test_instagram_forms_share_one_canonical(self):
        for url in (REEL, "https://www.instagram.com/reel/DhHzcfrNRPF/?igsh=abc",
                    "https://instagram.com/chase.h.ai/reel/DhHzcfrNRPF"):
            got = linkintake.parse(url)
            self.assertEqual((got["id"], got["url"]), ("DhHzcfrNRPF", "https://www.instagram.com/reel/DhHzcfrNRPF/"))
        self.assertEqual(linkintake.parse("https://www.instagram.com/p/Cabc_12-x/")["url"],
                         "https://www.instagram.com/p/Cabc_12-x/")

    def test_share_links_and_profiles_need_resolving(self):
        for url in (SHARE, "https://www.instagram.com/share/reel/BAabc", "https://www.instagram.com/chase.h.ai/",
                    "https://vm.tiktok.com/ZSabc123/", "https://www.tiktok.com/t/ZTabc/"):
            self.assertIsNone(linkintake.parse(url), url)

    def test_tiktok(self):
        got = linkintake.parse("https://www.tiktok.com/@some.one/video/7330363782834752774?lang=en&q=1")
        self.assertEqual(got, {"platform": "tiktok", "id": "7330363782834752774", "kind": "video",
                               "url": "https://www.tiktok.com/@some.one/video/7330363782834752774"})
        self.assertEqual(linkintake.parse("https://www.tiktok.com/@a/photo/123")["kind"], "photo")

    def test_youtube_forms(self):
        self.assertEqual(linkintake.parse("https://youtu.be/dQw4w9WgXcQ?si=abc")["url"],
                         "https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        self.assertEqual(linkintake.parse("https://m.youtube.com/watch?feature=share&v=dQw4w9WgXcQ")["id"], "dQw4w9WgXcQ")
        short = linkintake.parse("https://youtube.com/shorts/WFMqJhwcZ0Y?feature=share")
        self.assertEqual((short["kind"], short["url"]), ("short", "https://www.youtube.com/shorts/WFMqJhwcZ0Y"))
        self.assertIsNone(linkintake.parse("https://www.youtube.com/@somechannel"))


def hops(table):
    seen = []

    def location(url):
        seen.append(url)
        return table[url]
    return location, seen


class TestResolve(unittest.TestCase):
    def test_canonical_link_needs_no_request(self):
        location, seen = hops({})
        got = linkintake.resolve(REEL + "?igsh=1", location)
        self.assertEqual((got["platform"], got["id"], got["source"]), ("instagram", "DhHzcfrNRPF", REEL + "?igsh=1"))
        self.assertEqual(seen, [])

    def test_instagram_share_follows_redirect(self):
        location, seen = hops({SHARE: (302, "/reel/DhHzcfrNRPF/?igsh=zzz")})
        got = linkintake.resolve(SHARE, location)
        self.assertEqual(got["url"], "https://www.instagram.com/reel/DhHzcfrNRPF/")
        self.assertEqual(got["source"], SHARE)
        self.assertEqual(seen, [SHARE])

    def test_tiktok_short_link_two_hops(self):
        location, _ = hops({"https://vm.tiktok.com/ZSabc/": (301, "https://www.tiktok.com/t/ZSabc/"),
                            "https://www.tiktok.com/t/ZSabc/": (302, "https://www.tiktok.com/@a.b/video/12345?_r=1")})
        self.assertEqual(linkintake.resolve("https://vm.tiktok.com/ZSabc/", location)["url"],
                         "https://www.tiktok.com/@a.b/video/12345")

    def test_login_page_naming_the_post_is_enough(self):
        location, _ = hops({SHARE: (302, "https://www.instagram.com/accounts/login/?next=%2Freel%2FDhHzcfrNRPF%2F")})
        self.assertEqual(linkintake.resolve(SHARE, location)["id"], "DhHzcfrNRPF")

    def test_login_wall_stops_with_the_reason(self):
        location, seen = hops({SHARE: (302, "https://www.instagram.com/accounts/login/")})
        with self.assertRaises(linkintake.Declined) as e:
            linkintake.resolve(SHARE, location)
        self.assertIn("asked for a login", str(e.exception))
        self.assertEqual(seen, [SHARE])  # one try, no going round it

    def test_share_page_that_names_its_post(self):
        page = '<html><head><meta property="og:url" content="https://www.instagram.com/chase.h.ai/reel/DhHzcfrNRPF/" /></head>'
        target = linkintake.page_target(page, SHARE)
        self.assertEqual(linkintake.parse(target)["id"], "DhHzcfrNRPF")
        self.assertEqual(linkintake.page_target('<link rel="canonical" href="https://www.instagram.com/" />', SHARE), "")
        self.assertEqual(linkintake.page_target('x "url":"https:\\/\\/www.instagram.com\\/reel\\/DhHzcfrNRPF\\/" y', SHARE),
                         "https://www.instagram.com/reel/DhHzcfrNRPF/")
        two = "instagram.com/reel/AAAAAAA/ instagram.com/p/BBBBBBB/"
        self.assertEqual(linkintake.page_target(two, SHARE), "")
        with self.assertRaises(linkintake.Declined) as e:
            linkintake.resolve(SHARE, hops({SHARE: (200, "")})[0])
        self.assertIn("Copy link", str(e.exception))
        self.assertEqual(linkintake.resolve(SHARE, hops({SHARE: (200, target)})[0])["url"],
                         "https://www.instagram.com/reel/DhHzcfrNRPF/")

    def test_rate_limit_and_missing(self):
        with self.assertRaises(linkintake.Declined) as e:
            linkintake.resolve(SHARE, hops({SHARE: (429, "")})[0])
        self.assertIn("429", str(e.exception))
        with self.assertRaises(linkintake.Declined) as e:
            linkintake.resolve(SHARE, hops({SHARE: (404, "")})[0])
        self.assertIn("HTTP 404", str(e.exception))

    def test_profile_and_other_sites_refused(self):
        with self.assertRaises(linkintake.Declined):
            linkintake.resolve("https://www.instagram.com/chase.h.ai/", hops({"https://www.instagram.com/chase.h.ai/": (200, "")})[0])
        with self.assertRaises(linkintake.Declined):
            linkintake.resolve("https://example.com/x", hops({})[0])


class TestFetchHelpers(unittest.TestCase):
    def test_login_error_is_reported_plainly_not_worked_around(self):
        err = ("ERROR: [Instagram] DhHzcfrNRPF: Requested content is not available, rate-limit reached or login "
               "required. Use --cookies, --cookies-from-browser, --username and --password, or --netrc (instagram) "
               "to provide account credentials")
        msg = linkintake.explain(err, "Instagram")
        self.assertTrue(msg.startswith("Instagram asked for a login"))
        self.assertNotIn("--cookies", msg)

    def test_ytdlp_failure_raises_declined(self):
        class R:
            returncode, stderr, stdout = 1, "ERROR: [youtube] abc: Sign in to confirm you're not a bot.", ""
        with self.assertRaises(linkintake.Declined) as e:
            linkintake.fetch_ytdlp({"platform": "youtube", "url": "u"}, Path("."), run=lambda *a, **k: R())
        self.assertIn("YouTube asked for a login", str(e.exception))

    def test_meta_per_platform(self):
        ig = linkintake.meta_from_ytdlp({"channel": "chase.h.ai", "uploader": "Chase", "uploader_id": "123",
                                         "timestamp": 1797595200, "description": "Comment CONTENT", "like_count": 10,
                                         "comment_count": 2, "duration": 66.4}, "instagram")
        self.assertEqual((ig["author"], ig["postedAt"][:10], ig["durationSecs"]), ("chase.h.ai", "2026-12-18", 66.4))
        self.assertEqual(ig["counts"], {"likes": 10, "comments": 2, "views": None, "shares": None, "saves": None})
        yt = linkintake.meta_from_ytdlp({"uploader_id": "@studio", "channel": "Studio", "title": "T", "description": "D",
                                         "upload_date": "20260102", "view_count": 5}, "youtube")
        self.assertEqual((yt["author"], yt["caption"], yt["postedAt"]), ("studio", "T\n\nD", "2026-01-02"))
        tt = linkintake.meta_from_ytdlp({"uploader": "a.b", "channel": "A B", "repost_count": 7}, "tiktok")
        self.assertEqual((tt["author"], tt["counts"]["shares"]), ("a.b", 7))

    def test_embed_page(self):
        page = ('<span class="UsernameText">chase.h.ai</span><div class="SocialProof"><a href="#">1,234 likes</a></div>'
                '<img class="EmbeddedMediaImage" alt="x" src="https://cdn.example/i.jpg?a=1&amp;b=2">'
                '<div class="Caption"><a class="CaptionUsername" href="#">chase.h.ai</a>Comment CONTENT and I&#x2019;ll DM you'
                '<br />second line<div class="CaptionComments">view all</div></div>'
                '<script>x({"contextJSON":"{\\"video_url\\":\\"https:\\\\/\\\\/cdn.example\\\\/v.mp4?x=1\\\\u0026y=2\\"}"})</script>')
        got = linkintake.parse_embed(page)
        self.assertEqual(got["author"], "chase.h.ai")
        self.assertEqual(got["caption"], "Comment CONTENT and I\u2019ll DM you\nsecond line")
        self.assertEqual(got["counts"]["likes"], 1234)
        self.assertEqual(got["image"], "https://cdn.example/i.jpg?a=1&b=2")
        self.assertEqual(got["video"], "https://cdn.example/v.mp4?x=1&y=2")

    def test_apify_items(self):
        meta, video, images = linkintake.meta_from_apify(
            {"ownerUsername": "a", "caption": "c", "likesCount": 3, "commentsCount": 1, "videoPlayCount": 99,
             "videoUrl": "https://v", "timestamp": "2026-12-18T00:00:00.000Z", "videoDuration": 66.4}, "instagram")
        self.assertEqual((meta["author"], meta["counts"]["views"], video, meta["durationSecs"]), ("a", 99, "https://v", 66.4))
        meta, video, _ = linkintake.meta_from_apify(
            {"authorMeta": {"name": "b"}, "text": "t", "diggCount": 5, "shareCount": 2, "playCount": 50,
             "mediaUrls": ["https://m"], "videoMeta": {"duration": 12}}, "tiktok")
        self.assertEqual((meta["author"], meta["counts"]["shares"], video), ("b", 2, "https://m"))
        self.assertEqual(linkintake.apify_input({"platform": "instagram", "url": REEL})["directUrls"], [REEL])


class TestFrames(unittest.TestCase):
    def test_one_frame_every_two_and_a_half_seconds_from_zero(self):
        times, every = linkintake.frame_times(66.4)
        self.assertEqual((times[:3], times[-1], len(times), every), ([0.0, 2.5, 5.0], 65.0, 27, 2.5))

    def test_long_video_widens_the_gap(self):
        times, every = linkintake.frame_times(900)
        self.assertEqual(every, 10.0)
        self.assertLessEqual(len(times), linkintake.MAX_FRAMES)

    def test_stamp(self):
        self.assertEqual([linkintake.stamp(t) for t in (0, 2.5, 65, 72.5, 600)], ["0:00", "0:02.5", "1:05", "1:12.5", "10:00"])

    def test_sheet_is_1500_wide_and_low_res(self):
        import tempfile
        from PIL import Image
        with tempfile.TemporaryDirectory() as td:
            tiles = []
            for k in range(7):
                p = Path(td) / f"{k}.jpg"
                Image.new("RGB", (300, 533), (k * 30, 80, 120)).save(p)
                tiles.append((linkintake.stamp(k * 2.5), p))
            out = linkintake.sheet(tiles, Path(td) / "sheet.jpg", 5, 300)
            with Image.open(out) as im:
                self.assertEqual(im.size, (1500, 1066))


def record(**over):
    rec = {"slug": "2026-12-19-instagram-DhHzcfrNRPF", "url": "https://www.instagram.com/reel/DhHzcfrNRPF/",
           "sourceUrl": SHARE, "platform": "instagram", "id": "DhHzcfrNRPF", "kind": "reel", "provider": "yt-dlp",
           "note": "look at the hook", "fetchedAt": "2026-12-19T10:00:00Z", "author": "chase.h.ai", "authorName": "Chase",
           "postedAt": "2026-12-18T01:00:00Z",
           "caption": "Comment CONTENT and I\u2019ll DM you how to get my full AI content workflow\n\n#ai",
           "counts": {"likes": 1234, "comments": 56, "views": None, "shares": None, "saves": None}, "durationSecs": 66.4,
           "pace": {"seconds": 66.4, "cuts": 21, "cutsInFirst3s": 2, "avgShotSecs": 3.02, "longestShotSecs": 8.1,
                    "cutTimes": [1.2, 2.5, 65.0]},
           "transcript": {"model": "faster-whisper small", "language": "en",
                          "segments": [{"start": 0.0, "end": 2.4, "text": "This is the hook."},
                                       {"start": 62.5, "end": 66.0, "text": "Comment content."}]},
           "sheets": [{"file": "first.jpg", "label": "The frame at 0 s", "url": "https://raw.githubusercontent.com/gsissons2/pryce-content/media/links/x/first.jpg?v=1"},
                      {"file": "sheet-1.jpg", "label": "Whole video", "url": "https://raw.githubusercontent.com/gsissons2/pryce-content/media/links/x/sheet-1.jpg?v=2"}]}
    rec.update(over)
    return rec


class TestIssue(unittest.TestCase):
    def test_title_handle_and_first_60_chars(self):
        title = linkintake.issue_title(record())
        self.assertEqual(title, "Link: @chase.h.ai, Comment CONTENT and I\u2019ll DM you how to get my full AI conten\u2026")
        self.assertEqual(len(title.split(", ", 1)[1].rstrip("\u2026")), 60)
        self.assertEqual(linkintake.issue_title(record(caption="Short one")), "Link: @chase.h.ai, Short one")
        self.assertEqual(linkintake.issue_title(record(caption="", author="")), "Link: @unknown, (no caption)")

    def test_body_has_counts_caption_pace_transcript_and_sheets(self):
        body = linkintake.issue_body(record())
        self.assertIn("| 1,234 | 56 | not shown | not shown | not shown |", body)
        self.assertIn("| 66.4 s | 21 | 2 | 3.02 s | 8.1 s |", body)
        self.assertIn("Cuts at: 0:01.2, 0:02.5, 1:05", body)
        self.assertIn("> Comment CONTENT and I\u2019ll DM you how to get my full AI content workflow\n> \n> #ai", body)
        self.assertIn("`0:00` This is the hook.", body)
        self.assertIn("`1:02.5` Comment content.", body)
        self.assertIn('<img src="https://raw.githubusercontent.com/gsissons2/pryce-content/media/links/x/sheet-1.jpg?v=2"', body)
        self.assertIn("Graham's note: look at the hook", body)
        self.assertIn("posted 2026-12-18 01:00 UTC, 66.4 s", body)
        self.assertIn("never be re-posted", body)
        self.assertIn("data/links/2026-12-19-instagram-DhHzcfrNRPF.json", body)

    def test_long_transcript_is_cut_to_fit_github(self):
        segs = [{"start": float(k), "end": k + 1.0, "text": "word " * 40} for k in range(600)]
        body = linkintake.issue_body(record(transcript={"model": "m", "language": "en", "segments": segs}))
        self.assertLess(len(body), 65536)
        self.assertIn("Transcript cut here", body)
        self.assertIn("### For Claude", body)

    def test_no_speech_and_image_post(self):
        body = linkintake.issue_body(record(pace={}, durationSecs=None, kind="images", transcript={
            "model": None, "language": None, "segments": [], "note": "Image post, nothing spoken."}))
        self.assertIn("Image post, nothing spoken.", body)
        self.assertNotIn("### Pace", body)

    def test_telegram_lines(self):
        self.assertEqual(linkintake.telegram_line(record()),
                         "Got it: @chase.h.ai, 66 s. Transcript and frames saved for Claude.")
        self.assertEqual(linkintake.telegram_line(None, "Instagram asked for a login"),
                         "Couldn't read that link: Instagram asked for a login.")
        self.assertIn("Instagram asked for a login", linkintake.failure_body(SHARE, "Instagram asked for a login"))

    def test_record_is_plain_json(self):
        self.assertEqual(json.loads(json.dumps(record()))["id"], "DhHzcfrNRPF")


class LinkGitHub(FakeGitHub):
    def __init__(self, seen=()):
        super().__init__()
        self.seen, self.dispatched = set(seen), []

    def link_keys(self):
        return set(self.seen)

    def dispatch_link(self, url, key, note=""):
        self.dispatched.append((url, key, note))
        self.seen.add(key)


def message(text, chat=42, mid=77):
    return {"update_id": 1, "message": {"message_id": mid, "chat": {"id": chat}, "text": text}}


class TestTelegramEntry(unittest.TestCase):
    def test_link_starts_the_reader_and_is_not_feedback(self):
        bot, gh = FakeBot([message(f"{SHARE} love this hook")]), LinkGitHub()
        telegram.poll(bot, gh, "42")
        self.assertEqual(gh.dispatched, [(SHARE, "tg-77-0", "love this hook")])
        self.assertEqual(gh.comments, [])
        self.assertTrue(bot.calls[1][1]["text"].startswith("Reading it now"))

    def test_several_links_several_runs(self):
        bot, gh = FakeBot([message(f"{SHARE}\nhttps://youtu.be/dQw4w9WgXcQ\nhttps://vm.tiktok.com/ZSabc/")]), LinkGitHub()
        telegram.poll(bot, gh, "42")
        self.assertEqual([k for _, k, _ in gh.dispatched], ["tg-77-0", "tg-77-1", "tg-77-2"])
        self.assertIn("Reading 3 links now", bot.calls[1][1]["text"])

    def test_same_message_twice_starts_one_run(self):
        gh = LinkGitHub()
        telegram.poll(FakeBot([message(SHARE)]), gh, "42")
        bot = FakeBot([message(SHARE)])  # Telegram hands the same message over again
        telegram.poll(bot, gh, "42")
        self.assertEqual(len(gh.dispatched), 1)
        self.assertNotIn("sendMessage", bot.methods())

    def test_other_chats_are_ignored(self):
        bot, gh = FakeBot([message(SHARE, chat=99)]), LinkGitHub()
        telegram.poll(bot, gh, "42")
        self.assertEqual(gh.dispatched, [])
        self.assertNotIn("sendMessage", bot.methods())

    def test_plain_note_is_still_feedback(self):
        bot, gh = FakeBot([message("Make the hook bigger")]), LinkGitHub()
        telegram.poll(bot, gh, "42")
        self.assertEqual((gh.dispatched, gh.comments), ([], [12]))

    def test_dispatch_call_and_keys_read_from_run_titles(self):
        class Resp:
            def __init__(self, body, status=200):
                self.body, self.status_code = body, status

            def json(self):
                return self.body

        class Session:
            def __init__(self):
                self.headers, self.posts = {}, []

            def get(self, url, timeout):
                assert url.endswith("/actions/workflows/link.yml/runs?per_page=100"), url
                return Resp({"workflow_runs": [{"display_title": "Link reader: https://x tg-5-0"}, {"display_title": "Link reader: y"}]})

            def post(self, url, timeout, json=None):
                self.posts.append((url, json))
                return Resp({}, 204)

        sess = Session()
        gh = telegram.GitHub("o/r", "t", session=sess)
        self.assertEqual(gh.link_keys(), {"tg-5-0"})
        gh.dispatch_link(SHARE, "tg-6-0", "n")
        self.assertEqual(sess.posts, [("https://api.github.com/repos/o/r/actions/workflows/link.yml/dispatches",
                                       {"ref": "main", "inputs": {"url": SHARE, "note": "n", "source": "tg-6-0"}})])


if __name__ == "__main__":
    unittest.main()
