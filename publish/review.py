"""Monday review: how last week's posts did, written to a GitHub issue the Friday writer reads.

Pulls per-post numbers from Zernio (GET /v2/metrics/posts?postId=...), which covers the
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
from . import metaauth, zernio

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
    """A Zernio post's latest numbers (views, likes, comments, shares, saves, ...) from GET /v2/metrics/posts.
    Numbers Zernio has not synced yet are left out."""
    r = http.request("GET", f"{zernio.BASE}/metrics/posts", headers={"Authorization": f"Bearer {key}"},
                     params={"postId": post_id}, dry={"data": []})
    if r.status_code == 402:
        raise PublishError("Zernio says analytics needs its Analytics add-on on this plan (HTTP 402)")
    if r.status_code == 404:
        return {}
    body = http.check(r, f"Zernio metrics {post_id}").json()
    rows = [row for row in zernio.rows_of(body) if str(row.get("postId") or "") in ("", str(post_id))]
    out: dict = {}
    for row in rows:
        for k, v in (row.get("metrics") or {}).items():
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                out[k] = out.get(k, 0) + v
    return out


IG_HOST = "https://graph.instagram.com"
IG_METRICS = "views,reach,likes,comments,shares,saved"


def ig_metrics_for(http: Http, token: str, media_id: str) -> dict:
    """Instagram's own insights for a post we published direct (no Zernio needed)."""
    from .instagram import API_VERSION, host_for
    r = http.request("GET", f"{host_for(token)}/{API_VERSION}/{media_id}/insights",
                     params={"metric": IG_METRICS, "access_token": token}, dry={"data": []})
    if r.status_code >= 400:
        return {}
    out = {}
    for row in r.json().get("data") or []:
        vals = row.get("values") or [{}]
        out["saves" if row.get("name") == "saved" else row.get("name")] = vals[0].get("value")
    return out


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
            ""] + variant_section(rows) + remix_section(rows) + [
            "", "Writer: read this, say in the PR body what you're repeating from the best posts and "
            "what you're dropping from the worst, queue the remixes above, then close this issue."]
    return "\n".join(out)


def winners(rows: list[dict], top: int = 3) -> list[dict]:
    """Posts that clearly beat the rest: at least twice the median score and a real signal
    (a comment, a save or share, or 300+ views). Best post per spec only."""
    if not rows:
        return []
    scores = sorted(score(r["m"]) for r in rows)
    median = scores[len(scores) // 2]
    best: dict[str, dict] = {}
    for r in rows:
        m, sc = r["m"], score(r["m"])
        signal = (m.get("comments") or 0) + (m.get("saves") or 0) + (m.get("shares") or 0) >= 1 or (m.get("views") or 0) >= 300
        if signal and sc >= 2 * median and (r["id"] not in best or sc > score(best[r["id"]]["m"])):
            best[r["id"]] = r
    return sorted(best.values(), key=lambda r: -score(r["m"]))[:top]


def hook_of(spec: dict) -> str:
    """The opening line a viewer gets: the cover hook, the number flash's hook, or the first beat's words."""
    d = spec.get("data") or {}
    hook = d.get("hook") or (d.get("flash") or {}).get("hook") or ((d.get("beats") or [{}])[0].get("text")) \
        or ((d.get("beats") or [{}])[0].get("vo")) or ""
    return str(hook.get("text", "") if isinstance(hook, dict) else hook)


def variant_section(rows: list[dict]) -> list[str]:
    """Hook variants ("variantOf": "<first id>", WRITER.md "Daily mix"): each idea's edits side by side, and
    which opening line won. A spec's score is its average over the platforms it has numbers for."""
    per_spec: dict[str, dict] = {}
    for r in rows:
        e = per_spec.setdefault(r["id"], {"scores": [], "hook": r.get("hook", ""), "root": r.get("variantOf") or r["id"],
                                          "format": r.get("format", "")})
        e["scores"].append(score(r["m"]))
    groups: dict[str, list[str]] = {}
    for sid, e in per_spec.items():
        groups.setdefault(e["root"], []).append(sid)
    out = []
    for root, ids in sorted(groups.items()):
        if not any(per_spec[i]["root"] != i for i in ids):
            continue  # no variant of this post in the window
        avg = {i: sum(per_spec[i]["scores"]) / len(per_spec[i]["scores"]) for i in ids}
        ranked = sorted(ids, key=lambda i: -avg[i])
        out.append(f"- Idea `{root}`:" + ("" if root in ids else " (the first edit was posted before this window)"))
        for i in ranked:
            e = per_spec[i]
            label = "first edit" if i == root else "variant"
            out.append(f"  - `{i}` ({label}, {e['format']}): \"{e['hook'][:60]}\" scored {avg[i]:.1f}")
        if len(ranked) < 2:
            out.append("  - Nothing to compare it with yet.")
        elif avg[ranked[0]] == avg[ranked[1]]:
            out.append("  - No winner: the top two scored the same.")
        else:
            out.append(f"  - Winner: `{ranked[0]}`, \"{per_spec[ranked[0]]['hook'][:60]}\". "
                       "It goes on the grid next week as a story video or carousel.")
    return (["**Hook variants** (same idea, different opening):", ""] + out + [""]) if out else []


def remix_section(rows: list[dict]) -> list[str]:
    """Ripping-style "repurpose the winners": each winner becomes 2 or 3 new posts next week."""
    win = winners(rows)
    if not win:
        return ["**Remix:** no post clearly beat the rest this week (needs 2x the median score and a comment, "
                "save, share or 300+ views). Keep the mix."]
    out = ["**Remix these winners next week** (tag each new spec `\"remixOf\": \"<id>\"`):", ""]
    for r in win:
        other = "a carousel" if "video" in r["format"] else "a story-video"
        out += [f"- `{r['id']}` ({r['format']} on {r['platform']}, hook: \"{r['hook'][:60]}\")",
                f"  1. Same angle, new hook: a different opening line for the same loss, new business, same format.",
                f"  2. Same hook, other format: turn it into {other}.",
                f"  3. Same idea, other industry: the same problem for a different accommodation or trade business."]
    return out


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
    ap.add_argument("--calibrate", action="store_true", help="teach the pre-post check from these results (engine/calibrate.py)")
    args = ap.parse_args(argv)
    metaauth.setup()
    key = os.environ.get("ZERNIO_API_KEY", "")
    ig_token = os.environ.get("IG_ACCESS_TOKEN", "")
    http = Http(dry_run=not key)
    ig_http = Http(dry_run=not ig_token)
    since = datetime.now(timezone.utc) - timedelta(days=args.days)
    rows = []
    for spec, platform, entry in posted_in_window(ROOT / "queue", since):
        if platform == "instagram" and ig_token:
            m = ig_metrics_for(ig_http, ig_token, str(entry["id"]))
        else:
            m = metrics_for(http, key, str(entry["id"]))
        rows.append({"id": spec["id"], "platform": platform, "format": spec.get("format", ""),
                     "variant": (spec.get("experiment") or {}).get("variant"),
                     "hook": hook_of(spec), "variantOf": spec.get("variantOf"),
                     "m": m, "spec": spec})
    text = report(rows, args.days)
    if args.issue:  # live run: winners go into the idea bank so the writer remixes them (engine/ideas.py)
        sys.path.insert(0, str(ROOT / "engine"))
        import ideas
        bank = ideas.load()
        added = ideas.from_winners(bank, [{**r, "score": round(score(r["m"]), 1)} for r in winners(rows)])
        if added:
            ideas.save(bank)
            text += "\n\nAdded to the idea bank (pillar \"remix\", picked by `ideas.py plan`): " + \
                ", ".join(f"`{i['id']}` from `{i['source']['of']}`" for i in added)
    if args.calibrate:
        sys.path.insert(0, str(ROOT / "engine"))
        import calibrate
        import prepost
        notes = calibrate.run(rows, score, prepost.run)
        text += "\n\n**Pre-post check, learning from these results**\n\n" + "\n".join(f"- {n}" for n in notes)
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
