"""Facebook Page posts via the Graph API (graph.facebook.com), with a Page access token.

Docs: developers.facebook.com/docs/pages-api/posts and /docs/video-api/guides/reels-publishing
Carousel: each slide uploaded as an unpublished Page photo, then one feed post with
attached_media (a multi-photo post; Pages have no organic carousel type). One slide = a photo post.
Video: a Page Reel. video_reels upload_phase=start, then rupload.facebook.com fetches the video
from its Pages URL (file_url header), then upload_phase=finish with video_state=PUBLISHED.

Secrets: FB_PAGE_ID and FB_PAGE_TOKEN (a Page token made from a long-lived user token does not
expire; docs/SETUP.md section J). Without them every Facebook slot is skipped.
Caption: captions.facebook, else the Instagram caption.
"""
from __future__ import annotations

import itertools
import os

from . import accounts, captions, links
from .common import PermanentError, PublishError, env
from .http import Http

HOST = "https://graph.facebook.com"
RUPLOAD = "https://rupload.facebook.com/video-upload"
API_VERSION = os.environ.get("FB_API_VERSION") or os.environ.get("IG_API_VERSION") or "v27.0"
MAX_PHOTOS = 10
POLL_INTERVAL = 15
VIDEO_TIMEOUT = 600

_dry_ids = itertools.count(1)


def facebook_caption(spec: dict) -> tuple[str, list[str]]:
    text = (spec.get("captions") or {}).get("facebook")
    if isinstance(text, str) and text.strip():
        return links.tag_text(text, "facebook", spec.get("id", ""), account=accounts.lane_of(spec)), []
    text, warnings = captions.instagram_caption(spec, platform="facebook")
    return text, [w.replace("instagram:", "facebook:") for w in warnings]


class Facebook:
    def __init__(self, http: Http, page_id: str | None = None, token: str | None = None):
        self.http = http
        self.page_id = page_id or env("FB_PAGE_ID", http.dry_run)
        self.token = token or env("FB_PAGE_TOKEN", http.dry_run)
        self.base = f"{HOST}/{API_VERSION}"

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.token}"}

    def _get(self, path: str, params: dict, what: str, dry: dict) -> dict:
        r = self.http.request("GET", f"{self.base}/{path}", headers=self._headers(), params=params, dry=dry)
        return self.http.check(r, what).json()

    def _post(self, path: str, body: dict, what: str, dry: dict, final: bool = False) -> dict:
        r = self.http.request("POST", f"{self.base}/{path}", headers=self._headers(), json_body=body,
                              final=final, timeout=120, dry=dry)
        return self.http.check(r, what, final=final).json()

    def permalink(self, object_id: str) -> str | None:
        try:
            data = self._get(object_id, {"fields": "permalink_url"}, "Facebook permalink",
                             dry={"permalink_url": "https://www.facebook.com/DRYRUN"})
            url = data.get("permalink_url")
            if url and url.startswith("/"):
                url = "https://www.facebook.com" + url
            return url
        except PublishError:
            return None  # the post is live; a missing link is not worth a retry

    # Photos -------------------------------------------------------------
    def post_photos(self, image_urls: list[str], caption: str, alts: list[str] | None = None) -> dict:
        n = len(image_urls)
        if n == 0:
            raise PermanentError("no slides to post")
        if n > MAX_PHOTOS:
            raise PermanentError(f"{n} slides, a Facebook multi-photo post takes at most {MAX_PHOTOS} here")
        alts = alts or []
        if n == 1:
            body = {"url": image_urls[0], "caption": caption, "published": True}
            if alts and alts[0]:
                body["alt_text_custom"] = alts[0]
            res = self._post(f"{self.page_id}/photos", body, "Facebook photo post",
                             dry={"id": "DRY-PHOTO", "post_id": "DRY-POST"}, final=True)
            pid = res.get("post_id") or res.get("id")
        else:
            media = []
            for i, url in enumerate(image_urls):
                body = {"url": url, "published": False}
                if i < len(alts) and alts[i]:
                    body["alt_text_custom"] = alts[i]
                res = self._post(f"{self.page_id}/photos", body, f"Facebook slide {i + 1} upload",
                                 dry={"id": f"DRY-PHOTO-{next(_dry_ids)}"})
                if not res.get("id"):
                    raise PublishError(f"Facebook slide {i + 1} upload: no id in response {res}")
                media.append({"media_fbid": str(res["id"])})
            res = self._post(f"{self.page_id}/feed", {"message": caption, "attached_media": media},
                             "Facebook multi-photo post", dry={"id": "DRY-POST"}, final=True)
            pid = res.get("id")
        if not pid:
            raise PublishError(f"Facebook photo post: no id in response {res}")
        return {"id": str(pid), "url": self.permalink(str(pid))}

    # Reels --------------------------------------------------------------
    def post_reel(self, video_url: str, caption: str) -> dict:
        if not video_url:
            raise PermanentError("no public video URL for the Facebook Reel")
        start = self._post(f"{self.page_id}/video_reels", {"upload_phase": "start"}, "Facebook reel start",
                           dry={"video_id": "DRY-VIDEO", "upload_url": f"{RUPLOAD}/{API_VERSION}/DRY-VIDEO"})
        vid = start.get("video_id")
        if not vid:
            raise PublishError(f"Facebook reel start: no video_id in response {start}")
        upload = start.get("upload_url") or ""
        if not upload.startswith(RUPLOAD + "/"):
            upload = f"{RUPLOAD}/{API_VERSION}/{vid}"  # never send the token anywhere but rupload.facebook.com
        r = self.http.request("POST", upload, headers={"Authorization": f"OAuth {self.token}", "file_url": video_url},
                              timeout=300, dry={"success": True})
        ok = self.http.check(r, "Facebook reel upload").json()
        if ok.get("success") is not True:
            raise PublishError(f"Facebook reel upload did not succeed: {ok}")
        self._post(f"{self.page_id}/video_reels",
                   {"upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED", "description": caption},
                   "Facebook reel publish", dry={"success": True}, final=True)

        def check():
            data = self._get(str(vid), {"fields": "status"}, "Facebook reel status",
                             dry={"status": {"video_status": "ready", "publishing_phase": {"status": "complete"}}})
            st = data.get("status") or {}
            if st.get("video_status") == "error" or (st.get("processing_phase") or {}).get("status") == "error":
                raise PermanentError(f"Facebook reel {vid} failed processing: {st}")
            done = (st.get("publishing_phase") or {}).get("status") == "complete" or st.get("video_status") == "ready"
            return done, st.get("video_status")
        try:
            self.http.poll(check, interval=POLL_INTERVAL, timeout=VIDEO_TIMEOUT, what="Facebook reel processing")
        except PermanentError:
            raise
        except PublishError as e:
            # The publish call was accepted; Facebook finishes processing by itself. Never retry (double post).
            print(f"   facebook: reel {vid} still processing ({e}); recorded as sent")
        return {"id": str(vid), "url": self.permalink(str(vid)) or f"https://www.facebook.com/reel/{vid}"}


def publish(http: Http, spec: dict, assets) -> dict:
    caption, warnings = facebook_caption(spec)
    account = accounts.account_of(spec)
    if account == accounts.MAIN:
        fb = Facebook(http)
        accounts.refuse_main_target("facebook", fb.page_id)   # the main account never posts to a lane's Page
    else:
        from . import metaauth
        page_id, token = metaauth.lane_page(account, http.dry_run)   # skips; never falls back to the main Page
        fb = Facebook(http, page_id=page_id, token=token)
    if assets.kind == "carousel":
        alts, w = captions.instagram_alt(spec, len(assets.slides))
        warnings += [x.replace("instagram", "facebook") for x in w]
        result = fb.post_photos([assets.url(p) for p in assets.slides], caption, alts)
    else:
        result = fb.post_reel(assets.urls.get(assets.video.name), caption)
    result["warnings"] = warnings
    return result
