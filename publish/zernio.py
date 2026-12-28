"""TikTok and YouTube through Zernio (zernio.com).

Both platforms lock unaudited apps to private posts; Zernio's apps are audited.

Zernio API v2 (https://api.zernio.com/v2; v1 is switched off on 7 Mar 2027). Checked against
https://zernio.com/openapi-v2.yaml and live read-only calls on 28 Dec 2026:
- POST /v2/posts with publishNow=true publishes in the same request (the cron decides timing).
  The answer is the post itself (201, or 202 while it is still publishing), not {"post": ...}.
  Per-platform options go in platforms[].platformOptions. Unknown fields are refused with
  400 unknown_field (TikTok's old "mediaType" is gone: the media decides video or photo).
- Idempotency-Key is required on POST /v2/posts: a retry with the same key returns the original
  post, never a second one. The key includes the attempt number, so a retry after a real failure is a new post.
- Errors come as {"error": {"code", "type", "message", "param", "issues", "retryable", ...}};
  429 rate_limited carries Retry-After.
- Per-platform status: pending, processing, uploading, published, failed, cancelled. TikTok can sit
  in "uploading" for up to 48 h and settles on its own, so a post Zernio accepted is never re-sent.
  A failed leg has error.message and, from TikTok, Instagram or Facebook, platformError.
- GET /v2/accounts lists connected accounts in data[] (id, platform, username, isActive, isEnabled,
  needsReconnection), with cursor pages. Post ids are the same as v1's.
- POST /v2/posts/validations checks a post body (and TikTok's daily limit) without creating anything.
  The account ids are looked up from the API key, so the only secret needed is ZERNIO_API_KEY.
"""
from __future__ import annotations

import os

from . import accounts, captions
from .common import PermanentError, PublishError, SkipForNow, UncertainError, env
from .http import Http

BASE = "https://api.zernio.com/v2"
# Must be one of the levels TikTok reports for the account (Token check prints them).
# Accounts connected through the TikTok for Business app post videos as public only.
TIKTOK_PRIVACY = os.environ.get("ZERNIO_TIKTOK_PRIVACY") or "PUBLIC_TO_EVERYONE"
TIKTOK_AUTO_MUSIC = (os.environ.get("ZERNIO_TIKTOK_AUTO_MUSIC") or "true").lower() == "true"
# Graham 9 Dec: TikTok gets drafts in the creator inbox, not direct posts. Every view on the API-posted videos came
# from his own profile (no For You traffic), so he adds a TikTok sound and posts each one from the app.
# TikTok allows 5 pending drafts per account per 24 h. Set ZERNIO_TIKTOK_DRAFT=false to go back to direct posting.
# "photos" (Graham 19 Dec, while he's away to 2 Jan): videos post publicly, photo posts stay drafts, because TikTok
# is rejecting public photo posts through the API.
TIKTOK_DRAFT_MODE = (os.environ.get("ZERNIO_TIKTOK_DRAFT") or "true").strip().lower()
TIKTOK_DRAFT = TIKTOK_DRAFT_MODE == "true"


def tiktok_draft(kind: str) -> bool:
    return TIKTOK_DRAFT_MODE == "true" or (TIKTOK_DRAFT_MODE == "photos" and kind == "carousel")
MAX_TIKTOK_PHOTOS = 35
POLL_INTERVAL = 15
SETTLE_WAIT = 180          # how long to wait for the post URL before recording it as accepted
CONFLICT_WAIT_MAX = 60     # cap on Retry-After for an idempotency conflict
DONE = {"published"}
FAILED = {"failed", "error", "cancelled"}
NAMES = {"tiktok": "TikTok", "youtube": "YouTube"}


DRY_ACCOUNTS = {"data": [{"id": "<tiktok account>", "platform": "tiktok", "username": "prycedigital",
                          "isActive": True, "isEnabled": True},
                         {"id": "<youtube account>", "platform": "youtube", "username": "prycedigital",
                          "isActive": True, "isEnabled": True}],
                "pagination": {"nextCursor": None, "hasMore": False}}
MAX_PAGES = 20


def rows_of(body) -> list[dict]:
    """The list in a v2 answer (data[]); v1's bare list or {"accounts": [...]} still read."""
    rows = body if isinstance(body, list) else (body.get("data") or body.get("accounts") or [])
    return [a for a in rows if isinstance(a, dict)]


def get_all(http: Http, key: str, path: str, what: str, params: dict | None = None, dry=None) -> list[dict]:
    """Every row of a v2 list, following pagination.nextCursor."""
    rows, cursor = [], None
    for _ in range(MAX_PAGES):
        q = dict(params or {}, limit=100) | ({"cursor": cursor} if cursor else {})
        r = http.request("GET", f"{BASE}{path}", headers={"Authorization": f"Bearer {key}"}, params=q,
                         dry=dry if dry is not None else {"data": []})
        body = http.check(r, what).json()
        rows += rows_of(body)
        page = body.get("pagination") if isinstance(body, dict) else None
        cursor = (page or {}).get("nextCursor")
        if not cursor or not (page or {}).get("hasMore", True):
            break
    return rows


def list_accounts(http: Http, key: str) -> list[dict]:
    return get_all(http, key, "/accounts", "Zernio accounts", dry=DRY_ACCOUNTS)


def error_of(body) -> dict:
    """The v2 error object ({"code", "message", ...}), or a v1-style flat error, as one dict."""
    if not isinstance(body, dict):
        return {}
    err = body.get("error")
    if isinstance(err, dict):
        return err
    return {"code": body.get("code"), "message": err or body.get("message")}


def _id(row: dict) -> str:
    return str(row.get("_id") or row.get("id") or "")


def pick_account(rows: list[dict], platform: str, username: str | None = None) -> str:
    """The MAIN account's Zernio account id for this platform. Skip (not a failure) when none is connected.
    Accounts that config/accounts.json lists for a lane are never the main account's."""
    name = NAMES.get(platform, platform)
    lane_ids = accounts.lane_ids(platform)
    found = [a for a in rows if a.get("platform") == platform and _id(a) not in lane_ids]
    if username:
        want = username.lstrip("@").lower()
        found = [a for a in found if str(a.get("username") or "").lstrip("@").lower() == want]
    live = [a for a in found if usable(a)]
    if not live:
        if found:
            raise PublishError(f"Zernio: the {name} account needs reconnecting in the Zernio dashboard")
        who = f" @{username.lstrip('@')}" if username else ""
        raise SkipForNow(f"no {name}{who} account connected in Zernio yet")
    if len(live) > 1:
        names = ", ".join(f"@{a.get('username')}" for a in live)
        raise PermanentError(f"Zernio has several {name} accounts ({names}). Set variable "
                             f"ZERNIO_{platform.upper()}_USERNAME to the one to post as.")
    return _id(live[0])


def usable(row: dict) -> bool:
    return bool(row.get("isActive", True) and row.get("isEnabled", row.get("enabled", True))
                and not row.get("needsReconnection"))


def idempotency_key(spec: dict, platform: str) -> str:
    """Same key for a resend of the same attempt; a new key after each recorded failure."""
    failed = (spec.get("failed") or {}).get(platform)
    tries = 0
    if isinstance(failed, dict):
        tries = len(failed.get("history") or []) or (1 if failed.get("error") else 0)
    elif isinstance(failed, list):
        tries = len(failed)
    return f"pryce-{spec.get('id')}-{platform}-{tries + 1}"[:255]


class Zernio:
    def __init__(self, http: Http, key: str | None = None):
        self.http = http
        self.key = key or env("ZERNIO_API_KEY", http.dry_run)

    def _headers(self, idem: str | None = None) -> dict:
        h = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        if idem:
            h["Idempotency-Key"] = idem
        return h

    def account_id(self, platform: str, account: str = accounts.MAIN) -> str:
        """The Zernio account to post to. The main account: as always (the override, else looked up from the
        key). A lane: only the id config/accounts.json lists for it, and only if Zernio has it connected for
        this platform; otherwise the post waits. Neither can ever get the other's id."""
        if account != accounts.MAIN:
            return self.lane_account_id(platform, account)
        override = os.environ.get(f"ZERNIO_{platform.upper()}_ACCOUNT_ID", "").strip()
        if override:
            accounts.refuse_main_target(platform, override)
            return override
        username = os.environ.get(f"ZERNIO_{platform.upper()}_USERNAME", "").strip() or None
        return pick_account(list_accounts(self.http, self.key), platform, username)

    def lane_account_id(self, platform: str, lane: str) -> str:
        want = accounts.target(lane, platform)
        if not want:
            raise SkipForNow(accounts.WAITING)
        if want == os.environ.get(f"ZERNIO_{platform.upper()}_ACCOUNT_ID", "").strip():
            raise SkipForNow(accounts.WAITING)
        if self.http.dry_run:
            return want
        row = next((a for a in list_accounts(self.http, self.key) if _id(a) == want), None)
        name = NAMES.get(platform, platform)
        if not row or row.get("platform") != platform:
            raise SkipForNow(f"{accounts.WAITING} (Zernio has no {name} account with the id listed for "
                             f"{accounts.name_of(lane)}: docs/SETUP.md section L)")
        if not usable(row):
            raise PublishError(f"Zernio: the {accounts.name_of(lane)} {name} account needs reconnecting in the Zernio dashboard")
        return want

    @staticmethod
    def _entry(body: dict, platform: str) -> tuple[dict, dict]:
        post = body.get("post") if isinstance(body.get("post"), dict) else body   # v2: the post itself
        entry = next((p for p in post.get("platforms") or [] if p.get("platform") == platform), {})
        return post, entry

    @staticmethod
    def _error(body: dict, post: dict, entry: dict, platform: str) -> str:
        def text(x):
            return x.get("message") if isinstance(x, dict) else x
        plat = entry.get("platformError") if isinstance(entry.get("platformError"), dict) else {}
        reason = plat.get("reason") or plat.get("message")
        msg = text(entry.get("error")) or entry.get("errorMessage") or error_of(body).get("message") \
            or post.get("errorMessage") or "no details given"
        return f"{msg} ({reason})" if reason and reason not in str(msg) else str(msg)

    def _create(self, body: dict, platform: str, idem: str):
        """POST the post. Resends once with the same Idempotency-Key if the answer is lost or a 5xx,
        which returns the original post rather than making a second one."""
        what = f"Zernio create {platform} post"
        dry = {"id": "DRYRUN-POST", "status": "published", "platforms": [
            {"platform": platform, "status": "published", "platformPostId": "DRYRUN",
             "platformPostUrl": f"https://{platform}.example/DRYRUN"}]}
        for attempt in (1, 2):
            try:
                r = self.http.request("POST", f"{BASE}/posts", headers=self._headers(idem), json_body=body,
                                      timeout=300, final=True, dry_status=201, dry=dry)
                if r.status_code >= 500:
                    self.http.check(r, what, final=True)   # raises UncertainError
            except UncertainError:
                if attempt == 2:
                    raise
                self.http.sleep(30)
                continue
            if r.status_code in (409, 429):
                try:
                    err = error_of(r.json())
                except ValueError:
                    err = {}
                code = str(err.get("code") or "")
                busy = r.status_code == 429 or "idempotency" in code
                if busy and attempt == 1:
                    wait = min(CONFLICT_WAIT_MAX, float((r.headers or {}).get("Retry-After") or 10))
                    self.http.sleep(wait)
                    continue
                if busy:
                    raise UncertainError(f"{what}: Zernio is still busy with the first send ({code or r.status_code}). "
                                         "It may or may not have posted.")
                raise PermanentError(f"{what}: Zernio refused it as a duplicate of a post made in the last "
                                     f"24 hours (409: {err.get('message') or code or 'duplicate'}). "
                                     "Check the account; if it is not there, retry it from the Zernio dashboard.")
            if r.status_code not in (200, 201, 202, 207):
                self.http.check(r, what, final=True)
            return r.json()
        raise UncertainError(f"{what}: no clear answer after a resend.")   # not reached

    def create_and_wait(self, body: dict, platform: str, idem: str) -> dict:
        res = self._create(body, platform, idem)
        post, entry = self._entry(res, platform)
        post_id = post.get("id") or post.get("_id")
        status = (entry.get("status") or post.get("status") or "").lower()
        if status in FAILED:
            raise PublishError(f"Zernio {platform} publish failed: {self._error(res, post, entry, platform)}")
        if status not in DONE and post_id:
            # Accepted but not live yet. Wait a little for the URL; after that Zernio finishes on its own.
            def check():
                g = self.http.request("GET", f"{BASE}/posts/{post_id}", headers=self._headers(),
                                      dry={"id": post_id, "status": "published"})
                b = self.http.check(g, f"Zernio get post {post_id}").json()
                p, e = self._entry(b, platform)
                s = (e.get("status") or p.get("status") or "").lower()
                if s in FAILED:
                    raise PublishError(f"Zernio {platform} publish failed: {self._error(b, p, e, platform)}")
                return s in DONE, (p, e, s)
            try:
                post, entry, status = self.http.poll(check, interval=POLL_INTERVAL, timeout=SETTLE_WAIT,
                                                     what=f"Zernio {platform} publishing")
            except PublishError as e:
                if "publish failed" in str(e):
                    raise
                # Still processing (TikTok can take up to 48 h) or the status read failed. Zernio has
                # the post, so record it as sent; sending it again would post it twice.
                return {"id": str(post_id), "platform_id": entry.get("platformPostId"),
                        "url": entry.get("platformPostUrl") or None, "zernio_status": status or "pending",
                        "note": "accepted by Zernio, still processing; link appears in the Zernio dashboard"}
        elif status not in DONE:
            raise UncertainError(f"Zernio {platform}: status {status!r} and no post id to follow up. "
                                 "It may or may not have posted.")
        return {"id": str(post_id), "platform_id": entry.get("platformPostId"),
                "url": entry.get("platformPostUrl") or None}


def tiktok_preflight(http: Http, key: str, account_id: str, image_url: str) -> dict:
    """Check a TikTok post body with POST /v2/posts/validations: Zernio checks the key, the body and
    TikTok's daily limit and answers with a verdict. Nothing is created, scheduled or published.
    Returns {"valid", "canPublish", "reasons", "issues"}."""
    options = {"privacyLevel": TIKTOK_PRIVACY, "allowComment": True, "contentPreviewConfirmed": True,
               "expressConsentGiven": True, "photoCoverIndex": 0,
               "description": "Preflight check, never published.", "autoAddMusic": TIKTOK_AUTO_MUSIC}
    if tiktok_draft("carousel"):
        options["draft"] = True
    body = {"content": "Preflight check",
            "mediaItems": [{"type": "image", "url": image_url}],
            "platforms": [{"platform": "tiktok", "accountId": account_id, "platformOptions": options}]}
    r = http.request("POST", f"{BASE}/posts/validations",
                     headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                     json_body=body, dry={"valid": True, "issues": [], "destinations": [
                         {"platform": "tiktok", "accountId": account_id,
                          "tiktokDirectPost": {"canPublish": True, "reason": "dry run"}}]})
    res = http.check(r, "Zernio TikTok preflight").json()
    tt = [d.get("tiktokDirectPost") or {} for d in res.get("destinations") or [] if d.get("platform") == "tiktok"]
    issues = [f"{i.get('severity')}: {i.get('message')}" for i in res.get("issues") or []]
    errors = [i for i in res.get("issues") or [] if i.get("severity") == "error"]
    # A draft goes to the TikTok inbox, outside the daily limit, and Zernio answers canPublish false for a
    # photo draft with the reason "not subject to the daily limit". Only a direct post can be blocked by it.
    blocked = not options.get("draft") and any(t.get("canPublish") is False for t in tt)
    can = res.get("valid") is not False and not errors and not blocked
    return {"valid": res.get("valid"), "canPublish": can, "issues": issues,
            "reasons": [t.get("reason") for t in tt if t.get("reason")]}


def tiktok_body(spec: dict, assets, account_id: str) -> tuple[dict, list[str]]:
    # TikTok refuses API photo posts (19 Dec 2026), so a carousel goes out as its slideshow video when it has one.
    as_video = assets.kind != "carousel" or getattr(assets, "slideshow", None) is not None
    text, warnings = captions.tiktok_caption(spec, "video" if as_video else "carousel")
    settings = {
        "privacyLevel": TIKTOK_PRIVACY,
        "allowComment": True,
        # Graham approves by merging the PR that shows the rendered preview, so these are true.
        "contentPreviewConfirmed": True,
        "expressConsentGiven": True,
    }
    if tiktok_draft(assets.kind):
        settings["draft"] = True
    if not as_video:
        if len(assets.slides) > MAX_TIKTOK_PHOTOS:
            raise PermanentError(f"{len(assets.slides)} slides, TikTok photo posts take at most {MAX_TIKTOK_PHOTOS}")
        media = [{"type": "image", "url": assets.url(p)} for p in assets.slides]
        content = text["title"]   # photo titles are cut at 90 characters, the full caption goes in description
        settings.update({"photoCoverIndex": 0, "description": text["description"],
                         "autoAddMusic": TIKTOK_AUTO_MUSIC})
    else:
        media = [{"type": "video", "url": assets.url(assets.video if assets.kind != "carousel" else assets.slideshow)}]
        content = text["caption"]
        settings.update({"allowDuet": True, "allowStitch": True})
    body = {
        "content": content,
        "mediaItems": media,
        "platforms": [{"platform": "tiktok", "accountId": account_id, "platformOptions": settings}],
        "publishNow": True,
        "metadata": {"specId": spec.get("id")},
    }
    return body, warnings


def youtube_body(spec: dict, assets, account_id: str) -> tuple[dict, list[str]]:
    if assets.kind != "video":
        raise PermanentError("YouTube only takes video formats")
    title, description, warnings = captions.youtube_meta(spec)
    body = {
        "content": description,
        "mediaItems": [{"type": "video", "url": assets.url(assets.video)}],
        "platforms": [{"platform": "youtube", "accountId": account_id,
                       "platformOptions": {"title": title, "visibility": "public", "madeForKids": False,
                                           "containsSyntheticMedia": False}}],
        "publishNow": True,
        "metadata": {"specId": spec.get("id")},
    }
    return body, warnings


def publish_tiktok(http: Http, spec: dict, assets) -> dict:
    z = Zernio(http)
    body, warnings = tiktok_body(spec, assets, z.account_id("tiktok", accounts.account_of(spec)))
    idem = idempotency_key(spec, "tiktok")
    if assets.kind == "carousel" and getattr(assets, "slideshow", None) is not None:
        # A new key for the video, or Zernio hands back the failed photo post made under the old one.
        idem += "-video"
    result = z.create_and_wait(body, "tiktok", idem)
    result["warnings"] = warnings
    return result


def publish_youtube(http: Http, spec: dict, assets) -> dict:
    if assets.kind != "video":
        raise PermanentError("YouTube only takes video formats")
    z = Zernio(http)
    body, warnings = youtube_body(spec, assets, z.account_id("youtube", accounts.account_of(spec)))
    result = z.create_and_wait(body, "youtube", idempotency_key(spec, "youtube"))
    result["warnings"] = warnings
    return result
