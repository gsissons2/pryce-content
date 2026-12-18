"""Weekly swipe file: the Reels that are beating their own account's usual numbers in our niche.

Ripping-style "swipe winners", done with Meta's own API. For each account in config/swipe.json
it asks Instagram's Business Discovery for its recent Reels (public numbers only: views, likes,
comments), works out how far each one beats that account's median, and keeps the clear outliers.
The writer reads the "swipe-file" issue and copies hook STRUCTURES (never words, footage or looks).

Business Discovery only works with the Instagram API with Facebook Login, not the Instagram Login
token the publisher uses. It needs SWIPE_TOKEN (a Facebook Login user or Page token with
instagram_basic and pages_show_list) and SWIPE_IG_USER_ID (the Instagram account id seen through
that Page). Until both exist the run says so and does nothing else.

    python -m publish.swipe              # prints the report
    python -m publish.swipe --issue      # also opens the "swipe-file" issue (in Actions)
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

from .http import Http

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "swipe.json"
HOST = "https://graph.facebook.com"
LABEL = "swipe-file"
MEDIA_FIELDS = "caption,like_count,comments_count,view_count,media_product_type,permalink,timestamp"


def load_config() -> dict:
    cfg = {"accounts": [], "perAccount": 25, "days": 45, "minOutlier": 2.0, "top": 15}
    cfg.update(json.loads(CONFIG.read_text()))
    return cfg


def discover(http: Http, ig_id: str, token: str, username: str, n: int, version: str) -> dict:
    fields = f"business_discovery.username({username}){{followers_count,media.limit({n}){{{MEDIA_FIELDS}}}}}"
    r = http.request("GET", f"{HOST}/{version}/{ig_id}", params={"fields": fields, "access_token": token},
                     dry={"business_discovery": {"followers_count": 0, "media": {"data": []}}})
    if r.status_code >= 400:
        try:
            msg = r.json().get("error", {}).get("message", "")
        except ValueError:
            msg = ""
        return {"error": f"HTTP {r.status_code} {msg[:120]}"}
    return r.json().get("business_discovery") or {}


def reach_of(m: dict) -> int:
    """Views when Instagram gives them, otherwise likes + comments (older posts)."""
    return m.get("view_count") or ((m.get("like_count") or 0) + (m.get("comments_count") or 0))


def hook_of(caption: str) -> str:
    for line in (caption or "").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            return line[:140]
    return ""


def outliers(username: str, media: list[dict], since: datetime, min_ratio: float) -> list[dict]:
    reels = [m for m in media if m.get("media_product_type") == "REELS"]
    if len(reels) < 4:
        return []
    median = statistics.median(reach_of(m) for m in reels) or 1
    out = []
    for m in reels:
        at = datetime.fromisoformat(m["timestamp"].replace("+0000", "+00:00"))
        ratio = reach_of(m) / median
        if at >= since and ratio >= min_ratio:
            out.append({"account": username, "ratio": round(ratio, 1), "views": m.get("view_count"),
                        "likes": m.get("like_count"), "comments": m.get("comments_count"),
                        "hook": hook_of(m.get("caption", "")), "url": m.get("permalink"), "at": m["timestamp"][:10]})
    return out


def report(rows: list[dict], problems: list[str], days: int) -> str:
    out = [f"Reels from the last {days} days that beat their own account's median by 2x or more "
           "(Instagram Business Discovery, public numbers).", ""]
    if rows:
        out += ["| x median | account | views | comments | hook (first caption line) | link |", "|---|---|---|---|---|---|"]
        for r in rows:
            hook = r["hook"].replace("|", "/")
            out.append(f"| {r['ratio']} | @{r['account']} | {r['views'] or ''} | {r['comments'] or ''} | {hook} | [open]({r['url']}) |")
    else:
        out.append("No clear outliers this time.")
    if problems:
        out += ["", "Accounts that couldn't be read (fix or replace them in config/swipe.json):", ""]
        out += [f"- {p}" for p in problems]
    out += ["", "Writer: watch the top 5. For each, write down the hook's structure (a number, a time, a quote, "
            "an opinion, a question), how fast it gets to the point and how it ends. Use 2 of those structures "
            "in next batch's hooks and name them in the PR body. Copy structure only: never their words, "
            "footage, music or look. Then close this issue."]
    return "\n".join(out)


def open_issue(body: str, title: str) -> None:
    repo, token = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"]
    h = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
    old = requests.get(f"https://api.github.com/repos/{repo}/issues", headers=h, timeout=30,
                       params={"labels": LABEL, "state": "open"})
    for i in old.json() if old.ok else []:
        requests.patch(f"https://api.github.com/repos/{repo}/issues/{i['number']}", headers=h, timeout=30,
                       json={"state": "closed"})
    r = requests.post(f"https://api.github.com/repos/{repo}/issues", headers=h, timeout=30,
                      json={"title": title, "body": body, "labels": [LABEL]})
    r.raise_for_status()
    print(f"opened issue #{r.json()['number']}")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="python -m publish.swipe")
    ap.add_argument("--issue", action="store_true")
    args = ap.parse_args(argv)
    cfg = load_config()
    token, ig_id = os.environ.get("SWIPE_TOKEN", ""), os.environ.get("SWIPE_IG_USER_ID", "")
    if not (token and ig_id):
        print("Swipe file skipped: SWIPE_TOKEN and SWIPE_IG_USER_ID aren't set yet (see docs/SETUP.md).")
        return 0
    version = os.environ.get("FB_API_VERSION") or "v24.0"
    http = Http()
    since = datetime.now(timezone.utc) - timedelta(days=cfg["days"])
    rows, problems = [], []
    for username in cfg["accounts"]:
        bd = discover(http, ig_id, token, username, cfg["perAccount"], version)
        if bd.get("error"):
            problems.append(f"@{username}: {bd['error']}")
            continue
        rows += outliers(username, (bd.get("media") or {}).get("data") or [], since, cfg["minOutlier"])
    rows = sorted(rows, key=lambda r: -r["ratio"])[: cfg["top"]]
    text = report(rows, problems, cfg["days"])
    print(text)
    if args.issue:
        open_issue(text, f"Swipe file, {datetime.now(timezone.utc):%d %b %Y}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
