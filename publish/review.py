"""Monday review: how last week's posts did, written to a GitHub issue the Friday writer reads.

Pulls per-post numbers from Zernio's analytics (GET /v1/analytics?postId=...), which covers the
TikTok and YouTube posts Zernio published and any Instagram posts once Instagram is connected
in Zernio. Groups by format, hook style variant and design, and lists the top and bottom posts.

    python -m publish.review --days 7            # prints the report
    python -m publish.review --days 7 --issue    # also opens the "weekly-review" issue (in Actions)

Off until the repository variable WEEKLY_REVIEW is "on" (see docs/IMPROVE.md).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

from .common import PublishError
from .http import Http
from . import zernio

ROOT = Path(__file__).resolve().parent.parent
LABEL = "weekly-review"
METRICS = ("views", "likes", "comments", "shares", "saves")


def posted_in_window(queue: Path, since: datetime) -> list[tuple[dict, str, dict]]:
    rows = []
    for path in sorted(queue.glob("*.json")):
        try:
            spec = json.loads(path.read_text())
        except ValueError:
            continue
        for platform, entry in (spec.get("published") or {}).items():
            if not isinstance(entry, dict) or not entry.get("id") or not entry.get("at"):
                continue
            at = datetime.fromisoformat(entry["at"].replace("Z", "+00:00"))
            if at >= since:
                rows.append((spec, platform, entry))
    return rows


def metrics_for(http: Http, key: str, post_id: str) -> dict:
    r = http.request("GET", f"{zernio.BASE}/analytics", headers={"Authorization": f"Bearer {key}"},
                     params={"postId": post_id}, dry={"analytics": {}})
    if r.status_code == 402:
        raise PublishError("Zernio says analytics needs its Analytics add-on on this plan (HTTP 402)")
    if r.status_code == 404:
        return {}
    body = http.check(r, f"Zernio analytics {post_id}").json()
    a = body.get("analytics")
    if a is None and isinstance(body.get("posts"), list) and body["posts"]:
        a = body["posts"][0].get("analytics")
    return a or {}


def score(m: dict) -> float:
    """Saves and shares count most: they're what the platforms reward and what signals intent."""
    return (m.get("views") or 0) * 0.01 + (m.get("likes") or 0) + 3 * (m.get("comments") or 0) \
        + 5 * (m.get("shares") or 0) + 5 * (m.get("saves") or 0)


def report(rows: list[dict], days: int) -> str:
    if not rows:
        return f"No posts with numbers in the last {days} days."
    out = [f"Posts published in the last {days} days, with Zernio's numbers at the time of this run.", "",
           "| post | platform | format | variant | hook | views | avg watch s | completion | likes | comments | shares | saves |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: -score(r["m"])):
        m = r["m"]
        watch = m.get("igReelsAvgWatchTime")
        comp = m.get("completionRate")
        out.append(f"| {r['id']} | {r['platform']} | {r['format']} | {r['variant'] or ''} | {r['hook'][:50]} | "
                   f"{m.get('views', '')} | {'' if watch is None else round(watch / 1000, 1)} | "
                   f"{'' if comp is None else comp} | " + " | ".join(str(m.get(k, '')) for k in METRICS[1:]) + " |")
    groups: dict[str, list[float]] = {}
    for r in rows:
        for g in (f"format {r['format']}", f"variant {r['variant']}" if r["variant"] else None):
            if g:
                groups.setdefault(g, []).append(score(r["m"]))
    out += ["", "**Averages** (score = views/100 + likes + 3×comments + 5×shares + 5×saves):", ""]
    for g, v in sorted(groups.items()):
        out.append(f"- {g}: {sum(v) / len(v):.1f} over {len(v)} posts")
    best, worst = rows and max(rows, key=lambda r: score(r["m"])), min(rows, key=lambda r: score(r["m"]))
    out += ["", f"Best: {best['id']} on {best['platform']}. Worst: {worst['id']} on {worst['platform']}.",
            "", "Friday writer: read this, say in the PR body what you're repeating from the best posts and "
            "what you're dropping from the worst, then close this issue."]
    return "\n".join(out)


def open_issue(body: str, title: str) -> None:
    repo, token = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"]
    r = requests.post(f"https://api.github.com/repos/{repo}/issues", timeout=30,
                      headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
                      json={"title": title, "body": body, "labels": [LABEL]})
    r.raise_for_status()
    print(f"opened issue #{r.json()['number']}")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--issue", action="store_true")
    args = ap.parse_args(argv)
    key = os.environ.get("ZERNIO_API_KEY", "")
    http = Http(dry_run=not key)
    since = datetime.now(timezone.utc) - timedelta(days=args.days)
    rows = []
    for spec, platform, entry in posted_in_window(ROOT / "queue", since):
        m = metrics_for(http, key, str(entry["id"]))
        rows.append({"id": spec["id"], "platform": platform, "format": spec.get("format", ""),
                     "variant": (spec.get("experiment") or {}).get("variant"),
                     "hook": str((spec.get("data") or {}).get("hook") or ((spec.get("data") or {}).get("beats") or [{}])[0].get("text") or ""),
                     "m": m})
    text = report(rows, args.days)
    print(text)
    if args.issue:
        open_issue(text, f"Weekly review, week to {datetime.now(timezone.utc):%d %b %Y}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except PublishError as e:
        print(f"error: {e}", file=sys.stderr)
        sys.exit(1)
