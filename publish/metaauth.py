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
"""
from __future__ import annotations

import os

import requests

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


def setup(session=None, out=print) -> dict | None:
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
