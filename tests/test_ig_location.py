"""Instagram location tag on carousels: location_id from config/locations.json (default Melbourne), on the
CAROUSEL container only; a refused location is retried once without it and never fails the post."""
import contextlib
import io
import itertools
import json

from publish import instagram
from publish.common import PublishError
from publish.http import Http
from tests import test_publish as tp

R, http, make_spec, make_assets = tp.R, tp.http, tp.make_spec, tp.make_assets
MELBOURNE = "116190411724975"
NO_PLACE = R(400, {"error": {"message": "(#100) Param location_id is not a valid location", "code": 100}})


class TestLocationConfig(tp.Base):
    def test_config_has_only_verified_places(self):
        places = {k: v for k, v in json.loads(instagram.LOCATIONS.read_text()).items() if not k.startswith("_")}
        self.assertEqual(places["melbourne"], {"name": "Melbourne, Victoria, Australia", "id": MELBOURNE})
        for k, v in places.items():
            self.assertTrue(v["id"].isdigit(), k)
            self.assertNotIn("brunswick", k.lower())
            self.assertNotIn("brunswick", v["name"].lower())

    def test_default_is_melbourne(self):
        self.assertEqual(instagram.location_for(make_spec()), (MELBOURNE, []))

    def test_named_location(self):
        spec = make_spec(data={"location": "Melbourne"})
        self.assertEqual(instagram.location_for(spec), (MELBOURNE, []))

    def test_unknown_key_falls_back_with_a_warning(self):
        pid, warnings = instagram.location_for(make_spec(data={"location": "atlantis"}))
        self.assertEqual(pid, MELBOURNE)
        self.assertTrue(warnings and "atlantis" in warnings[0])

    def test_off(self):
        for v in (False, None, "", "none"):
            self.assertEqual(instagram.location_for(make_spec(data={"location": v})), (None, []))


class TestCarouselLocation(tp.Base):
    def routes(self, carousel):
        ids = itertools.count(1)
        kids = lambda kw: R(200, {"id": f"c{next(ids)}"})  # noqa: E731
        self.t.on("GET", r"content_publishing_limit$", R(200, {"data": [{"quota_usage": 1, "config": {"quota_total": 100}}]}))
        # children first (one per slide), then the CAROUSEL container answers
        self.t.on("POST", r"/1784/media$", *([kids] * 5 + carousel))
        self.t.on("GET", r"/CAR$", R(200, {"status_code": "FINISHED"}))
        self.t.on("POST", r"media_publish$", R(200, {"id": "M1"}))
        self.t.on("GET", r"/M1$", R(200, {"permalink": "https://www.instagram.com/p/abc/"}))

    def post(self, spec=None):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            res = instagram.publish(http(), spec or make_spec(), make_assets(self.tmp))
        return res, out.getvalue()

    def bodies(self):
        return [c["json"] for c in self.t.find("POST", r"/1784/media$")]

    def test_carousel_container_carries_melbourne(self):
        self.routes([R(200, {"id": "CAR"})])
        res, _ = self.post()
        bodies = self.bodies()
        self.assertEqual(len(bodies), 6)
        for b in bodies[:5]:
            self.assertNotIn("location_id", b)  # children never carry it
        self.assertEqual(bodies[5]["media_type"], "CAROUSEL")
        self.assertEqual(bodies[5]["location_id"], MELBOURNE)
        self.assertEqual(res["warnings"], [])

    def test_refused_location_retries_once_without(self):
        self.routes([NO_PLACE, R(200, {"id": "CAR"})])
        res, log = self.post()
        first, second = self.bodies()[5:]
        self.assertEqual(first["location_id"], MELBOURNE)
        self.assertNotIn("location_id", second)
        self.assertEqual(second["children"], first["children"])
        self.assertEqual(res["id"], "M1")
        self.assertEqual(len(self.t.find("POST", r"media_publish$")), 1)
        self.assertTrue(any("location" in w for w in res["warnings"]))
        self.assertIn("without it", log)

    def test_second_failure_is_a_plain_failure(self):
        self.routes([NO_PLACE, R(400, {"error": {"message": "Invalid parameter"}})])
        with self.assertRaises(PublishError):
            self.post()
        self.assertEqual(len(self.bodies()), 7)  # 5 children, the try with the location, one without; no more
        self.assertEqual(self.t.find("POST", r"media_publish$"), [])

    def test_location_off_sends_none(self):
        self.routes([R(200, {"id": "CAR"})])
        self.post(make_spec(data={"location": False}))
        self.assertNotIn("location_id", self.bodies()[5])

    def test_reels_carry_no_location(self):
        self.t.on("GET", r"content_publishing_limit$", R(200, {"data": [{"quota_usage": 1, "config": {"quota_total": 100}}]}))
        self.t.on("POST", r"/1784/media$", R(200, {"id": "REEL", "uri": "https://rupload.facebook.com/ig-api-upload/v27.0/REEL"}))
        self.t.on("POST", r"^https://rupload\.facebook\.com/ig-api-upload/", R(200, {"success": True}))
        self.t.on("GET", r"/REEL$", R(200, {"status_code": "FINISHED"}))
        self.t.on("POST", r"media_publish$", R(200, {"id": "M1"}))
        self.t.on("GET", r"/M1$", R(200, {"permalink": "https://www.instagram.com/reel/abc/"}))
        with contextlib.redirect_stdout(io.StringIO()):
            instagram.publish(http(), make_spec(fmt="story-video"), make_assets(self.tmp, "video"))
        self.assertNotIn("location_id", self.bodies()[0])

    def test_dry_run_prints_the_location(self):
        out = io.StringIO()
        h = Http(dry_run=True, out=out)
        with contextlib.redirect_stdout(io.StringIO()):
            instagram.publish(h, make_spec(), make_assets(self.tmp))
        self.assertIn(f'"location_id": "{MELBOURNE}"', out.getvalue())
