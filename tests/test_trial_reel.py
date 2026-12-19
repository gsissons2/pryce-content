"""Trial Reel fallback: when Instagram refuses trial_params, post once as a normal off-grid Reel."""
import contextlib
import io

import requests

from publish import instagram, run as runmod
from publish.common import PublishError, UncertainError
from tests import test_publish as tp

R, http, make_spec, make_assets = tp.R, tp.http, tp.make_spec, tp.make_assets
TRIAL_NO = R(400, {"error": {"message": "(#100) The account is not eligible for trial reels (trial_params)", "code": 100}})
OK = {"id": "REEL", "uri": "https://rupload.facebook.com/ig-api-upload/v27.0/REEL"}


class TestTrialReel(tp.Base):
    def routes(self, containers, publish=None, status=None):
        self.t.on("GET", r"content_publishing_limit$", R(200, {"data": [{"quota_usage": 1, "config": {"quota_total": 100}}]}))
        self.t.on("POST", r"/1784/media$", *containers)
        self.t.on("POST", r"^https://rupload\.facebook\.com/ig-api-upload/", R(200, {"success": True}))
        self.t.on("GET", r"/REEL$", *(status or [R(200, {"status_code": "FINISHED"})]))
        self.t.on("POST", r"media_publish$", *(publish or [R(200, {"id": "M2"})]))
        self.t.on("GET", r"/M2$", R(200, {"permalink": "https://www.instagram.com/reel/xyz/"}))

    def spec(self, **data):
        return make_spec(fmt="story-video", data=dict({"trialReel": True}, **data))

    def post(self, spec=None):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            res = instagram.publish(http(), spec or self.spec(), make_assets(self.tmp, "video"))
        return res, out.getvalue()

    def bodies(self):
        return [c["json"] for c in self.t.find("POST", r"/1784/media$")]

    def test_trial_accepted_is_recorded(self):
        self.routes([R(200, OK)])
        res, _ = self.post()
        self.assertEqual(self.bodies()[0]["trial_params"], {"graduation_strategy": "SS_PERFORMANCE"})
        self.assertNotIn("share_to_feed", self.bodies()[0])
        self.assertEqual(res["trial"], "on")
        self.assertEqual(res["warnings"], [])

    def test_container_refused_retries_once_off_grid(self):
        self.routes([TRIAL_NO, R(200, OK)])
        res, log = self.post()
        first, second = self.bodies()  # exactly two: no video_url try with the trial still on
        self.assertIn("trial_params", first)
        self.assertNotIn("trial_params", second)
        self.assertIs(second["share_to_feed"], False)
        self.assertEqual(second["upload_type"], "resumable")
        self.assertEqual(len(self.t.find("POST", r"media_publish$")), 1)
        self.assertEqual(res["trial"], "refused")
        self.assertEqual(res["id"], "M2")
        self.assertEqual(log.count("Trial Reel refused"), 1)
        self.assertTrue(any("Trial Reel refused" in w for w in res["warnings"]))

    def test_publish_refused_retries_with_a_new_container(self):
        self.routes([R(200, OK), R(200, OK)],
                    publish=[R(400, {"error": {"message": "Trial reels are not available for this account"}}), R(200, {"id": "M2"})])
        res, _ = self.post()
        self.assertEqual(len(self.bodies()), 2)
        self.assertNotIn("trial_params", self.bodies()[1])
        self.assertEqual(len(self.t.find("POST", r"media_publish$")), 2)
        self.assertEqual(res["trial"], "refused")

    def test_container_error_status_naming_trial_retries(self):
        self.routes([R(200, OK), R(200, OK)],
                    status=[R(200, {"status_code": "ERROR", "status": "Error: trial_params not allowed"}),
                            R(200, {"status_code": "FINISHED"})])
        res, _ = self.post()
        self.assertEqual(res["trial"], "refused")
        self.assertEqual(len(self.t.find("POST", r"media_publish$")), 1)

    def test_fallback_failing_is_a_plain_failure(self):
        self.routes([TRIAL_NO, R(400, {"error": {"message": "Invalid parameter"}})])
        with self.assertRaises(PublishError):
            self.post()
        # the trial try, then the normal Reel's own resumable and video_url tries; nothing after that
        self.assertEqual(len(self.bodies()), 3)
        self.assertEqual(sum("trial_params" in b for b in self.bodies()), 1)
        self.assertFalse(self.t.find("POST", r"media_publish$"))

    def test_unrelated_error_is_not_retried(self):
        self.routes([R(200, OK)], status=[R(200, {"status_code": "ERROR", "status": "Error: video codec not supported"})])
        with self.assertRaisesRegex(PublishError, "codec"):
            self.post()
        self.assertEqual(len(self.bodies()), 1)
        self.assertFalse(self.t.find("POST", r"media_publish$"))

    def test_unrelated_publish_error_is_not_retried(self):
        self.routes([R(200, OK)], publish=[R(400, {"error": {"message": "Media ID is not available"}})])
        with self.assertRaises(PublishError):
            self.post()
        self.assertEqual(len(self.bodies()), 1)
        self.assertEqual(len(self.t.find("POST", r"media_publish$")), 1)

    def test_uncertain_publish_never_posts_again(self):
        def boom(kw):
            raise requests.exceptions.ReadTimeout("slow")
        self.routes([R(200, OK)], publish=[boom])
        with self.assertRaises(UncertainError):
            self.post()
        self.assertEqual(len(self.bodies()), 1)
        self.assertEqual(len(self.t.find("POST", r"media_publish$")), 1)

    def test_server_error_on_publish_naming_trial_is_still_uncertain(self):
        self.routes([R(200, OK)], publish=[R(500, {"error": {"message": "trial_params: unexpected error"}})])
        with self.assertRaises(UncertainError):
            self.post()
        self.assertEqual(len(self.t.find("POST", r"media_publish$")), 1)

    def test_no_trial_asked_means_no_retry(self):
        self.routes([TRIAL_NO, R(200, OK)])
        res, log = self.post(make_spec(fmt="story-video"))
        # only the usual resumable -> video_url fallback, on the grid as asked
        self.assertEqual(len(self.bodies()), 2)
        self.assertIs(self.bodies()[1]["share_to_feed"], True)
        self.assertNotIn("trial", res)
        self.assertNotIn("Trial Reel refused", log)

    def test_refusal_lands_in_published(self):
        spec = self.spec()
        runmod.record_success(spec, "instagram", {"id": "M2", "url": "u", "trial": "refused", "warnings": ["w"]}, tp.NOW)
        self.assertEqual(spec["published"]["instagram"]["trial"], "refused")
        self.assertNotIn("warnings", spec["published"]["instagram"])
