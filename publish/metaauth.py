"""One Facebook Login user token (FB_USER_TOKEN) -> the Pryce Digital Page token for everything Meta.

Graham's Meta app "Pryce Publisher" is authorised for ONE Page (Pryce Digital) and ONE Instagram
account (@madebypryce). With FB_USER_TOKEN set, `setup()` asks Meta for the Page token and fills in
FB_PAGE_ID/FB_PAGE_TOKEN, IG_USER_ID/IG_ACCESS_TOKEN (the Page token, Instagram via
graph.facebook.com) and SWIPE_TOKEN/SWIPE_IG_USER_ID, unless those are already set.

Safety: it only ever uses the Page whose id is EXPECTED_PAGE_ID and the Instagram account whose id is
EXPECTED_IG_ID (override with FB_PAGE_ID / IG_USER_ID). If Meta does not return exactly that pair,
nothing is filled in and Instagram/Facebook slots skip. A personal profile is never a target: the
token we post with is a Page token, so posts can only appear as the Page.

A Page token made from a long-lived user token does not expire, but the user token itself lasts
about 60 days: the weekly token check warns before it runs out.

Lane accounts (publish/accounts.py, config/accounts.json): the same user token can also cover the
lanes' Pages. A lane resolves ONLY to the Page id config/accounts.json lists for it (and, for
Instagram, only when that Page's linked Instagram account is the id listed). Lane tokens are kept
in memory, never in the environment, so nothing written for the main account can pick one up, and
the main account's check above is unchanged.
"""
from __future__ import annotations

import os

import requests

from . import accounts
from .common import SkipForNow

GRAPH = "https://graph.facebook.com"
VERSION = os.environ.get("FB_API_VERSION") or os.environ.get("IG_API_VERSION") or "v27.0"
EXPECTED_PAGE_ID = "1424105964130333"     # Pryce Digital Facebook Page
EXPECTED_IG_ID = "17841416529103196"      # @madebypryce
EXPECTED_IG_USERNAME = "madebypryce"


def _mask(value: str) -> None:
    if value and os.environ.get("GITHUB_ACTIONS"):
        print(f"::add-mask::{value}")


def pick(rows: list[dict], page_id: str, ig_id: str) -> dict | None:
    """The one row that is our Page with our Instagram account linked, else None."""
    for row in rows:
        ig = row.get("instagram_business_account") or {}
        if str(row.get("id")) == page_id and str(ig.get("id")) == ig_id \
                and (ig.get("username") or "").lower() == EXPECTED_IG_USERNAME:
            return row
    return None


_LANES: dict[str, dict] = {}   # lane -> {"page_id", "token", "ig_id"}; this process only, never the environment


def resolve_lanes(rows: list[dict], out=print) -> dict[str, dict]:
    """Each lane's Page token from the token's Page list: only the row whose id is the Page id the config
    lists for that lane. The main Page is never a lane's. Instagram only with the listed id linked."""
    _LANES.clear()
    main_page = os.environ.get("FB_PAGE_ID") or EXPECTED_PAGE_ID
    for lane in accounts.lanes():
        page_id = accounts.target(lane, "facebook")
        if not page_id or page_id in (main_page, EXPECTED_PAGE_ID):
            continue
        row = next((r for r in rows if str(r.get("id")) == page_id and r.get("access_token")), None)
        if not row:
            out(f"Meta login: lane {lane}: page {page_id} is not in the token's Pages; its posts wait.")
            continue
        _mask(row["access_token"])
        ig = row.get("instagram_business_account") or {}
        want_ig = accounts.target(lane, "instagram")
        ig_ok = bool(want_ig) and str(ig.get("id")) == want_ig and want_ig not in (EXPECTED_IG_ID, os.environ.get("IG_USER_ID"))
        _LANES[lane] = {"page_id": page_id, "token": row["access_token"], "ig_id": want_ig if ig_ok else ""}
        out(f"Meta login: lane {lane} uses Page '{row.get('name')}' ({page_id})"
            + (f" and Instagram {want_ig}." if ig_ok else "."))
    return _LANES


def lane_page(lane: str, dry_run: bool = False) -> tuple[str, str]:
    """(Page id, Page token) for a lane's Facebook posts. Skips (never falls back to the main Page) when
    the lane has no Page id or the login does not cover that Page."""
    if lane == accounts.MAIN or lane not in accounts.lanes():
        raise SkipForNow(f"{lane!r} is not a lane account")
    page_id = accounts.target(lane, "facebook")
    if not page_id or page_id in (EXPECTED_PAGE_ID, os.environ.get("FB_PAGE_ID")):
        raise SkipForNow(accounts.WAITING)
    if dry_run:
        return page_id, f"<{lane} page token>"
    got = _LANES.get(lane)
    if not got or got["page_id"] != page_id or not got["token"]:
        raise SkipForNow(f"{accounts.WAITING} (the Facebook login does not include the {accounts.name_of(lane)} "
                         "Page yet: re-issue FB_USER_TOKEN with that Page ticked, docs/SETUP.md section L)")
    return page_id, got["token"]


def lane_instagram(lane: str, dry_run: bool = False) -> tuple[str, str]:
    """(Instagram account id, Page token) for a lane's Instagram posts, or a skip."""
    if lane == accounts.MAIN or lane not in accounts.lanes():
        raise SkipForNow(f"{lane!r} is not a lane account")
    ig_id = accounts.target(lane, "instagram")
    if not ig_id or ig_id in (EXPECTED_IG_ID, os.environ.get("IG_USER_ID")):
        raise SkipForNow(accounts.WAITING)
    if dry_run:
        return ig_id, f"<{lane} page token>"
    got = _LANES.get(lane)
    if not got or got["ig_id"] != ig_id or not got["token"]:
        raise SkipForNow(f"{accounts.WAITING} (the Facebook login does not show Instagram account {ig_id} linked "
                         f"to the {accounts.name_of(lane)} Page: docs/SETUP.md section L)")
    return ig_id, got["token"]


def setup(session=None, out=print, list_pages: bool = False) -> dict | None:
    """`list_pages` (Token check only) also prints the name and id of every other Page the login covers,
    so a new lane's Page id can be copied into config/accounts.json."""
    _LANES.clear()
    user_token = os.environ.get("FB_USER_TOKEN", "").strip()
    if not user_token:
        return None
    _mask(user_token)
    page_id = os.environ.get("FB_PAGE_ID") or EXPECTED_PAGE_ID
    ig_id = os.environ.get("IG_USER_ID") or EXPECTED_IG_ID
    s = session or requests
    try:
        r = s.get(f"{GRAPH}/{VERSION}/me/accounts",
                  headers={"Authorization": f"Bearer {user_token}"},
                  params={"fields": "id,name,access_token,instagram_business_account{id,username}"},
                  timeout=30)
        data = r.json()
    except Exception as e:  # network or JSON
        out(f"Meta login: could not read the Page list ({type(e).__name__}); Instagram/Facebook will skip.")
        return None
    if r.status_code != 200 or "data" not in data:
        msg = (data.get("error") or {}).get("message", f"HTTP {r.status_code}") if isinstance(data, dict) else ""
        out(f"Meta login: FB_USER_TOKEN refused ({msg}); Instagram/Facebook will skip.")
        return None
    try:
        if list_pages:
            for r in data["data"]:
                if str(r.get("id")) != page_id:
                    ig = (r.get("instagram_business_account") or {}).get("id")
                    out(f"Meta login: the token also covers Page '{r.get('name')}' ({r.get('id')})"
                        + (f", Instagram account {ig}." if ig else ", no Instagram account linked."))
        resolve_lanes(data["data"], out)
    except Exception as e:  # a lane problem must never change what the main account does
        _LANES.clear()
        out(f"Meta login: lanes not resolved ({type(e).__name__}); lane posts wait.")
    row = pick(data["data"], page_id, ig_id)
    if not row or not row.get("access_token"):
        out(f"Meta login: page {page_id} with @{EXPECTED_IG_USERNAME} ({ig_id}) not found in the token's "
            "Pages; posting NOTHING to Instagram/Facebook.")
        return None
    page_token = row["access_token"]
    _mask(page_token)
    filled = []
    for key, value in (("FB_PAGE_ID", page_id), ("FB_PAGE_TOKEN", page_token),
                       ("IG_USER_ID", ig_id), ("IG_ACCESS_TOKEN", page_token),
                       ("SWIPE_IG_USER_ID", ig_id), ("SWIPE_TOKEN", page_token)):
        if not os.environ.get(key):
            os.environ[key] = value
            filled.append(key)
    if os.environ.get("IG_ACCESS_TOKEN") == page_token:
        os.environ["IG_HOST"] = GRAPH
    out(f"Meta login: using Page '{row.get('name')}' ({page_id}) and @{EXPECTED_IG_USERNAME} ({ig_id}).")
    return {"page_id": page_id, "ig_id": ig_id, "filled": filled}
