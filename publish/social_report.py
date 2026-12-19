"""Daily Pryce socials report, sent to Graham's Telegram with the 9am inbox report.

    python -m publish.social_report            # sends to Telegram
    python -m publish.social_report --print    # prints instead (local check only, never in Actions)

What it says, from queue/ and the platforms' own numbers:
- the impressions goal: views so far, pace, verdict, top posts (publish/goal.py, config/goal.json)
- what went out in the last 24 h, per platform, with links
- what failed in the last 24 h
- what is queued for the next 24 h, and the last day the queue covers
- the last 7 days' totals per platform (views, likes, comments, shares, saves) and follower counts
- the website: visits by source, taps on tagged links, enquiries, and the views-to-enquiries funnel (publish/funnel.py)

Numbers: Instagram and the Facebook Page from Meta's API (FB_USER_TOKEN via metaauth), TikTok and
YouTube from Zernio's analytics (needs Zernio's Analytics add-on; says so if it's missing).
TikTok inbox drafts have no numbers until Graham posts them.

Lane accounts (publish/accounts.py): their posts in queue/lanes/<lane>/ are read too. Their numbers
count in every total, and a "By account" line splits the week when a lane has posted.

The repo is public: nothing but a one-line status is printed to the workflow log.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from . import accounts
from .common import PublishError, SkipForNow
from .http import Http

ROOT = Path(__file__).resolve().parent.parent
MEL = ZoneInfo("Australia/Melbourne")
NAMES = {"instagram": "Instagram", "facebook": "Facebook", "tiktok": "TikTok", "youtube": "YouTube",
         "linkedin": "LinkedIn"}
KEYS = ("views", "likes", "comments", "shares", "saves")


def _t(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def load_queue(queue: Path) -> list[dict]:
    """The main account's specs and every lane's (a lane spec in the wrong folder is left out, as the publisher does)."""
    specs = []
    for path in sorted(queue.glob("*.json")) + accounts.lane_files(queue):
        try:
            spec = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if isinstance(spec, dict) and ("account" in spec or accounts.folder_lane(path, queue)) \
                and accounts.placement_problem(path, spec, queue):
            continue
        specs.append(spec)
    return specs


def account_of(spec: dict) -> str:
    return accounts.lane_of(spec) or accounts.MAIN


def scheduled(spec: dict) -> dict[str, datetime]:
    """Every platform slot, with Facebook mirroring Instagram the way the publisher does."""
    out = {p: _t(t) for p, t in (spec.get("schedule") or {}).items() if isinstance(t, str)}
    if "instagram" in out and "facebook" not in out and os.environ.get("FB_MIRROR_INSTAGRAM", "true") != "false":
        out["facebook"] = out["instagram"]
    return out


def is_draft(entry: dict) -> bool:
    return "inbox" in str(entry.get("platform_id", ""))


def summarise(specs: list[dict], now: datetime) -> dict:
    day_ago, day_ahead = now - timedelta(hours=24), now + timedelta(hours=24)
    out = {"posted": [], "failed": [], "upcoming": [], "week": [], "last_slot": None}
    for spec in specs:
        sid = spec.get("id", "?")
        account = account_of(spec)
        pub = spec.get("published") or {}
        for platform, entry in pub.items():
            if not isinstance(entry, dict) or not entry.get("at"):
                continue
            at = _t(entry["at"])
            row = {"id": sid, "platform": platform, "at": at, "entry": entry, "format": spec.get("format", ""),
                   "account": account}
            if at >= day_ago:
                out["posted"].append(row)
            if at >= now - timedelta(days=7):
                out["week"].append(row)
        for platform, entry in (spec.get("failed") or {}).items():
            at = entry.get("at") if isinstance(entry, dict) else None
            if at and _t(at) >= day_ago:
                out["failed"].append({"id": sid, "platform": platform,
                                      "why": str(entry.get("error") or entry.get("reason") or "")[:140]})
        for platform, at in scheduled(spec).items():
            if platform in pub:
                continue
            if account != accounts.MAIN and not accounts.target(account, platform):
                continue   # a lane that is not connected: nothing is going out, so it is not "upcoming"
            if now <= at <= day_ahead:
                out["upcoming"].append({"id": sid, "platform": platform, "at": at, "account": account})
            if at >= now and (out["last_slot"] is None or at > out["last_slot"]):
                out["last_slot"] = at
    for k in ("posted", "upcoming"):
        out[k].sort(key=lambda r: r["at"])
    return out


# ---------------------------------------------------------------- numbers

def _lane_token(account: str, platform: str) -> str:
    """A lane's Page token for reading its own posts' numbers, or "" when the login does not cover it."""
    from . import metaauth
    try:
        return (metaauth.lane_page(account) if platform == "facebook" else metaauth.lane_instagram(account))[1]
    except SkipForNow:
        return ""


def meta_numbers(http: Http, rows: list[dict], by_account: dict | None = None) -> tuple[dict, dict]:
    """(per-platform totals, follower counts) for Instagram and the Facebook Page. Follower counts are the
    main account's; a lane's posts are read with that lane's own Page token."""
    from . import metaauth
    from .instagram import API_VERSION, host_for
    from .review import ig_metrics_for
    metaauth.setup(out=lambda *a, **k: None)
    totals: dict[str, dict] = {}
    followers: dict[str, int] = {}
    ig_token, ig_user = os.environ.get("IG_ACCESS_TOKEN", ""), os.environ.get("IG_USER_ID", "")
    fb_token, fb_page = os.environ.get("FB_PAGE_TOKEN", ""), os.environ.get("FB_PAGE_ID", "")
    lane_rows = [r for r in rows if r.get("account", accounts.MAIN) != accounts.MAIN]
    rows = [r for r in rows if r.get("account", accounts.MAIN) == accounts.MAIN]
    for row in lane_rows:
        token = _lane_token(row["account"], row["platform"]) if row["platform"] in ("instagram", "facebook") else ""
        if not token or not row["entry"].get("id"):
            continue
        if row["platform"] == "instagram":
            add(totals, "instagram", ig_metrics_for(http, token, row["entry"]["id"]), row["account"], by_account)
        else:
            m = fb_post_metrics(http, token, row["entry"]["id"])
            if m is not None:
                add(totals, "facebook", m, row["account"], by_account)
    if ig_token and ig_user:
        r = http.request("GET", f"{host_for(ig_token)}/{API_VERSION}/{ig_user}",
                         params={"fields": "followers_count", "access_token": ig_token}, dry={})
        if r.status_code < 400:
            followers["instagram"] = r.json().get("followers_count")
        for row in rows:
            if row["platform"] == "instagram" and row["entry"].get("id"):
                add(totals, "instagram", ig_metrics_for(http, ig_token, row["entry"]["id"]), accounts.MAIN, by_account)
    if fb_token and fb_page:
        base = f"https://graph.facebook.com/{API_VERSION}"
        r = http.request("GET", f"{base}/{fb_page}", params={"fields": "followers_count", "access_token": fb_token}, dry={})
        if r.status_code < 400:
            followers["facebook"] = r.json().get("followers_count")
        for row in rows:
            if row["platform"] != "facebook" or not row["entry"].get("id"):
                continue
            m = fb_post_metrics(http, fb_token, row["entry"]["id"])
            if m is not None:
                add(totals, "facebook", m, accounts.MAIN, by_account)
    return totals, followers


def fb_post_metrics(http: Http, token: str, object_id: str) -> dict | None:
    from .instagram import API_VERSION
    r = http.request("GET", f"https://graph.facebook.com/{API_VERSION}/{object_id}", dry={},
                     params={"fields": "reactions.summary(total_count).limit(0),"
                                       "comments.summary(total_count).limit(0),shares",
                             "access_token": token})
    if r.status_code >= 400:
        return None
    b = r.json()
    return {"likes": ((b.get("reactions") or {}).get("summary") or {}).get("total_count"),
            "comments": ((b.get("comments") or {}).get("summary") or {}).get("total_count"),
            "shares": (b.get("shares") or {}).get("count")}


def zernio_numbers(http: Http, rows: list[dict], by_account: dict | None = None) -> tuple[dict, str]:
    from .review import metrics_for
    key = os.environ.get("ZERNIO_API_KEY", "")
    totals: dict[str, dict] = {}
    if not key:
        return totals, ""
    for row in rows:
        if row["platform"] not in ("tiktok", "youtube") or is_draft(row["entry"]) or not row["entry"].get("id"):
            continue
        try:
            add(totals, row["platform"], metrics_for(http, key, row["entry"]["id"]),
                row.get("account", accounts.MAIN), by_account)
        except PublishError as e:
            return totals, str(e)
    return totals, ""


def add(totals: dict, platform: str, m: dict, account: str | None = None, by_account: dict | None = None) -> None:
    """Add one post's numbers to its platform's total, and to its account's when `by_account` is kept."""
    buckets = [totals.setdefault(platform, {k: 0 for k in KEYS} | {"posts": 0})]
    if by_account is not None:
        buckets.append(by_account.setdefault(account or accounts.MAIN, {k: 0 for k in KEYS} | {"posts": 0}))
    for t in buckets:
        t["posts"] += 1
        for k in KEYS:
            v = m.get(k)
            if isinstance(v, (int, float)):
                t[k] += v


def lane_tag(row: dict) -> str:
    acc = row.get("account") or accounts.MAIN
    return "" if acc == accounts.MAIN else f" [{accounts.name_of(acc)}]"


def account_line(by_account: dict | None) -> list[str]:
    """"By account: ..." when a lane has numbers this week; nothing while only the main account posts."""
    if not by_account or not any(a != accounts.MAIN for a in by_account):
        return []
    order = [accounts.MAIN] + [a for a in accounts.lanes() if a in by_account] + \
        sorted(a for a in by_account if a != accounts.MAIN and a not in accounts.lanes())
    bits = []
    for a in order:
        t = by_account.get(a)
        if t:
            bits.append(f"{accounts.name_of(a)} {t['posts']} post{'s' if t['posts'] != 1 else ''}, {int(t['views']):,} views")
    return ["By account: " + "; ".join(bits) + "."]


# ---------------------------------------------------------------- message

def when(at: datetime) -> str:
    return at.astimezone(MEL).strftime("%a %-I:%M%p").replace("AM", "am").replace("PM", "pm")


def build(s: dict, totals: dict, followers: dict, notes: list[str], now: datetime,
          site: tuple[dict | None, str] | None = None, by_account: dict | None = None) -> str:
    lines = [f"Pryce socials, {now.astimezone(MEL).strftime('%a %-d %b')}", ""]
    counts: dict[str, int] = {}
    for r in s["posted"]:
        counts[r["platform"]] = counts.get(r["platform"], 0) + 1
    lines += s.get("goal") or []  # the impressions goal (publish/goal.py), filled in by main()
    if s["posted"]:
        lines.append("Went out (last 24 h): " + ", ".join(f"{NAMES.get(p, p)} {n}" for p, n in counts.items()))
        for r in s["posted"]:
            tag = " (draft in TikTok inbox)" if is_draft(r["entry"]) else ""
            trial = r["entry"].get("trial")  # written by publish/instagram.py when the spec asked for a Trial Reel
            if trial:
                tag += " (Trial Reel refused, posted off the grid)" if trial == "refused" else " (Trial Reel)"
            url = r["entry"].get("url") or ""
            lines.append(f"- {NAMES.get(r['platform'], r['platform'])}{lane_tag(r)}: {r['id'][11:]}{tag} {url}".rstrip())
    else:
        lines.append("Went out (last 24 h): nothing.")
    if s["failed"]:
        lines += ["", "Failed (last 24 h):"] + [f"- {NAMES.get(f['platform'], f['platform'])}: {f['id'][11:]}. {f['why']}"
                                                for f in s["failed"]]
    lines += ["", f"Next 24 h: {len(s['upcoming'])} posts"]
    for r in s["upcoming"]:
        lines.append(f"- {when(r['at'])} {NAMES.get(r['platform'], r['platform'])}{lane_tag(r)}: {r['id'][11:]}")
    if s["last_slot"]:
        days = (s["last_slot"] - now).days
        warn = " Running low: the next batch needs to merge." if days < 3 else ""
        lines.append(f"Queue runs to {s['last_slot'].astimezone(MEL).strftime('%a %-d %b')}.{warn}")
    else:
        lines.append("Queue is EMPTY: nothing scheduled.")
    lines += ["", "Last 7 days:"]
    if not totals and not followers:
        lines.append("- no numbers yet")
    for p in ("instagram", "facebook", "tiktok", "youtube"):
        t = totals.get(p)
        f = followers.get(p)
        if not t and f is None:
            continue
        bits = []
        if t:
            bits.append(f"{t['posts']} posts")
            bits += [f"{int(t[k]):,} {k}" for k in KEYS if t.get(k)]
            if len(bits) == 1:
                bits.append("no interactions yet")
        if f is not None:
            bits.append(f"{f:,} followers")
        lines.append(f"- {NAMES[p]}: " + ", ".join(bits))
    lines += account_line(by_account)
    lines += [f"({n})" for n in notes if n]
    if site is not None:
        from . import funnel
        views = sum(int(t.get("views") or 0) for t in totals.values())
        lines += funnel.section(site[0], site[1], views or None)
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m publish.social_report")
    ap.add_argument("--print", action="store_true", help="print the report instead of sending it")
    args = ap.parse_args(argv)
    now = datetime.now(timezone.utc)
    s = summarise(load_queue(ROOT / "queue"), now)
    http = Http(dry_run=False)
    notes: list[str] = []
    try:  # the 1,000,000 impressions goal; also writes today's snapshot to data/goal-progress.json
        from . import goal
        s["goal"] = goal.section(http, load_queue(ROOT / "queue"), now, write=not args.print)
    except Exception as e:
        s["goal"] = [f"Goal: numbers unavailable ({type(e).__name__}).", ""]
    by_account: dict = {}
    try:
        totals, followers = meta_numbers(http, s["week"], by_account)
    except Exception as e:  # never let numbers stop the report
        totals, followers = {}, {}
        notes.append(f"Instagram/Facebook numbers unavailable: {type(e).__name__}")
    try:
        z, note = zernio_numbers(http, s["week"], by_account)
        totals.update(z)
        if note:
            notes.append("TikTok/YouTube numbers: " + note)
    except Exception as e:
        notes.append(f"TikTok/YouTube numbers unavailable: {type(e).__name__}")
    try:  # what the views turned into: site visits by source, link taps, enquiries
        from . import funnel
        site = funnel.fetch(http)
    except Exception as e:
        site = (None, f"Website numbers unavailable: {type(e).__name__}")
    text = build(s, totals, followers, notes, now, site, by_account)
    if args.print:
        print(text)
        return 0
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not (token and chat_id):
        print("Social report: Telegram is not set up, skipping.")
        return 0
    from .telegram import Bot, TelegramError
    try:
        Bot(token).call("sendMessage", {"chat_id": chat_id, "text": text[:4000], "disable_web_page_preview": True})
        print("Social report sent.")
    except TelegramError as e:
        print(f"::warning::{e}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
