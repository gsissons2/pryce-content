"""Weekly swipe file: Reels from other website builders and web design studios that beat their own usual numbers.

Our niche is web design and website builders (Graham, 18 Dec 2026): accounts like ours that sell
websites. The audience we write for stays accommodation and trades owners; the swipe file is about
how the best web design accounts make videos that travel.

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

from . import metaauth
from .http import Http

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "swipe.json"
HOST = "https://graph.facebook.com"
LABEL = "swipe-file"
MEDIA_FIELDS = "caption,like_count,comments_count,view_count,media_product_type,media_url,permalink,timestamp"
STATE = ROOT / "data" / "swipe-state.json"
MENTION = __import__("re").compile(r"(?<![\w@])@([A-Za-z0-9_.]{3,30})")


def load_config() -> dict:
    cfg = {"accounts": [], "perAccount": 25, "days": 45, "minOutlier": 2.0, "top": 15,
           "maxActive": 30, "tryPerRun": 5, "dropAfterRuns": 6, "dropAfterErrors": 2}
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
                        "hook": hook_of(m.get("caption", "")), "url": m.get("permalink"), "at": m["timestamp"][:10],
                        "media": m.get("media_url"), "mentions": MENTION.findall(m.get("caption") or "")})
    return out


# The account list improves itself -------------------------------------------
def load_state(cfg: dict) -> dict:
    st = json.loads(STATE.read_text()) if STATE.is_file() else {"active": {}, "candidates": [], "dropped": {}}
    for a in cfg["accounts"]:  # seeds from config/swipe.json join once; a dropped one stays dropped
        a = a.lower()
        if a not in st["active"] and a not in st["dropped"] and a not in st["candidates"]:
            st["candidates"].append(a)
    return st


def update_state(st: dict, cfg: dict, results: dict[str, dict], today: str) -> list[str]:
    """results: account -> {"error"} or {"reels", "outliers", "mentions"}. Returns what changed."""
    notes = []
    for acct, r in results.items():
        if acct in st["candidates"]:
            st["candidates"].remove(acct)
            if r.get("error") or r.get("reels", 0) < 4:
                st["dropped"][acct] = f"{today}: tried, {r.get('error') or 'fewer than 4 Reels'}"
                notes.append(f"Tried @{acct}: not added ({r.get('error') or 'fewer than 4 Reels'}).")
                continue
            if len(st["active"]) >= cfg["maxActive"]:
                st["candidates"].append(acct)
                continue
            st["active"][acct] = {"added": today, "runs": 0, "outliers": 0, "lastOutlier": None, "errors": 0}
            notes.append(f"Added @{acct}.")
        a = st["active"].get(acct)
        if a is None:
            continue
        if r.get("error"):
            a["errors"] += 1
            if a["errors"] >= cfg["dropAfterErrors"]:
                st["dropped"][acct] = f"{today}: unreadable {a['errors']} runs in a row ({r['error']})"
                del st["active"][acct]
                notes.append(f"Dropped @{acct}: couldn't be read {a['errors']} runs in a row.")
            continue
        a["errors"], a["runs"] = 0, a["runs"] + 1
        if r.get("outliers"):
            a["outliers"] += r["outliers"]
            a["lastOutlier"], a["dry"] = today, 0
        else:
            a["dry"] = a.get("dry", 0) + 1
            if a["dry"] >= cfg["dropAfterRuns"]:
                st["dropped"][acct] = f"{today}: no outlier Reel in {a['dry']} runs"
                del st["active"][acct]
                notes.append(f"Dropped @{acct}: no standout Reel in {cfg['dropAfterRuns']} weeks.")
        for m in r.get("mentions", []):  # accounts the winners tag or credit are worth a look
            m = m.lower().rstrip(".")
            if m not in st["active"] and m not in st["dropped"] and m not in st["candidates"]:
                st["candidates"].append(m)
                notes.append(f"Will try @{m} next run (mentioned in a standout Reel by @{acct}).")
    return notes


def watch(rows: list[dict], n: int = 5) -> None:
    """'Watch' the top Reels: download each and measure its pace with engine/reference.py."""
    import subprocess
    import tempfile
    sys.path.insert(0, str(ROOT / "engine"))
    try:
        import reference
    except ImportError:
        return
    for r in rows[:n]:
        if not r.get("media"):
            continue
        try:
            with tempfile.TemporaryDirectory() as td:
                clip = Path(td) / "clip.mp4"
                resp = requests.get(r["media"], timeout=60)
                resp.raise_for_status()
                clip.write_bytes(resp.content)
                dur = reference.duration(clip)
                c = reference.card(r["account"], dur, reference.cuts(clip, 0.3), [])
                r["pace"] = f"{c['seconds']} s, {c['cuts']} cuts ({c['cutsInFirst3s']} in first 3 s), avg shot {c['avgShotSecs']} s"
        except (requests.RequestException, subprocess.CalledProcessError, ValueError, OSError):
            continue


def report(rows: list[dict], problems: list[str], days: int, changes: list[str] | None = None) -> str:
    out = [f"Reels from web design studios and website builders, last {days} days, that beat their own "
           "account's median by 2x or more (Instagram Business Discovery, public numbers; pace measured "
           "from the video itself).", ""]
    if rows:
        out += ["| x median | account | views | comments | hook (first caption line) | pace | link |", "|---|---|---|---|---|---|---|"]
        for r in rows:
            hook = r["hook"].replace("|", "/")
            out.append(f"| {r['ratio']} | @{r['account']} | {r['views'] or ''} | {r['comments'] or ''} | {hook} | "
                       f"{r.get('pace', '')} | [open]({r['url']}) |")
    else:
        out.append("No clear outliers this time.")
    if problems:
        out += ["", "Accounts that couldn't be read this run:", ""]
        out += [f"- {p}" for p in problems]
    if changes:
        out += ["", "**The account list, learning** (data/swipe-state.json):", ""] + [f"- {c}" for c in changes]
    out += ["", "Writer: watch the top 5. For each, write down the hook's structure (a number, a time, a quote, "
            "an opinion, a question), how fast it gets to the point and how it ends. Use 2 of those structures "
            "in next batch's hooks, made for accommodation and trades owners, and name them in the PR body. Copy structure only: never their words, "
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
    metaauth.setup()
    token, ig_id = os.environ.get("SWIPE_TOKEN", ""), os.environ.get("SWIPE_IG_USER_ID", "")
    if not (token and ig_id):
        print("Swipe file skipped: SWIPE_TOKEN and SWIPE_IG_USER_ID aren't set yet (see docs/SETUP.md).")
        return 0
    version = os.environ.get("FB_API_VERSION") or "v24.0"
    http = Http()
    since = datetime.now(timezone.utc) - timedelta(days=cfg["days"])
    st = load_state(cfg)
    rows, problems, results = [], [], {}
    for username in list(st["active"]) + st["candidates"][: cfg["tryPerRun"]]:
        bd = discover(http, ig_id, token, username, cfg["perAccount"], version)
        if bd.get("error"):
            problems.append(f"@{username}: {bd['error']}")
            results[username] = {"error": bd["error"]}
            continue
        media = (bd.get("media") or {}).get("data") or []
        found = outliers(username, media, since, cfg["minOutlier"])
        rows += found
        results[username] = {"reels": sum(1 for m in media if m.get("media_product_type") == "REELS"),
                             "outliers": len(found), "mentions": [m for r in found for m in r["mentions"]]}
    changes = update_state(st, cfg, results, datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    STATE.write_text(json.dumps(st, indent=1, sort_keys=True) + "\n")
    rows = sorted(rows, key=lambda r: -r["ratio"])[: cfg["top"]]
    watch(rows)
    text = report(rows, problems, cfg["days"], changes)
    print(text)
    if args.issue:
        open_issue(text, f"Swipe file, {datetime.now(timezone.utc):%d %b %Y}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
