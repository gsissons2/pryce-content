import os
import unittest
from unittest import mock

from publish import instagram, metaauth

PAGE, IG = metaauth.EXPECTED_PAGE_ID, metaauth.EXPECTED_IG_ID
KEYS = ("FB_USER_TOKEN", "FB_PAGE_ID", "FB_PAGE_TOKEN", "IG_USER_ID", "IG_ACCESS_TOKEN", "IG_HOST",
        "SWIPE_TOKEN", "SWIPE_IG_USER_ID")


class Resp:
    def __init__(self, status, body):
        self.status_code, self._body = status, body

    def json(self):
        return self._body


class Session:
    def __init__(self, resp):
        self.resp, self.calls = resp, []

    def get(self, url, headers=None, params=None, timeout=None):
        self.calls.append((url, headers, params))
        return self.resp


def row(page=PAGE, ig=IG, user="madebypryce", token="EAApage"):
    return {"id": page, "name": "Pryce Digital", "access_token": token,
            "instagram_business_account": {"id": ig, "username": user}}


class TestMetaAuth(unittest.TestCase):
    def setUp(self):
        self.env = mock.patch.dict(os.environ, {k: "" for k in KEYS} | {"FB_USER_TOKEN": "EAAuser"})
        self.env.start()

    def tearDown(self):
        self.env.stop()

    def test_fills_page_and_instagram(self):
        s = Session(Resp(200, {"data": [row()]}))
        res = metaauth.setup(session=s, out=lambda *_: None)
        self.assertEqual(res["page_id"], PAGE)
        self.assertEqual(os.environ["FB_PAGE_TOKEN"], "EAApage")
        self.assertEqual(os.environ["IG_ACCESS_TOKEN"], "EAApage")
        self.assertEqual(os.environ["IG_USER_ID"], IG)
        self.assertEqual(os.environ["SWIPE_TOKEN"], "EAApage")
        self.assertEqual(instagram.host_for(os.environ["IG_ACCESS_TOKEN"]), instagram.FB_HOST)
        self.assertNotIn("access_token", s.calls[0][2])  # token goes in the header, not the URL

    def test_wrong_page_fills_nothing(self):
        s = Session(Resp(200, {"data": [row(page="999")]}))
        self.assertIsNone(metaauth.setup(session=s, out=lambda *_: None))
        self.assertEqual(os.environ["FB_PAGE_TOKEN"], "")
        self.assertEqual(os.environ["IG_ACCESS_TOKEN"], "")

    def test_wrong_instagram_fills_nothing(self):
        for r in (row(ig="111"), row(user="someoneelse"), {**row(), "instagram_business_account": None}):
            s = Session(Resp(200, {"data": [r]}))
            self.assertIsNone(metaauth.setup(session=s, out=lambda *_: None))
        self.assertEqual(os.environ["IG_ACCESS_TOKEN"], "")

    def test_refused_token(self):
        s = Session(Resp(400, {"error": {"message": "expired"}}))
        msgs = []
        self.assertIsNone(metaauth.setup(session=s, out=msgs.append))
        self.assertIn("expired", msgs[0])

    def test_no_user_token_is_noop(self):
        os.environ["FB_USER_TOKEN"] = ""
        self.assertIsNone(metaauth.setup(session=None, out=lambda *_: None))

    def test_keeps_existing_secrets(self):
        os.environ["IG_ACCESS_TOKEN"] = "IGexisting"
        metaauth.setup(session=Session(Resp(200, {"data": [row()]})), out=lambda *_: None)
        self.assertEqual(os.environ["IG_ACCESS_TOKEN"], "IGexisting")
        self.assertEqual(os.environ["IG_HOST"], "")


class TestHost(unittest.TestCase):
    def test_host_by_token(self):
        with mock.patch.dict(os.environ, {"IG_HOST": ""}):
            self.assertEqual(instagram.host_for("IGQ..."), instagram.HOST)
            self.assertEqual(instagram.host_for("EAA..."), instagram.FB_HOST)


if __name__ == "__main__":
    unittest.main()
