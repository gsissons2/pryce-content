"""Weekly token check. Prints who each credential belongs to, refreshes the Instagram token,
and writes an issue body when something expires within --warn-days.

    python -m publish.tokens [--warn-days 10] [--issue-body FILE]

Never prints a token. Safe to run any time: it only reads, plus the Instagram refresh call.
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date
from pathlib import Path

from . import facebook, instagram, linkedin, metaauth, zernio
from .common import PublishError, SkipForNow
from .http import Http

# Any public image works; Zernio only validates the request in a dry run.
PREFLIGHT_IMAGE = "https://raw.githubusercontent.com/gsissons2/pryce-content/main/assets/proof/plumber-b/final.jpg"  # on main, never cleaned up

def whoami(http: Http) -> list[str]:
    """Read-only identity checks. Returns problems found."""
    problems = []
    if os.environ.get("FB_USER_TOKEN") and not metaauth.setup(list_pages=True):
        problems.append("FB_USER_TOKEN is set but did not give the Pryce Digital Page with @madebypryce. "
                        "It may have expired (it lasts about 60 days): make a new one (docs/SETUP.md, section J).")
    ig_token = os.environ.get("IG_ACCESS_TOKEN", "")
    if ig_token and instagram.host_for(ig_token) == instagram.FB_HOST:
        try:
            r = http.request("GET", f"{instagram.FB_HOST}/{instagram.API_VERSION}/{os.environ.get('IG_USER_ID')}",
                             headers={"Authorization": f"Bearer {ig_token}"}, params={"fields": "id,username"})
            me = http.check(r, "Instagram account").json()
            print(f"Instagram (via Page): @{me.get('username')} id={me.get('id')}")
        except PublishError as e:
            problems.append(f"Instagram (via Page) check failed: {e}")
    elif ig_token:
        try:
            r = http.request("GET", f"{instagram.HOST}/{instagram.API_VERSION}/me",
                             headers={"Authorization": f"Bearer {os.environ['IG_ACCESS_TOKEN']}"},
                             params={"fields": "user_id,username"})
            me = http.check(r, "Instagram /me").json()
            print(f"Instagram: @{me.get('username')} user_id={me.get('user_id')}")
            if os.environ.get("IG_USER_ID") and str(me.get("user_id")) != os.environ["IG_USER_ID"]:
                problems.append(f"IG_USER_ID does not match the token's user_id ({me.get('user_id')}).")
        except PublishError as e:
            problems.append(f"Instagram token check failed: {e}")
    if os.environ.get("FB_PAGE_TOKEN"):
        try:
            r = http.request("GET", f"{facebook.HOST}/{facebook.API_VERSION}/me",
                             headers={"Authorization": f"Bearer {os.environ['FB_PAGE_TOKEN']}"},
                             params={"fields": "id,name"})
            me = http.check(r, "Facebook /me").json()
            print(f"Facebook: page {me.get('name')} id={me.get('id')}")
            if os.environ.get("FB_PAGE_ID") and str(me.get("id")) != os.environ["FB_PAGE_ID"]:
                problems.append(f"FB_PAGE_ID does not match the token's page id ({me.get('id')}). "
                                "FB_PAGE_TOKEN must be the Page's token, not your personal one.")
        except PublishError as e:
            problems.append(f"Facebook Page token check failed: {e}")
    if os.environ.get("LINKEDIN_ACCESS_TOKEN"):
        # The page key (secret LINKEDIN_PAGE_TOKEN): check it can post as the Pryce Digital page.
        org = linkedin.org_urn()
        try:
            r = http.request("GET", f"{linkedin.API}/organizationAcls",
                             headers={"Authorization": f"Bearer {os.environ['LINKEDIN_ACCESS_TOKEN'].strip()}",
                                      "LinkedIn-Version": linkedin.LINKEDIN_VERSION,
                                      "X-Restli-Protocol-Version": "2.0.0"},
                             params={"q": "roleAssignee", "state": "APPROVED"})
            rows = http.check(r, "LinkedIn organizationAcls").json().get("elements") or []
            orgs = sorted({str(x.get("organization") or x.get("organizationTarget")) for x in rows})
            roles = sorted({str(x.get("role")) for x in rows if str(x.get("organization") or x.get("organizationTarget")) == org})
            print(f"LinkedIn: page key manages {', '.join(orgs) or 'no pages'}; Pryce page {org} roles: {', '.join(roles) or 'none'}")
            if org not in orgs:
                problems.append(f"LinkedIn page key does not manage the Pryce Digital page ({org}).")
        except PublishError as e:
            raw = os.environ["LINKEDIN_ACCESS_TOKEN"]
            for url in ("https://api.linkedin.com/v2/organizationAcls?q=roleAssignee",
                        f"https://api.linkedin.com/rest/organizations/{org.rsplit(':', 1)[-1]}",
                        "https://api.linkedin.com/v2/userinfo"):
                probe = http.request("GET", url, headers={"Authorization": f"Bearer {raw.strip()}",
                                                          "LinkedIn-Version": linkedin.LINKEDIN_VERSION,
                                                          "X-Restli-Protocol-Version": "2.0.0"})
                print(f"LinkedIn probe {url.split('?')[0]}: HTTP {probe.status_code} {probe.text[:160]}")
            problems.append(f"LinkedIn page key check failed: {e} (key is {len(raw.strip())} characters"
                            f"{', with spaces or line breaks around it' if raw != raw.strip() else ''})")
    if os.environ.get("ZERNIO_API_KEY"):
        key = os.environ["ZERNIO_API_KEY"]
        try:
            rows = zernio.list_accounts(http, key)
            for a in rows:
                state = "" if zernio.usable(a) else " (NEEDS RECONNECTING OR TURNED OFF)"
                print(f"Zernio: {a.get('platform')} @{a.get('username') or a.get('displayName')} "
                      f"id={zernio._id(a)}{state}")
            for platform in ("tiktok", "youtube"):
                username = os.environ.get(f"ZERNIO_{platform.upper()}_USERNAME", "").strip() or None
                try:
                    acc = os.environ.get(f"ZERNIO_{platform.upper()}_ACCOUNT_ID", "").strip() or \
                        zernio.pick_account(rows, platform, username)
                except SkipForNow as e:
                    problems.append(f"Zernio: {e}. Connect it in the Zernio dashboard (docs/SETUP.md).")
                    continue
                except PublishError as e:
                    problems.append(str(e))
                    continue
                if platform == "tiktok":
                    r = http.request("GET", f"{zernio.BASE}/accounts/{acc}/capabilities",
                                     headers={"Authorization": f"Bearer {key}"})
                    caps = http.check(r, "Zernio TikTok capabilities").json()
                    posting = caps.get("posting") or {}
                    print(f"Zernio: TikTok account usable {caps.get('usable')}; posting available "
                          f"{posting.get('available')}" + (f" ({posting.get('unavailableReason')})"
                                                          if posting.get("unavailableReason") else ""))
                    if caps.get("usable") is False or posting.get("available") is False:
                        problems.append("Zernio says the TikTok account cannot post right now: "
                                        f"{caps.get('unusableReason') or posting.get('unavailableReason') or 'no reason given'}."
                                        " Reconnect it in the Zernio dashboard.")
                    pre = zernio.tiktok_preflight(http, key, acc, PREFLIGHT_IMAGE)
                    verdicts = "; ".join((pre.get("issues") or []) + (pre.get("reasons") or []))
                    print(f"Zernio: TikTok preflight (check only, nothing posted): can publish {pre.get('canPublish')}"
                          + (f" ({verdicts})" if verdicts else ""))
                    if pre.get("canPublish") is False:
                        problems.append(f"Zernio says TikTok cannot publish right now: {verdicts or 'no reason given'}")
        except PublishError as e:
            problems.append(f"Zernio key check failed: {e}")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m publish.tokens")
    ap.add_argument("--warn-days", type=int, default=10)
    ap.add_argument("--issue-body", help="write warnings here as markdown (empty file means all good)")
    args = ap.parse_args(argv)
    http = Http()
    warnings = whoami(http)

    left = linkedin.days_left()
    if left is None:
        if os.environ.get("LINKEDIN_ACCESS_TOKEN"):
            warnings.append("The LinkedIn page key's expiry date is not set, so the reminder cannot work. "
                            "Set token_expires in config/linkedin.json to 60 days after the key was made.")
    else:
        print(f"LinkedIn token expires {linkedin.token_expires_at()} ({left} days).")
        if left <= args.warn_days:
            warnings.append(f"LinkedIn token expires {linkedin.token_expires_at()} ({left} days). Make a new one "
                            "with the token generator, paste it into secret LINKEDIN_PAGE_TOKEN and update token_expires "
                            "in config/linkedin.json. See docs/SETUP.md, section D.")

    if os.environ.get("IG_ACCESS_TOKEN") and instagram.host_for(os.environ["IG_ACCESS_TOKEN"]) != instagram.FB_HOST:
        try:
            res = instagram.refresh_token(http)
            days = res["expires_in"] // 86400
            if res["changed"]:
                warnings.append("Instagram issued a new token string on refresh. Generate a fresh token in the "
                                "Meta dashboard and update IG_ACCESS_TOKEN.")
            if days <= args.warn_days:
                warnings.append(f"Instagram token expires {res['expires_at']} ({days} days).")
        except PublishError as e:
            warnings.append(f"Instagram token refresh failed: {e}. If it says expired, generate a new token "
                            "(docs/SETUP.md, Instagram steps).")

    for w in warnings:
        print(f"::warning::{w}" if os.environ.get("GITHUB_ACTIONS") else f"WARNING: {w}")
    if args.issue_body:
        body = ""
        if warnings:
            body = (f"Token check on {date.today().isoformat()} found:\n\n" + "\n".join(f"- {w}" for w in warnings)
                    + "\n\nPosts to the affected platform will fail once the token expires.\n")
        Path(args.issue_body).write_text(body, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
