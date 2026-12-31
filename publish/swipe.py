"""Daily breakouts scan (the swipe file): Reels from creators in our niche, and in the wider small-business
world, that beat their own usual numbers.

Graham, 22 Dec 2026: "a bank of like 1k creators in our niche, or even more broadly related, that we scan
for new videos each day, see what has stuck out." So the list holds up to `maxActive` accounts in two
niches ("web": web design studios and website builders; "broad": small-business, marketing and content
creators whose videos reach business owners). The workflow runs hourly; each run scans the accounts not
scanned for `rescanHours`, `scanPerRun` at a time, and stops early when Meta's usage header passes
`stopAtUsage` percent, so the whole list is covered about once a day. Every outlier is kept in
data/breakouts.json (engine/ideas.py turns new ones into ideas), and the morning run opens the digest issue.
Every saved row gets `relevance` (0-100, engine/relevance.py, config/relevance.json) and `series`; the digest
and the idea bank only take rows at or over the threshold that are not series repeats.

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

    python -m publish.swipe              # scans the accounts that are due, prints the report
    python -m publish.swipe --issue      # also opens the daily "swipe-file" digest issue (in Actions)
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
BREAKOUTS = ROOT / "data" / "breakouts.json"
KEEP_DAYS = 60
MENTION = __import__("re").compile(r"(?<![\w@])@([A-Za-z0-9_.]{3,30})")


def load_config() -> dict:
    cfg = {"accounts": [], "broadAccounts": [], "perAccount": 25, "days": 45, "minOutlier": 2.0, "top": 15,
           "maxActive": 30, "tryPerRun": 5, "dropAfterRuns": 6, "dropAfterErrors": 2,
           "scanPerRun": 1000, "rescanHours": 0, "stopAtUsage": 75}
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
        return {"error": f"HTTP {r.status_code} {msg[:120]}", "usage": usage_of(getattr(r, "headers", {}) or {})}
    bd = r.json().get("business_discovery") or {}
    bd["usage"] = usage_of(getattr(r, "headers", {}) or {})
    return bd


def usage_of(headers) -> int:
    """The highest percentage in Meta's rate-limit headers (x-app-usage, x-business-use-case-usage), 0 if none."""
    top = 0
    for name in ("x-app-usage", "x-business-use-case-usage", "x-ad-account-usage"):
        raw = headers.get(name) if hasattr(headers, "get") else None
        if not raw:
            continue
        try:
            val = json.loads(raw)
        except ValueError:
            continue
        stack = [val]
        while stack:
            v = stack.pop()
            if isinstance(v, dict):
                for k, x in v.items():
                    if isinstance(x, (int, float)) and k in ("call_count", "total_cputime", "total_time"):
                        top = max(top, int(x))
                    elif isinstance(x, (dict, list)):
                        stack.append(x)
            elif isinstance(v, list):
                stack.extend(v)
    return top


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
    st.setdefault("niche", {})
    # Business Discovery sometimes answers "Invalid user id" for real creator accounts; give each
    # account dropped that way one more try (once ever), and candidates two tries before dropping.
    retried = st.setdefault("retried", [])
    for a, why in list(st["dropped"].items()):
        if "Invalid user id" in why and a not in retried and a not in cfg.get("block", []):
            del st["dropped"][a]
            retried.append(a)
            if a not in st["candidates"]:
                st["candidates"].append(a)
    for a in cfg.get("block", []):  # off-topic accounts: never scanned again
        a = a.lower().lstrip("@")
        st["active"].pop(a, None)
        if a in st["candidates"]:
            st["candidates"].remove(a)
        st["dropped"][a] = "blocked in config/swipe.json (off-topic)"
    for niche, key in (("web", "accounts"), ("broad", "broadAccounts")):
        for a in cfg.get(key, []):  # seeds from config/swipe.json join once; a dropped one stays dropped
            a = a.lower().lstrip("@")
            st["niche"].setdefault(a, niche)
            if a not in st["active"] and a not in st["dropped"] and a not in st["candidates"]:
                st["candidates"].append(a)
    return st


def due(st: dict, cfg: dict, now: datetime) -> list[str]:
    """Accounts to scan this run: active ones not scanned for rescanHours (oldest first), then new candidates."""
    cutoff = (now - timedelta(hours=cfg["rescanHours"])).isoformat()
    stale = sorted((a for a, v in st["active"].items() if (v.get("lastScan") or "") <= cutoff),
                   key=lambda a: st["active"][a].get("lastScan") or "")
    room = max(0, cfg["maxActive"] - len(st["active"]))
    return stale[: cfg["scanPerRun"]] + st["candidates"][: min(cfg["tryPerRun"], room or cfg["tryPerRun"])]


def _relevance():
    """engine/relevance.py (scores breakouts for usefulness to Pryce's content and groups series)."""
    if str(ROOT / "engine") not in sys.path:
        sys.path.insert(0, str(ROOT / "engine"))
    import relevance
    return relevance


def keep_breakouts(rows: list[dict], now: datetime, path: Path = BREAKOUTS) -> list[dict]:
    """Merge this run's outliers into data/breakouts.json (one row per post, newest numbers win, 60 days kept).
    Returns the rows seen for the first time."""
    old = json.loads(path.read_text()).get("rows", []) if path.is_file() else []
    by_url = {r["url"]: r for r in old if r.get("url")}
    fresh = []
    stamp = now.strftime("%Y-%m-%dT%H:%MZ")
    for r in rows:
        if not r.get("url"):
            continue
        keep = dict(r)  # media is a short-lived video address, kept so the morning digest can measure pace
        if r["url"] in by_url:
            keep["firstSeen"] = by_url[r["url"]].get("firstSeen", stamp)
        else:
            keep["firstSeen"] = stamp
            fresh.append(keep)
        by_url[r["url"]] = keep
    cutoff = (now - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%d")
    rows_out = sorted((r for r in by_url.values() if (r.get("at") or "9") >= cutoff), key=lambda r: (r.get("firstSeen", ""), -r.get("ratio", 0)), reverse=True)
    _relevance().annotate(rows_out)  # every row, old ones too: relevance 0-100 and series (config/relevance.json)
    path.write_text(json.dumps({"_about": "Outlier Reels found by publish/swipe.py (x = views over the account's own median). engine/ideas.py turns new ones into ideas. Internal analysis only: borrow structure, never words, footage, music or looks.", "rows": rows_out}, indent=1, ensure_ascii=False) + "\n")
    return fresh


def update_state(st: dict, cfg: dict, results: dict[str, dict], today: str) -> list[str]:
    """results: account -> {"error"} or {"reels", "outliers", "mentions"}. Returns what changed."""
    notes = []
    for acct, r in results.items():
        if acct in st["candidates"]:
            st["candidates"].remove(acct)
            tries = st.setdefault("tries", {})
            if r.get("error") and tries.get(acct, 0) < 1 and acct not in st.get("retried", []):
                tries[acct] = tries.get(acct, 0) + 1
                st["candidates"].append(acct)  # one more try on a later run
                continue
            tries.pop(acct, None)
            if r.get("error") or r.get("reels", 0) < 4:
                st["dropped"][acct] = f"{today}: tried, {r.get('error') or 'fewer than 4 Reels'}"
                notes.append(f"Tried @{acct}: not added ({r.get('error') or 'fewer than 4 Reels'}).")
                continue
            if len(st["active"]) >= cfg["maxActive"]:
                st["candidates"].append(acct)
                continue
            st["active"][acct] = {"added": today, "runs": 0, "outliers": 0, "lastOutlier": None, "errors": 0,
                                  "niche": st.get("niche", {}).get(acct, "web")}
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
        a["lastScan"] = r.get("scannedAt") or today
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
                st.setdefault("niche", {}).setdefault(m, a.get("niche", "web"))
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
    out = [f"New breakouts since yesterday: Reels from the last {days} days that beat their own account's median "
           "(web = web design studios and website builders; broad = small-business, marketing and content creators). "
           "Instagram Business Discovery, public numbers; pace measured from the video itself.", ""]
    if rows:
        out += ["| x median | relevance | niche | account | views | comments | hook (first caption line) | pace | link |", "|---|---|---|---|---|---|---|---|---|"]
        for r in rows:
            hook = r["hook"].replace("|", "/")
            out.append(f"| {r['ratio']} | {r.get('relevance', '')} | {r.get('niche', '')} | @{r['account']} | {r['views'] or ''} | {r['comments'] or ''} | {hook} | "
                       f"{r.get('pace', '')} | [open]({r['url']}) |")
    else:
        out.append("No clear, relevant outliers this time.")
    if problems:
        out += ["", "Accounts that couldn't be read this run:", ""]
        out += [f"- {p}" for p in problems]
    if changes:
        out += ["", "**The account list, learning** (data/swipe-state.json):", ""] + [f"- {c}" for c in changes]
    out += ["", "These are also in data/breakouts.json and, as status \"breakout\", in the idea bank (data/ideas.json). "
            "Writer: give the best ones a Pryce angle there (WRITER.md \"Idea bank\"), mostly top of funnel.",
            "", "Writer: watch the top 5. For each, write down the hook's structure (a number, a time, a quote, "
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
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=cfg["days"])
    st = load_state(cfg)
    rows, problems, results, stopped = [], [], {}, ""
    todo = due(st, cfg, now)
    for username in todo:
        bd = discover(http, ig_id, token, username, cfg["perAccount"], version)
        if bd.get("error"):
            problems.append(f"@{username}: {bd['error']}")
            results[username] = {"error": bd["error"]}
            if "limit reached" in bd["error"].lower() or "rate limit" in bd["error"].lower():
                stopped = f"Meta's rate limit answered ({bd['error'][:80]}); the rest wait for the next run."
                results.pop(username)
                break
            continue
        media = (bd.get("media") or {}).get("data") or []
        niche = st["active"].get(username, {}).get("niche") or st["niche"].get(username, "web")
        found = outliers(username, media, since, cfg["minOutlier"])
        for f in found:
            f["niche"] = niche
        rows += found
        results[username] = {"reels": sum(1 for m in media if m.get("media_product_type") == "REELS"),
                             "outliers": len(found), "mentions": [m for r in found for m in r["mentions"]],
                             "scannedAt": now.isoformat()}
        if bd.get("usage", 0) >= cfg["stopAtUsage"]:
            stopped = f"Meta's usage reached {bd['usage']}%; the rest wait for the next run."
            break
    changes = update_state(st, cfg, results, now.strftime("%Y-%m-%d"))
    STATE.write_text(json.dumps(st, indent=1, sort_keys=True) + "\n")
    fresh = keep_breakouts(rows, now)
    print(f"Scanned {len(results)} of {len(todo)} due accounts ({len(st['active'])} active, {len(st['candidates'])} waiting); "
          f"{len(rows)} outliers, {len(fresh)} new. {stopped}")
    if args.issue:  # the morning digest: everything first seen in the last day
        day_ago = (now - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%MZ")
        all_rows = json.loads(BREAKOUTS.read_text()).get("rows", []) if BREAKOUTS.is_file() else []
        rows = [r for r in all_rows if r.get("firstSeen", "") >= day_ago]
    else:
        rows = fresh
    rows = _relevance().visible(rows)  # off-topic, non-English, bait and series repeats stay out of the digest
    # web design studios and website builders first, then broad creators (coordinator call, 1 Jan 2027:
    # 303 of the first 414 breakouts were broad business creators, mostly motivational clips)
    rows = sorted(rows, key=lambda r: (r.get("niche") != "web", -(r.get("relevance") or 0), -r["ratio"]))[: cfg["top"]]
    if args.issue:
        watch(rows)
    text = report(rows, problems[:30] + ([f"...and {len(problems) - 30} more"] if len(problems) > 30 else []), cfg["days"], changes[:40])
    print(text)
    if args.issue:
        open_issue(text, f"Breakouts, {datetime.now(timezone.utc):%d %b %Y}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
