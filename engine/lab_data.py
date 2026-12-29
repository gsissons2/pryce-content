#!/usr/bin/env python3
"""Content Lab data: builds lab.json, the one file the Lab app reads (docs/LAB.md, Graham 28 Dec 2026).

Reads only what is already in the repo: queue/*.json and queue/lanes/*/*.json (posts and how each platform
went), data/ideas.json (idea bank and pillars), data/breakouts.json, data/swipe-state.json (the scan),
data/goal-progress.json (views per post and per day, written by publish/goal.py) and config/goal.json.

Per platform a post is:
  scheduled  not out yet
  posted     published (TikTok: hand-posted from the inbox, `published.tiktok.handPosted`)
  draft      TikTok only: sitting in the creator inbox (Zernio records an inbox platform_id and no url)
  failed     the last try failed and the publisher will try again
  gave-up    the publisher stopped trying

With GITHUB_TOKEN set it also reads open batch PRs (week/*) and the last run of the main workflows.
Without it, or when GitHub can't be read, those fields are null and nothing fails.
With --media-dir (a checkout of the media branch) each post gets a thumbnail URL when its cover is staged.

    python engine/lab_data.py --out _media/lab/lab.json [--media-dir _media]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ideas as idea_bank  # noqa: E402
import mix  # noqa: E402

sys.path.insert(1, str(Path(__file__).resolve().parent.parent))
try:
    from publish.common import CAROUSEL_FORMATS  # noqa: E402
except Exception:  # pragma: no cover
    CAROUSEL_FORMATS = {"redesign-carousel", "stat-carousel", "list-carousel"}

ROOT = Path(__file__).resolve().parent.parent
MEL = ZoneInfo("Australia/Melbourne")
REPO = os.environ.get("GITHUB_REPOSITORY") or "gsissons2/pryce-content"
RAW_MEDIA = f"https://raw.githubusercontent.com/{REPO}/media/"
GITHUB = "https://api.github.com"
HOLD_LABEL = "on-hold"                # publish/telegram.py
PREVIEW_CHECK = "preview"             # publish/telegram.py: the render-preview.yml job
AUTO_APPROVE_HOURS = 24          # publish/telegram.py DEFAULT_AUTO_HOURS
DRAFT_DAYS = 14                  # TikTok drafts older than this drop out of "needs you"
FAILED_DAYS = 7
MAX_FAILURES = 3                 # publish/common.py
MISSED_HOURS = 6                 # publish/run.py MAX_LATE_HOURS: a slot this late is never posted
WORKFLOWS = (("Publish", "publish.yml"), ("Breakouts scan", "swipe.yml"), ("Telegram", "telegram-poll.yml"),
             ("Link reader", "link.yml"), ("Lab action", "lab-action.yml"), ("Weekly review", "weekly-review.yml"))


# ---------------------------------------------------------------- small helpers

def _json(path: Path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _t(value) -> datetime | None:
    if not value:
        return None
    try:
        d = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _iso(d: datetime | None) -> str | None:
    return d.isoformat() if d else None


def account(spec: dict) -> str:
    return str(spec.get("account") or "main")


def hook_of(spec: dict) -> str:
    """The picked hook, else the first line a viewer sees (as engine/board.py)."""
    for h in spec.get("hooks") or []:
        if isinstance(h, dict) and h.get("picked"):
            return str(h.get("text", ""))
    d = spec.get("data") or {}
    beats = d.get("beats") or []
    if beats and isinstance(beats[0], dict):
        return mix.TAG.sub("", beats[0].get("text") or beats[0].get("vo") or "").strip()
    hook = d.get("hook")
    if isinstance(hook, dict):
        hook = hook.get("text")
    flash = d.get("flash") if isinstance(d.get("flash"), dict) else {}
    cover = d.get("cover") if isinstance(d.get("cover"), dict) else {}
    return str(hook or flash.get("hook") or cover.get("hook") or cover.get("title") or d.get("headline")
               or d.get("title") or spec.get("id", ""))


def family(spec: dict) -> str:
    return mix.family(spec) or str(spec.get("format") or "?")


def is_tiktok_draft(entry: dict) -> bool:
    """A TikTok publish that went to the creator inbox (ZERNIO_TIKTOK_DRAFT): Zernio gives an inbox
    platform_id (v_inbox_url~… / p_inbox_url~…). A public post (v_pub_url~…) can have url null for a while,
    so a missing url alone does not make it a draft (from 29 Dec TikTok videos post publicly by themselves)."""
    return bool(entry.get("draft")) or "inbox" in str(entry.get("platform_id") or "")


def platform_state(spec: dict, platform: str, now: datetime, views: dict) -> dict:
    sched = _t((spec.get("schedule") or {}).get(platform))
    pub = (spec.get("published") or {}).get(platform)
    fail = (spec.get("failed") or {}).get(platform)
    key = f"{spec.get('id')}/{platform}"
    out: dict = {"state": "scheduled", "at": _iso(sched), "url": None,
                 "views": (views.get(key) or {}).get("views") if key in views else None}
    if isinstance(pub, dict):
        out["at"] = pub.get("at") or out["at"]
        out["url"] = pub.get("url")
        if platform == "tiktok" and is_tiktok_draft(pub) and not pub.get("handPosted"):
            out["state"] = "draft"
        else:
            out["state"] = "posted"
            if pub.get("handPosted"):
                out["handPosted"] = pub["handPosted"]
        return out
    if fail:
        gave = (isinstance(fail, dict) and bool(fail.get("gave_up"))) or \
               (isinstance(fail, dict) and len(fail.get("history") or []) >= MAX_FAILURES) or \
               (isinstance(fail, list) and len(fail) >= MAX_FAILURES)
        out["state"] = "gave-up" if gave else "failed"
        if isinstance(fail, dict):
            out["error"] = str(fail.get("error") or "")[:300]
            out["failedAt"] = fail.get("at")
        return out
    if sched and now - sched > timedelta(hours=MISSED_HOURS):
        out["missed"] = True   # past its slot by more than the publisher waits: it will not go out
    return out


# ---------------------------------------------------------------- posts

def funnel_notes(specs: list[dict]) -> dict[str, list[str]]:
    """Per-post funnel warnings (engine/mix.py): no funnel, or marked top but reads like middle/bottom.
    The week-level mix warnings are left out here (they are about a week, not one post)."""
    out: dict[str, list[str]] = {}
    groups: dict[str, list[dict]] = {}
    for s in specs:
        groups.setdefault(str(s.get("account") or ""), []).append(s)
    for group in groups.values():
        for _, ids, msg in mix.funnel_problems(group):
            if len(ids) == 1:
                out.setdefault(next(iter(ids)), []).append(msg)
    # posts before this week: funnel_problems treats them as history; give the plain reasons
    cfg = mix.funnel_config()
    for s in specs:
        if s.get("id") in out:
            continue
        if s.get("funnel") not in mix.LEVELS:
            out.setdefault(s["id"], []).append('No "funnel" (top, middle or bottom).')
        elif s.get("funnel") == "top":
            why = mix.not_top_reasons(s, cfg)
            if why:
                out.setdefault(s["id"], []).append(f'Marked top of funnel but has {"; ".join(why)}.')
    return out


def thumb(spec_id: str, media_dir: Path | None) -> str | None:
    if not media_dir:
        return None
    d = Path(media_dir) / "media" / spec_id
    for name in ("cover.jpg", "slide-01.jpg"):
        if (d / name).is_file():
            return f"{RAW_MEDIA}media/{spec_id}/{name}"
    return None


def build_posts(specs: list[dict], now: datetime, views: dict, media_dir: Path | None) -> list[dict]:
    notes = funnel_notes(specs)
    posts = []
    for s in specs:
        platforms = list(dict.fromkeys([*(s.get("schedule") or {}), *(s.get("published") or {}), *(s.get("failed") or {})]))
        if s.get("format") in CAROUSEL_FORMATS and "tiktok" not in (s.get("published") or {}):
            # Graham 28 Dec: TikTok gets real videos only; publish/run.py skips a carousel's TikTok slot.
            platforms = [p for p in platforms if p != "tiktok"]
        at = mix.when(s)
        posts.append({
            "id": s["id"], "account": account(s), "format": s.get("format"), "family": family(s),
            "funnel": s.get("funnel"), "idea": s.get("idea"), "hook": hook_of(s)[:200], "at": _iso(at),
            "platforms": {p: platform_state(s, p, now, views) for p in platforms},
            "thumb": thumb(s["id"], media_dir), "funnelWarnings": notes.get(s["id"], []),
        })
    posts.sort(key=lambda p: (p["at"] is None, _t(p["at"]) or now, p["id"]))
    return posts


# ---------------------------------------------------------------- needs you

def needs_you(posts: list[dict], now: datetime, batches: list[dict] | None) -> list[dict]:
    drafts, failures = [], []
    for p in posts:
        for platform, st in p["platforms"].items():
            if st["state"] == "draft":
                at = _t(st.get("at"))
                if at and now - at <= timedelta(days=DRAFT_DAYS):
                    drafts.append((at, {"kind": "tiktok-draft", "id": p["id"], "title": p["hook"] or p["id"],
                                        "detail": f"In your TikTok inbox since {at.astimezone(MEL):%a %-d %b %H:%M}. Add a sound and post it, then tick it off.",
                                        "url": None, "action": "mark_tiktok_posted", "platform": "tiktok", "at": _iso(at)}))
            elif st["state"] in ("failed", "gave-up"):
                at = _t(st.get("failedAt"))
                if at and now - at <= timedelta(days=FAILED_DAYS):
                    word = "stopped trying" if st["state"] == "gave-up" else "failed, will retry"
                    failures.append((at, {"kind": st["state"], "id": p["id"], "title": p["hook"] or p["id"],
                                          "detail": f"{platform.capitalize()} {word}: {st.get('error', '')[:200]}",
                                          "url": None, "action": None, "platform": platform, "at": _iso(at)}))
    out = [r for _, r in sorted(drafts, key=lambda x: x[0], reverse=True)]
    out += [r for _, r in sorted(failures, key=lambda x: x[0], reverse=True)]
    for b in batches or []:
        if b.get("state") == "on-hold":
            out.append({"kind": "held-batch", "id": str(b["pr"]), "title": b.get("title") or f"PR #{b['pr']}",
                        "detail": f"Batch of {b.get('posts') or '?'} posts on hold. Approve to let it go out.",
                        "url": b.get("url"), "action": "approve_batch", "pr": b["pr"]})
    return out


# ---------------------------------------------------------------- GitHub (optional)

class GitHubReader:
    """Read-only GitHub REST calls. Every method returns None on any failure."""

    def __init__(self, token: str, repo: str = REPO, get=None):
        self.repo, self.token = repo, token
        self._get_fn = get

    def get(self, path: str):
        url = f"{GITHUB}/repos/{self.repo}/{path}"
        headers = {"Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json"}
        if self._get_fn:
            return self._get_fn(url, headers)
        import requests
        r = requests.get(url, headers=headers, timeout=20)
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code}")
        return r.json()

    def batches(self) -> list[dict] | None:
        try:
            prs = self.get("pulls?state=open&per_page=50")
        except Exception:
            return None
        out = []
        for pr in prs:
            if not str((pr.get("head") or {}).get("ref", "")).startswith("week/"):
                continue
            n = pr.get("number")
            held = any((lab or {}).get("name") == HOLD_LABEL for lab in pr.get("labels") or [])
            row = {"pr": n, "title": pr.get("title"), "url": pr.get("html_url"),
                   "state": "on-hold" if held else "open", "posts": None, "autoApproveAt": None}
            try:
                files = self.get(f"pulls/{n}/files?per_page=100")
                row["posts"] = sum(1 for f in files if str(f.get("filename", "")).startswith("queue/")
                                   and f["filename"].endswith(".json") and f.get("status") != "removed")
            except Exception:
                pass
            if not held:
                try:
                    sha = pr["head"]["sha"]
                    runs = self.get(f"commits/{sha}/check-runs?per_page=100").get("check_runs", [])
                    done = [r for r in runs if r.get("name") == PREVIEW_CHECK and r.get("conclusion") == "success"
                            and r.get("completed_at")]
                    if done:
                        row["autoApproveAt"] = _iso(_t(done[0]["completed_at"]) + timedelta(hours=AUTO_APPROVE_HOURS))
                except Exception:
                    pass
            out.append(row)
        return out

    def workflows(self) -> list[dict] | None:
        out, any_ok = [], False
        for name, file in WORKFLOWS:
            row = {"name": name, "file": file, "lastRun": None, "status": None, "conclusion": None, "url": None}
            try:
                runs = self.get(f"actions/workflows/{file}/runs?per_page=1").get("workflow_runs") or []
                any_ok = True
                if runs:
                    r = runs[0]
                    row.update(lastRun=r.get("run_started_at") or r.get("created_at"), status=r.get("status"),
                               conclusion=r.get("conclusion") or r.get("status"), url=r.get("html_url"))
            except Exception:
                pass
            out.append(row)
        return out if any_ok else None


# ---------------------------------------------------------------- the rest

def scan_status(state: dict, rows: list[dict], now: datetime) -> dict:
    active = state.get("active") or {}
    last = max((v.get("lastScan") or "" for v in active.values()), default="") or None
    week_ago = (now - timedelta(days=7)).strftime("%Y-%m-%d")
    return {"lastRun": last, "active": len(active), "candidates": len(state.get("candidates") or []),
            "breakoutsThisWeek": sum(1 for r in rows if str(r.get("firstSeen") or r.get("at") or "") >= week_ago)}


def _relevance_floor() -> int:
    try:
        return int(_json(ROOT / "config" / "relevance.json", {}).get("threshold", 45))
    except (TypeError, ValueError):
        return 45


def annotate_breakouts(rows: list[dict]) -> list[dict]:
    """Relevance and series come from engine/relevance.py when it exists (another part of the Lab);
    without it every row is kept with relevance and series null."""
    try:
        import relevance  # type: ignore
        fn = getattr(relevance, "annotate", None)
        if fn:
            return list(fn(rows))
    except Exception:
        pass
    return [{**r, "relevance": r.get("relevance"), "series": r.get("series")} for r in rows]


def build_results(posts: list[dict], progress: dict) -> dict:
    by_day = [{"date": d.get("date"), "total": d.get("total"), "views": d.get("views") or {},
               **({"accounts": d["accounts"]} if d.get("accounts") else {})} for d in progress.get("days") or []]
    rows = []
    for p in posts:
        for platform, st in p["platforms"].items():
            if st.get("views") is not None:
                rows.append({"id": p["id"], "platform": platform, "views": st["views"], "account": p["account"],
                             "funnel": p["funnel"], "family": p["family"], "hook": p["hook"][:120]})
    def group(key):
        out: dict[str, dict] = {}
        seen: dict[str, set] = {}
        for r in rows:
            k = str(r[key] or "not set")
            e = out.setdefault(k, {"posts": 0, "views": 0})
            if r["id"] not in seen.setdefault(k, set()):
                seen[k].add(r["id"])
                e["posts"] += 1
            e["views"] += r["views"]
        return out
    return {"byDay": by_day, "topPosts": sorted(rows, key=lambda r: -r["views"])[:20],
            "byFunnel": group("funnel"), "byFamily": group("family"), "byAccount": group("account")}


def build_goal(cfg: dict, progress: dict) -> dict | None:
    if not cfg:
        return None
    days = progress.get("days") or []
    end = _t(cfg.get("end"))
    return {"target": cfg.get("target"), "start": cfg.get("start"),
            "by": end.astimezone(MEL).date().isoformat() if end else None,
            "total": days[-1].get("total") if days else None, "asOf": days[-1].get("date") if days else None}


def build(root: Path = ROOT, now: datetime | None = None, media_dir: Path | None = None,
          github: GitHubReader | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    specs = idea_bank.queue_specs(Path(root) / "queue")
    bank = _json(Path(root) / "data" / "ideas.json", {"ideas": [], "pillars": {}})
    rows = _json(Path(root) / "data" / "breakouts.json", {}).get("rows") or []
    state = _json(Path(root) / "data" / "swipe-state.json", {})
    progress = _json(Path(root) / "data" / "goal-progress.json", {})
    goal_cfg = _json(Path(root) / "config" / "goal.json", {})
    views = progress.get("posts") or {}

    posts = build_posts(specs, now, views, media_dir)
    batches = github.batches() if github else None
    workflows = github.workflows() if github else None
    breakouts = annotate_breakouts(rows)
    # The app's Promote/Dismiss act on the idea-bank row for the same reel, so a breakout's id is that idea's id.
    by_url = {(i.get("source") or {}).get("url"): i for i in bank.get("ideas") or [] if (i.get("source") or {}).get("url")}
    breakouts = [{**r, "id": (by_url.get(r.get("url")) or {}).get("id"),
                  "ideaStatus": (by_url.get(r.get("url")) or {}).get("status")} for r in breakouts]
    # Finds shows only what is still worth angling: relevant, not a series repeat, not dropped or already an idea.
    floor = _relevance_floor()
    breakouts = [r for r in breakouts if r["ideaStatus"] in (None, "breakout") and not r.get("series")
                 and (r.get("relevance") is None or r["relevance"] >= floor)]
    rel = {r.get("url"): r.get("relevance") for r in breakouts if r.get("url")}
    ideas = [{**i, "score": rel.get((i.get("source") or {}).get("url"))} for i in bank.get("ideas") or []]
    return {
        "built": now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "today": now.astimezone(MEL).date().isoformat(),
        "needsYou": needs_you(posts, now, batches),
        "running": {"scan": scan_status(state, rows, now), "workflows": workflows, "batches": batches},
        "posts": posts,
        "ideas": ideas,
        "pillars": bank.get("pillars") or {},
        "breakouts": breakouts,
        "results": build_results(posts, progress),
        "goal": build_goal(goal_cfg, progress),
    }


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(ROOT / "out" / "lab" / "lab.json"))
    ap.add_argument("--media-dir", help="a checkout of the media branch, for thumbnails")
    args = ap.parse_args(argv)
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    data = build(media_dir=Path(args.media_dir) if args.media_dir else None,
                 github=GitHubReader(token) if token else None)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"lab.json written to {out}: {len(data['posts'])} posts, {len(data['needsYou'])} need you, "
          f"{len(data['ideas'])} ideas, {len(data['breakouts'])} breakouts")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
