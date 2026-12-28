"""The impressions goal, in the daily socials report (Graham, 19 Dec 2026: "we need to get to 1 million").

config/goal.json holds the target and the window (1,000,000 views between 20 Dec 2026 and 1 Feb 2027,
Melbourne time). Every report run:

1. takes each post published inside the window (the `published` ids in queue/*.json),
2. reads that post's LIFETIME views from its platform,
3. adds them up. Nothing is built from rolling 7-day totals, so a view is counted once and none drop out.
4. writes one snapshot for today into data/goal-progress.json (the workflow commits it). A second run on
   the same day replaces today's snapshot, it never adds a second one.

What "views" means on each platform:
- Instagram: the `views` insight of the post (Reels and carousels), from Meta.
- Facebook: `post_media_view` for a photo post, `fb_reels_total_plays` for a Reel, from Meta. Older names
  are tried when Meta refuses those. Needs the Page token to carry read_insights.
- TikTok and YouTube: `views` from Zernio's analytics (its Analytics add-on). A TikTok that went to the
  inbox as a draft and was then posted by hand has no API numbers: it counts once it is marked posted
  (published.tiktok.handPosted, from the Content Lab) or listed in data/tiktok-views.json, and its views
  come from that file (read off the public profile in a browser: TikTok shows no numbers to a script).

Lane accounts (publish/accounts.py): posts in queue/lanes/<lane>/ count in the total like any other post,
each read with its own lane's token, and a "By account" line splits the total when a lane has posted.

A platform whose numbers can't be read shows "no data", never 0. A post that was read on an earlier day
keeps its last reading until it can be read again.

    python -m publish.goal            # prints the section (reads the platforms, writes nothing)
"""
from __future__ import annotations

import json
import math
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from . import accounts
from .common import PublishError, SkipForNow
from .http import Http

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "goal.json"
DATA = ROOT / "data" / "goal-progress.json"
HAND = ROOT / "data" / "tiktok-views.json"
MEL = ZoneInfo("Australia/Melbourne")
NAMES = {"instagram": "Instagram", "facebook": "Facebook", "tiktok": "TikTok", "youtube": "YouTube"}
PLATFORMS = ("instagram", "facebook", "tiktok", "youtube")
VIDEOS = {"story-video", "scene-video", "race-video", "reel"}
OLD_AFTER_DAYS = 14      # a post this old is re-read every third day: its count has all but stopped moving
WORKERS = 6
FB_POST_METRICS = ("post_media_view", "post_impressions")
FB_REEL_METRICS = ("fb_reels_total_plays", "blue_reels_play_count", "total_video_views")


def _t(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def load_config(path: Path = CONFIG) -> dict:
    cfg = json.loads(path.read_text(encoding="utf-8"))
    return {"target": int(cfg["target"]), "start": _t(cfg["start"]), "end": _t(cfg["end"]),
            "platforms": tuple(cfg.get("platforms") or PLATFORMS)}


def load_history(path: Path = DATA) -> dict:
    try:
        h = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        h = {}
    return {"days": list(h.get("days") or []), "posts": dict(h.get("posts") or {})}


def family(spec: dict) -> str:
    """The style family: the format, plus data.scene or data.mode for the short videos (as engine/mix.py)."""
    f = spec.get("format", "") or "?"
    d = spec.get("data") or {}
    if f == "scene-video":
        return f"{f}:{d.get('scene') or 'kinetic'}"
    if f == "race-video" and d.get("mode"):
        return f"{f}:{d['mode']}"
    return f


def load_hand(path: Path = HAND) -> dict:
    """{spec id: {"url", "views", "read", ...}} for TikToks posted by hand from the inbox."""
    try:
        return json.loads(path.read_text()).get("videos") or {}
    except (OSError, ValueError):
        return {}


def window_posts(specs: list[dict], cfg: dict, hand: dict | None = None) -> list[dict]:
    """One row per post per platform that went out inside the goal window. Drafts are not posts, unless a
    TikTok draft was then posted by hand (handPosted, or listed in data/tiktok-views.json)."""
    hand = hand or {}
    rows = []
    for spec in specs:
        sid = spec.get("id", "?")
        for platform, entry in (spec.get("published") or {}).items():
            if platform not in cfg["platforms"] or not isinstance(entry, dict):
                continue
            if not entry.get("id") or not entry.get("at"):
                continue
            by_hand = False
            if "inbox" in str(entry.get("platform_id", "")):
                if platform != "tiktok" or not (entry.get("handPosted") or sid in hand):
                    continue
                by_hand = True
            at = _t(entry.get("handPosted") or (hand.get(sid) or {}).get("posted") or entry["at"]) if by_hand \
                else _t(entry["at"])
            if cfg["start"] <= at < cfg["end"]:
                rows.append({"key": f"{sid}/{platform}", "id": sid, "platform": platform,
                             "post_id": str(entry["id"]), "at": at, "spec": spec, "hand": by_hand,
                             "account": accounts.lane_of(spec) or accounts.MAIN})
    return rows


def hand_readings(rows: list[dict], hand: dict) -> dict:
    """{post key: {"views", "read"}} from data/tiktok-views.json, for TikToks with no API numbers."""
    out = {}
    for r in rows:
        v = hand.get(r["id"]) if r["platform"] == "tiktok" else None
        if v and isinstance(v.get("views"), int) and v.get("read"):
            out[r["key"]] = {"views": v["views"], "read": v["read"]}
    return out


# ---------------------------------------------------------------- reading views

def _insight(body: dict) -> int | None:
    for row in body.get("data") or []:
        for v in row.get("values") or []:
            if isinstance(v.get("value"), (int, float)):
                return int(v["value"])
        if isinstance(row.get("total_value", {}).get("value"), (int, float)):
            return int(row["total_value"]["value"])
    return None


def ig_views(http: Http, token: str, media_id: str) -> int | None:
    from .instagram import API_VERSION, host_for
    r = http.request("GET", f"{host_for(token)}/{API_VERSION}/{media_id}/insights",
                     params={"metric": "views", "access_token": token}, dry={"data": []})
    return _insight(r.json()) if r.status_code < 400 else None


def _meta_error(r) -> str:
    try:
        e = r.json().get("error") or {}
    except ValueError:
        e = {}
    return f"Meta {r.status_code}" + (f" {e.get('code')}" if e.get("code") else "") + \
        (f": {' '.join(str(e.get('message', '')).split())[:120]}" if e.get("message") else "")


def fb_views(http: Http, token: str, object_id: str, errors: list | None = None) -> int | None:
    """A Page photo post is "<page>_<post>"; a Reel is recorded by its video id. When nothing reads, the last
    refusal (status, code and Meta's message: never the token) goes into errors."""
    from .facebook import API_VERSION, HOST
    reel = "_" not in object_id
    path = f"{object_id}/video_insights" if reel else f"{object_id}/insights"
    for metric in (FB_REEL_METRICS if reel else FB_POST_METRICS):
        r = http.request("GET", f"{HOST}/{API_VERSION}/{path}", headers={"Authorization": f"Bearer {token}"},
                         params={"metric": metric}, dry={"data": []})
        if r.status_code < 400:
            v = _insight(r.json())
            if v is not None:
                return v
            if errors is not None:
                errors.append(f"Meta gave no number for {metric}")
        elif errors is not None:
            errors.append(_meta_error(r))
    return None


def zernio_views(http: Http, key: str, post_id: str) -> int | None:
    from .review import metrics_for
    v = metrics_for(http, key, post_id).get("views")
    return int(v) if isinstance(v, (int, float)) else None


def fetch(http: Http, rows: list[dict], known: dict, today: date) -> tuple[dict, dict]:
    """({post key: views read today}, {platform: why it could not be read}). Never raises."""
    from . import metaauth
    try:
        metaauth.setup(out=lambda *a, **k: None)
    except Exception:
        pass
    ig = os.environ.get("IG_ACCESS_TOKEN", "")
    fb = os.environ.get("FB_PAGE_TOKEN", "")
    zk = os.environ.get("ZERNIO_API_KEY", "")
    why: dict[str, str] = {}
    fb_errors: list[str] = []
    for p, have, what in (("instagram", ig, "no Instagram token"), ("facebook", fb, "no Facebook Page token"),
                          ("tiktok", zk, "no Zernio key"), ("youtube", zk, "no Zernio key")):
        if not have:
            why[p] = what

    def lane_token(row: dict) -> str:
        try:
            return (metaauth.lane_page(row["account"]) if row["platform"] == "facebook"
                    else metaauth.lane_instagram(row["account"]))[1]
        except SkipForNow:
            return ""

    def one(row: dict):
        p = row["platform"]
        lane = row.get("account", accounts.MAIN) != accounts.MAIN
        if lane and p in ("instagram", "facebook"):
            # a lane's post is read with that lane's own Page token, never the main account's
            token = lane_token(row)
            if not token:
                return row["key"], None
            try:
                return row["key"], (ig_views if p == "instagram" else fb_views)(http, token, row["post_id"])
            except Exception:
                return row["key"], None
        if p in why or row.get("hand"):
            return row["key"], None   # a hand-posted TikTok is read from data/tiktok-views.json
        age = (today - row["at"].astimezone(MEL).date()).days
        if age > OLD_AFTER_DAYS and age % 3 and row["key"] in known:
            return row["key"], None  # keeps its last reading
        try:
            if p == "instagram":
                return row["key"], ig_views(http, ig, row["post_id"])
            if p == "facebook":
                return row["key"], fb_views(http, fb, row["post_id"], fb_errors)
            return row["key"], zernio_views(http, zk, row["post_id"])
        except PublishError as e:
            if "402" in str(e):
                why["tiktok"] = why["youtube"] = "Zernio's Analytics add-on is off"
            return row["key"], None
        except Exception:
            return row["key"], None

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        got = dict(pool.map(one, rows))
    fb_rows = [r["key"] for r in rows if r["platform"] == "facebook" and r.get("account", accounts.MAIN) == accounts.MAIN]
    if fb_rows and "facebook" not in why and fb_errors and all(got.get(k) is None for k in fb_rows):
        why["facebook"] = max(set(fb_errors), key=fb_errors.count)
    return {k: v for k, v in got.items() if v is not None}, why


# ---------------------------------------------------------------- the sums

def tally(cfg: dict, rows: list[dict], read: dict, why: dict, history: dict, now: datetime,
          hand: dict | None = None) -> dict:
    """Everything the report prints, from today's readings and the earlier snapshots. Pure."""
    today = now.astimezone(MEL).date()
    known = {k: dict(v) for k, v in history["posts"].items()}
    known.update(hand_readings(rows, hand or {}))
    for k, v in read.items():
        known[k] = {"views": v, "read": today.isoformat()}
    per: dict[str, dict] = {}
    for p in cfg["platforms"]:
        mine = [r for r in rows if r["platform"] == p]
        have = [r for r in mine if r["key"] in known]
        fresh = [r for r in mine if r["key"] in read]
        last = max((known[r["key"]]["read"] for r in have), default=None)
        per[p] = {"posts": len(mine), "read": len(have), "fresh": len(fresh), "last": last, "why": why.get(p, ""),
                  "views": sum(known[r["key"]]["views"] for r in have) if have else (0 if not mine else None)}
    total = sum(v["views"] or 0 for v in per.values())
    start_day, end_day = cfg["start"].astimezone(MEL).date(), cfg["end"].astimezone(MEL).date()
    days_left = max(0.0, (cfg["end"] - now).total_seconds() / 86400)
    # earlier points: the start (0 views) and every snapshot before today
    points = [(start_day, 0)] if start_day < today else []
    points += [(date.fromisoformat(d["date"]), int(d.get("total") or 0)) for d in history["days"]
               if d.get("date") and date.fromisoformat(d["date"]) < today]
    points.sort()
    prev = points[-1] if points else None
    inside = [pt for pt in points if pt[0] >= today - timedelta(days=7)]
    base = inside[0] if inside else prev
    avg = None
    if base:
        avg = max(0.0, (total - base[1]) / max(1, (today - base[0]).days))
    remaining = max(0, cfg["target"] - total)
    needed = remaining / days_left if days_left > 0 else None
    projected = None if avg is None else total + avg * days_left
    if total >= cfg["target"]:
        verdict = "reached"
    elif projected is None:
        verdict = "early"
    else:
        verdict = "on track" if projected >= cfg["target"] else "behind"
    by_spec: dict[str, dict] = {}
    for r in rows:
        if r["key"] in known:
            e = by_spec.setdefault(r["id"], {"id": r["id"], "views": 0, "spec": r["spec"], "at": r["at"]})
            e["views"] += known[r["key"]]["views"]
            e["at"] = min(e["at"], r["at"])
    by_account: dict[str, dict] = {}
    for r in rows:
        a = by_account.setdefault(r.get("account", accounts.MAIN), {"posts": 0, "views": 0})
        a["posts"] += 1
        a["views"] += known[r["key"]]["views"] if r["key"] in known else 0
    fams: dict[str, list[int]] = {}
    for e in by_spec.values():
        fams.setdefault(family(e["spec"]), []).append(e["views"])
    return {"target": cfg["target"], "today": today, "end_day": end_day, "total": total, "per": per,
            "days_left": days_left, "needed": needed, "avg": avg, "avg_days": (today - base[0]).days if base else 0,
            "gain": None if prev is None else total - prev[1], "gain_since": prev[0] if prev else None,
            "projected": projected, "verdict": verdict, "known": known, "accounts": by_account,
            "top": sorted(by_spec.values(), key=lambda e: -e["views"])[:3],
            "families": sorted(((f, sum(v) / len(v), len(v)) for f, v in fams.items()), key=lambda x: -x[1])}


def record(history: dict, st: dict) -> dict:
    """Today's snapshot. A second run on the same day replaces it."""
    day = {"date": st["today"].isoformat(), "total": st["total"],
           "views": {p: v["views"] for p, v in st["per"].items()},
           "posts": {p: v["posts"] for p, v in st["per"].items()}}
    if any(a != accounts.MAIN for a in st.get("accounts") or {}):
        day["accounts"] = {a: v["views"] for a, v in st["accounts"].items()}
    days = [d for d in history["days"] if d.get("date") != day["date"]] + [day]
    return {"days": sorted(days, key=lambda d: d["date"]), "posts": st["known"]}


def save(history: dict, path: Path = DATA) -> None:
    out = {"_about": "The impressions goal, one snapshot a day (publish/goal.py; config/goal.json). 'views' is the "
                     "lifetime views of every post published since the goal started, per platform; null means "
                     "the platform could not be read. 'posts' keeps each post's last reading.",
           "days": history["days"], "posts": history["posts"]}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- the words

def _n(v: float) -> str:
    return f"{int(round(v)):,}"


def _about(v: float) -> str:
    step = 1000 if v >= 10000 else 100 if v >= 1000 else 10
    return _n(round(v / step) * step)


def bar(share: float, cells: int = 10) -> str:
    full = min(cells, int(share * cells))
    return "▓" * full + "░" * (cells - full)


def _day(d: date) -> str:
    return f"{d.day} {d:%b}"


def hook_of(spec: dict) -> str:
    from .review import hook_of as h
    return " ".join(h(spec).split())


def lines(st: dict) -> list[str]:
    target, total = st["target"], st["total"]
    end = _day(st["end_day"])
    share = total / target if target else 0
    pct = f"{share * 100:.1f}%" if share < 0.1 else f"{share * 100:.0f}%"
    out = [f"Goal: {_n(target)} views by {end}",
           f"{bar(share)} {_n(total)} so far, {pct}"]
    missing = [NAMES[p] for p, v in st["per"].items() if v["views"] is None]
    if missing:
        out[-1] += f" (without {' or '.join(missing)}: no data)"
    if st["days_left"] <= 0:
        out.append("The window has closed." if st["verdict"] != "reached" else "Goal reached.")
    else:
        left = math.ceil(st["days_left"])
        out.append(f"{left} day{'s' if left != 1 else ''} left. Needs {_n(math.ceil(st['needed']))} a day from today.")
        bits = []
        if st["gain"] is not None:
            since = "Yesterday" if st["gain_since"] == st["today"] - timedelta(days=1) else f"Since {_day(st['gain_since'])}"
            bits.append(f"{since}: {'+' if st['gain'] >= 0 else '−'}{_n(abs(st['gain']))}")
        if st["avg"] is not None:
            bits.append(f"Average {_n(st['avg'])} a day over the last {st['avg_days']} day{'s' if st['avg_days'] != 1 else ''}")
        if bits:
            out.append(". ".join(bits) + ".")
        if st["verdict"] == "reached":
            out.append("Goal reached.")
        elif st["verdict"] == "early":
            out.append("Too early for a pace: the first full day lands tomorrow.")
        else:
            word = "On track" if st["verdict"] == "on track" else "Behind"
            out.append(f"{word}: at this pace we finish at about {_about(st['projected'])} by {end}.")
    split = []
    for p, v in st["per"].items():
        if v["views"] is None:
            split.append(f"{NAMES[p]} no data" + (f" ({v['why']})" if v["why"] else ""))
            continue
        s = f"{NAMES[p]} {_n(v['views'])}"
        if v["posts"]:
            s += f" from {v['posts']} post{'s' if v['posts'] != 1 else ''}"
            if v["read"] < v["posts"]:
                s += f", {v['posts'] - v['read']} not read yet"
            if not v["fresh"] and v["last"]:
                s += f", last read {_day(date.fromisoformat(v['last']))}"
        split.append(s)
    out.append("Split: " + "; ".join(split) + ".")
    acc = st.get("accounts") or {}
    if any(a != accounts.MAIN for a in acc):   # only once a lane account has posted
        order = [a for a in [accounts.MAIN] + accounts.lanes() if a in acc] + \
            sorted(a for a in acc if a != accounts.MAIN and a not in accounts.lanes())
        out.append("By account: " + "; ".join(
            f"{accounts.name_of(a)} {_n(acc[a]['views'])} from {acc[a]['posts']} post{'s' if acc[a]['posts'] != 1 else ''}"
            for a in order) + ".")
    if st["top"]:
        out.append("Top posts:")
        for i, e in enumerate(st["top"], 1):
            hook = hook_of(e["spec"])
            hook = hook if len(hook) <= 70 else hook[:67].rstrip() + "..."
            out.append(f"{i}. {_n(e['views'])}: \"{hook}\" ({family(e['spec'])}, {_day(e['at'].astimezone(MEL).date())})")
    if st["families"]:
        out.append("Views a post, by style: " + "; ".join(f"{f} {_n(a)} ({n})" for f, a, n in st["families"][:6]) + ".")
    out.append("Counted: lifetime views of every post since the start. Instagram views, Facebook media views "
               "and Reel plays, TikTok and YouTube views (Zernio; TikToks posted by hand from data/tiktok-views.json).")
    return out + [""]


def section(http: Http, specs: list[dict], now: datetime, *, write: bool = True,
            config_path: Path = CONFIG, data_path: Path = DATA, hand_path: Path = HAND) -> list[str]:
    """The goal lines for the socials report. Records today's snapshot when write is true."""
    cfg = load_config(config_path)
    end = _day(cfg["end"].astimezone(MEL).date())
    if now < cfg["start"]:
        start = cfg["start"].astimezone(MEL)
        return [f"Goal: {_n(cfg['target'])} views by {end}. Counting starts {start:%a} {_day(start.date())}.", ""]
    history = load_history(data_path)
    if now >= cfg["end"] and history["days"]:
        last = history["days"][-1]
        total = int(last.get("total") or 0)
        done = "Reached." if total >= cfg["target"] else "Not reached."
        return [f"Goal: {_n(cfg['target'])} views by {end}",
                f"{bar(total / cfg['target'])} Finished on {_n(total)}, {total / cfg['target'] * 100:.0f}%. {done}", ""]
    hand = load_hand(hand_path)
    rows = window_posts(specs, cfg, hand)
    read, why = fetch(http, rows, history["posts"], now.astimezone(MEL).date())
    st = tally(cfg, rows, read, why, history, now, hand)
    if write:
        save(record(history, st), data_path)
    return lines(st)


def main() -> int:
    from .social_report import load_queue
    now = datetime.now(timezone.utc)
    print("\n".join(section(Http(dry_run=False), load_queue(ROOT / "queue"), now, write=False)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
