"""Instagram API with Instagram Login (graph.instagram.com), Standard Access, own account as tester.

Docs: developers.facebook.com/docs/instagram-platform/content-publishing
Carousel: one image container per slide (is_carousel_item), a CAROUSEL container with the
children and caption, wait for FINISHED, then media_publish.
Reel (default, IG_REELS_UPLOAD=resumable): a REELS container with upload_type=resumable, then the
video bytes POSTed to rupload.facebook.com, wait for FINISHED, then media_publish. Meta documents
resumable upload under Facebook Login for Business only, so if Instagram refuses it we fall back to
video_url from Pages in the same attempt (nothing is live yet, so this cannot double post).
IG_REELS_UPLOAD=url skips resumable and always uses video_url.
Location: carousels carry location_id (a Facebook place Page id) from config/locations.json, keyed by the
spec's data.location (default "melbourne"). If Instagram refuses the container with the location, it is
created once more without it and a warning is logged: a location never fails a post.
"""
from __future__ import annotations

import itertools
import json
import os
import re
from datetime import timedelta
from pathlib import Path

from . import accounts, captions
from .common import PermanentError, PublishError, SkipForNow, UncertainError, env, iso, now_utc
from .http import Http

HOST = "https://graph.instagram.com"
FB_HOST = "https://graph.facebook.com"
RUPLOAD = "https://rupload.facebook.com/ig-api-upload"
API_VERSION = os.environ.get("IG_API_VERSION") or "v27.0"
MAX_CAROUSEL_ITEMS = 10      # the IG Media reference says children takes up to 10
POLL_INTERVAL = 15
CAROUSEL_TIMEOUT = 180
VIDEO_TIMEOUT = 600
UPLOAD_TIMEOUT = 900

_dry_ids = itertools.count(1)
LOCATIONS = Path(__file__).resolve().parent.parent / "config" / "locations.json"
DEFAULT_LOCATION = "melbourne"   # where the studio is; the businesses in posts are invented


def location_for(spec: dict) -> tuple[str | None, list[str]]:
    """(Facebook place Page id, warnings) for an Instagram carousel. data.location is a key into
    config/locations.json; absent means melbourne; false, "" or "none" means no tag. An unknown key
    falls back to melbourne with a warning, so a typo never drops the tag or fails the post."""
    key = (spec.get("data") or {}).get("location", DEFAULT_LOCATION)
    if key is False or key is None or str(key).strip().lower() in ("", "none", "off"):
        return None, []
    try:
        places = json.loads(LOCATIONS.read_text())
    except (OSError, ValueError) as e:
        return None, [f"instagram: no location tag (config/locations.json unreadable: {type(e).__name__})"]
    warnings = []
    k = str(key).strip().lower()
    if not isinstance(places.get(k), dict):
        warnings.append(f"instagram: data.location {key!r} is not in config/locations.json, tagged {DEFAULT_LOCATION}")
        k = DEFAULT_LOCATION
    place = places.get(k) or {}
    pid = str(place.get("id") or "").strip()
    return (pid if pid.isdigit() else None), warnings


def host_for(token: str | None) -> str:
    """graph.facebook.com for a Facebook Login (Page) token, else graph.instagram.com.
    Instagram Login tokens start with IG; Facebook ones with EAA."""
    forced = os.environ.get("IG_HOST", "").strip()
    if forced:
        return forced.rstrip("/")
    return FB_HOST if (token or "").startswith("EAA") else HOST


class Instagram:
    def __init__(self, http: Http, user_id: str | None = None, token: str | None = None):
        self.http = http
        self.user_id = user_id or env("IG_USER_ID", http.dry_run)
        self.token = token or env("IG_ACCESS_TOKEN", http.dry_run)
        self.base = f"{host_for(self.token)}/{API_VERSION}"
        self.warnings: list[str] = []

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"}

    def _get(self, path: str, params: dict, what: str, dry: dict) -> dict:
        r = self.http.request("GET", f"{self.base}/{path}", headers=self._headers(), params=params, dry=dry)
        return self.http.check(r, what).json()

    def _post(self, path: str, body: dict, what: str, dry: dict, final: bool = False) -> dict:
        r = self.http.request("POST", f"{self.base}/{path}", headers=self._headers(), json_body=body,
                              final=final, timeout=120, dry=dry)
        return self.http.check(r, what, final=final).json()

    # Limits -------------------------------------------------------------
    def quota(self) -> tuple[int, int]:
        data = self._get(f"{self.user_id}/content_publishing_limit", {"fields": "quota_usage,config"},
                         "Instagram publishing limit",
                         dry={"data": [{"quota_usage": 0, "config": {"quota_total": 100, "quota_duration": 86400}}]})
        row = (data.get("data") or [{}])[0]
        used = int(row.get("quota_usage") or 0)
        total = int((row.get("config") or {}).get("quota_total") or 0)
        return used, total

    def ensure_quota(self):
        used, total = self.quota()
        if total and used >= total:
            raise SkipForNow(f"Instagram daily publishing limit used up ({used} of {total} in the last 24 h)")

    # Steps --------------------------------------------------------------
    def create_container(self, body: dict, what: str) -> str:
        res = self._post(f"{self.user_id}/media", body, f"Create {what} container",
                         dry={"id": f"DRY-CONTAINER-{next(_dry_ids)}"})
        cid = res.get("id")
        if not cid:
            raise PublishError(f"Create {what} container: no id in response {res}")
        return str(cid)

    def wait_ready(self, cid: str, timeout: float, what: str) -> str:
        def check():
            data = self._get(cid, {"fields": "status_code,status"}, f"{what} container status",
                             dry={"status_code": "FINISHED"})
            code = data.get("status_code")
            if code in ("FINISHED", "PUBLISHED"):
                return True, code
            if code in ("ERROR", "EXPIRED"):
                raise PublishError(f"{what} container {cid} is {code}: {data.get('status') or 'no details given'}")
            return False, code
        return self.http.poll(check, interval=POLL_INTERVAL, timeout=timeout, what=f"Instagram {what} processing")

    def publish_container(self, cid: str) -> str:
        res = self._post(f"{self.user_id}/media_publish", {"creation_id": cid}, "Instagram media_publish",
                         dry={"id": "DRY-MEDIA-ID"}, final=True)
        mid = res.get("id")
        if not mid:
            raise PublishError(f"media_publish: no id in response {res}")
        return str(mid)

    def permalink(self, media_id: str) -> str | None:
        try:
            data = self._get(media_id, {"fields": "permalink"}, "Instagram permalink",
                             dry={"permalink": "https://www.instagram.com/p/DRYRUN/"})
            return data.get("permalink")
        except PublishError:
            return None  # the post is live; a missing link is not worth a retry

    # Posts --------------------------------------------------------------
    def located_container(self, body: dict, what: str, location_id: str | None) -> str:
        """Create the post's container with location_id; if Instagram refuses it, once more without."""
        if not location_id:
            return self.create_container(body, what)
        try:
            return self.create_container(dict(body, location_id=location_id), what)
        except UncertainError:
            raise
        except PublishError as e:
            # nothing is live yet (this is a container, not media_publish), so a second try cannot double post
            self.warnings.append(f"instagram: location {location_id} refused ({str(e)[:160]}), posted without a location")
            print(f"   instagram: location {location_id} refused, creating the {what} container without it: {str(e)[:160]}")
            return self.create_container(body, what)

    def post_carousel(self, image_urls: list[str], caption: str, alts: list[str] | None = None,
                      location_id: str | None = None) -> dict:
        n = len(image_urls)
        if n == 0:
            raise PermanentError("no slides to post")
        if n > MAX_CAROUSEL_ITEMS:
            raise PermanentError(f"{n} slides, the Instagram API takes at most {MAX_CAROUSEL_ITEMS} per carousel")
        alts = alts or []
        self.ensure_quota()
        if n == 1:
            body = {"image_url": image_urls[0], "caption": caption}
            if alts and alts[0]:
                body["alt_text"] = alts[0]
            cid = self.located_container(body, "image", location_id)
        else:
            children = []
            for i, url in enumerate(image_urls):
                body = {"image_url": url, "is_carousel_item": True}
                if i < len(alts) and alts[i]:
                    body["alt_text"] = alts[i]
                children.append(self.create_container(body, f"slide {i + 1}"))
            cid = self.located_container({"media_type": "CAROUSEL", "children": ",".join(children),
                                          "caption": caption}, "carousel", location_id)
        self.wait_ready(cid, CAROUSEL_TIMEOUT, "carousel")
        mid = self.publish_container(cid)
        return {"id": mid, "url": self.permalink(mid)}

    def resumable_container(self, body: dict, video_path) -> str:
        """Create a resumable REELS container and upload the file bytes to rupload.facebook.com."""
        data = video_path.read_bytes()
        res = self._post(f"{self.user_id}/media", dict(body, upload_type="resumable"), "Create resumable reel container",
                         dry={"id": "DRY-REEL", "uri": f"{RUPLOAD}/{API_VERSION}/DRY-REEL"})
        cid = res.get("id")
        if not cid:
            raise PublishError(f"Create resumable reel container: no id in response {res}")
        uri = res.get("uri") or ""
        if not uri.startswith(RUPLOAD + "/"):
            uri = f"{RUPLOAD}/{API_VERSION}/{cid}"  # never send the token anywhere but rupload.facebook.com
        r = self.http.request("POST", uri, headers={"Authorization": f"OAuth {self.token}", "offset": "0",
                                                    "file_size": str(len(data))},
                              data=data, describe=f"<{len(data)} bytes from {video_path}>", timeout=UPLOAD_TIMEOUT,
                              dry={"success": True, "message": "Upload successful."})
        self.http.check(r, "Instagram rupload")
        try:
            ok = r.json()
        except ValueError:
            ok = {}
        if ok.get("success") is not True:
            raise PublishError(f"Instagram rupload did not succeed: {ok.get('debug_info') or ok or r.text[:300]}")
        return str(cid)

    def post_reel(self, caption: str, *, video_path=None, video_url: str | None = None,
                  cover_url: str | None = None, mode: str = "resumable", share_to_feed: bool = True,
                  trial: str | None = None) -> dict:
        self.ensure_quota()
        kw = dict(video_path=video_path, video_url=video_url, cover_url=cover_url, mode=mode)
        if not trial:
            return self._reel_once(caption, share_to_feed=share_to_feed, trial=None, **kw)
        try:
            result = self._reel_once(caption, share_to_feed=share_to_feed, trial=trial, **kw)
        except UncertainError:
            raise  # the publish call may have gone through: never post a second copy
        except PublishError as e:
            if not trial_refused(e):
                raise
            # Instagram said no to the trial itself (reported: under 1,000 followers), so nothing is live.
            # Post it once as a normal Reel that stays off the profile grid, which reaches the same people.
            self.warnings.append("instagram: Trial Reel refused, posted as a normal Reel off the grid")
            print(f"   instagram: Trial Reel refused ({str(e)[:160]}); posting once as a normal Reel, off the grid")
            result = self._reel_once(caption, share_to_feed=False, trial=None, **kw)
            result["trial"] = "refused"
            return result
        result["trial"] = "on"
        return result

    def _reel_once(self, caption: str, *, video_path, video_url, cover_url, mode, share_to_feed, trial) -> dict:
        body = {"media_type": "REELS", "caption": caption, "share_to_feed": bool(share_to_feed)}
        if trial:
            # Trial Reel: shown to non-followers first. SS_PERFORMANCE lets Instagram share it with
            # followers if it does well; MANUAL leaves that to us. Trial reels never show on the grid.
            body["trial_params"] = {"graduation_strategy": trial}
            body.pop("share_to_feed")
        if cover_url:
            body["cover_url"] = cover_url
        cid = None
        if mode == "resumable" and video_path is not None:
            try:
                cid = self.resumable_container(body, video_path)
            except UncertainError:
                raise
            except PublishError as e:
                if not video_url or (trial and trial_refused(e)):
                    raise  # a refused trial fails the same way by URL; post_reel retries without it
                self.warnings.append(f"instagram: resumable upload failed ({str(e)[:200]}), used video_url instead")
                print(f"   instagram: resumable upload failed, falling back to video_url: {e}")
        if cid is None:
            if not video_url:
                raise PermanentError("no video URL and resumable upload not used")
            cid = self.create_container(dict(body, video_url=video_url), "reel")
        self.wait_ready(cid, VIDEO_TIMEOUT, "reel")
        mid = self.publish_container(cid)
        return {"id": mid, "url": self.permalink(mid)}


TRIAL_REFUSED = re.compile(r"trial", re.I)


def trial_refused(error: Exception) -> bool:
    """True when Instagram's own error names the trial (trial_params, "trial reels"): the account can't
    post Trial Reels. Any other error (codec, quota, network) is not a reason to post differently."""
    return not isinstance(error, UncertainError) and bool(TRIAL_REFUSED.search(str(error)))


def trial_strategy(spec: dict) -> str | None:
    """data.trialReel: true = SS_PERFORMANCE (auto-share to followers if it performs), "MANUAL", or false/absent."""
    value = (spec.get("data") or {}).get("trialReel", spec.get("trialReel"))
    if value is True:
        return "SS_PERFORMANCE"
    if isinstance(value, str) and value.upper() in ("SS_PERFORMANCE", "MANUAL"):
        return value.upper()
    return None


def publish(http: Http, spec: dict, assets) -> dict:
    caption, warnings = captions.instagram_caption(spec)
    account = accounts.account_of(spec)
    if account == accounts.MAIN:
        ig = Instagram(http)
        accounts.refuse_main_target("instagram", ig.user_id)   # the main account never posts to a lane's account
    else:
        from . import metaauth
        user_id, token = metaauth.lane_instagram(account, http.dry_run)   # skips; never the main account
        ig = Instagram(http, user_id=user_id, token=token)
        ig.base = f"{FB_HOST}/{API_VERSION}"   # a lane always posts with its Page token
    if assets.kind == "carousel":
        alts, w = captions.instagram_alt(spec, len(assets.slides))
        warnings += w
        location_id, w = location_for(spec)
        warnings += w
        result = ig.post_carousel([assets.url(p) for p in assets.slides], caption, alts, location_id=location_id)
    else:
        mode = (os.environ.get("IG_REELS_UPLOAD") or "resumable").strip().lower()
        if mode not in ("resumable", "url"):
            raise PermanentError(f"IG_REELS_UPLOAD must be resumable or url, not {mode!r}")
        cover = assets.urls.get(assets.cover.name) if assets.cover else None
        video_url = assets.urls.get(assets.video.name)
        # "instagramGrid": false posts the Reel to the Reels tab only, keeping it off the profile grid (WRITER.md, Grid variety)
        result = ig.post_reel(caption, video_path=assets.video, video_url=video_url, cover_url=cover, mode=mode,
                              share_to_feed=spec.get("instagramGrid", True) is not False, trial=trial_strategy(spec))
    result["warnings"] = warnings + ig.warnings
    return result


def refresh_token(http: Http | None = None, token: str | None = None) -> dict:
    """Refresh the long-lived token (must be at least 24 h old and not expired).
    Returns {"access_token", "expires_in", "expires_at", "changed"}. Never prints the token."""
    http = http or Http()
    token = token or env("IG_ACCESS_TOKEN", http.dry_run)
    if host_for(token) == FB_HOST:
        raise SkipForNow("Instagram goes through the Pryce Digital Page token, which has no IG refresh step")
    r = http.request("GET", f"{HOST}/refresh_access_token",
                     params={"grant_type": "ig_refresh_token", "access_token": token},
                     dry={"access_token": token, "token_type": "bearer", "expires_in": 5183944})
    body = http.check(r, "Instagram token refresh").json()
    new = body.get("access_token") or ""
    expires_in = int(body.get("expires_in") or 0)
    expires_at = now_utc() + timedelta(seconds=expires_in)
    if os.environ.get("GITHUB_ACTIONS") and new and new != token:
        print(f"::add-mask::{new}")
    print(f"Instagram token refreshed. Expires {iso(expires_at)} (in {expires_in // 86400} days).")
    if new and new != token:
        print("Instagram returned a different token string. The IG_ACCESS_TOKEN secret still holds the old one, "
              "which keeps its own expiry. Generate a fresh token in the Meta dashboard and update the secret "
              "before the old one runs out.")
    return {"access_token": new, "expires_in": expires_in, "expires_at": iso(expires_at), "changed": new != token}
