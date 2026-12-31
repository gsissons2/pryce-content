"""Teach the pre-post check from real results, every week.

The pre-post check's rules and weights started as a guess (WRITER.md research and the Dec 2026
audits). This checks them against what actually happened. Each week the Monday review adds every
post it measured to data/prepost-calibration.json: which rules fired on it, its pre-post score,
and how it did against the other posts on the same platform that week (1.0 = typical).

Then, over the last 8 weeks:
- accuracy: does a higher pre-post score go with better results? (rank correlation, -1 to 1)
- per rule: do posts where the rule fired do worse than posts where it didn't? Rules that
  predict a drop get more weight, rules that don't get less (half a step a week, between a
  quarter and double the starting weight, only with 5+ posts on each side).
- once there are 20+ posts, if the score doesn't predict results (correlation under 0.1) the
  hold switches off by itself, and it comes back on when it does (0.2 or more).

The new weights go into config/prepost.json; the Monday workflow commits both files.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HISTORY = ROOT / "data" / "prepost-calibration.json"
CONFIG = ROOT / "config" / "prepost.json"
WEEKS = 8
MIN_SIDE = 5
MIN_POSTS = 20


def ranks(xs: list[float]) -> list[float]:
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2
        i = j + 1
    return r


def spearman(a: list[float], b: list[float]) -> float | None:
    if len(a) < 3:
        return None
    ra, rb = ranks(a), ranks(b)
    ma, mb = sum(ra) / len(ra), sum(rb) / len(rb)
    cov = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    va = sum((x - ma) ** 2 for x in ra) ** 0.5
    vb = sum((y - mb) ** 2 for y in rb) ** 0.5
    return None if not va or not vb else round(cov / (va * vb), 2)


def relative(rows: list[dict], score) -> list[dict]:
    """Each post's result against the median post on its platform in this batch (1.0 = typical)."""
    by: dict[str, list[float]] = {}
    for r in rows:
        by.setdefault(r["platform"], []).append(score(r["m"]))
    out = []
    for r in rows:
        vals = sorted(by[r["platform"]])
        med = vals[len(vals) // 2] or 1.0
        out.append({**r, "rel": round(score(r["m"]) / med, 3)})
    return out


METRIC_KEYS = ("views", "likes", "comments", "shares", "saves")


def measured(m: dict) -> bool:
    """False when a platform gave us no numbers at all: Facebook without read_insights, TikTok posts
    that sat as inbox drafts. Those zeros aren't results, and on 31 Dec they were 49 of 104 rows."""
    return any((m or {}).get(k) for k in METRIC_KEYS)


def record(rows: list[dict], score, prepost_run, now: datetime, history: list[dict]) -> list[dict]:
    """Add this week's measured posts (replacing an earlier entry for the same post and platform)."""
    seen = {(h["id"], h["platform"]): k for k, h in enumerate(history)}
    for r in relative([r for r in rows if measured(r.get("m"))], score):
        pp = prepost_run(r["spec"])
        entry = {"id": r["id"], "platform": r["platform"], "at": now.strftime("%Y-%m-%d"), "rel": r["rel"],
                 "score": pp["score"], "rules": sorted({f["rule"] for f in pp["fixes"] if f.get("pts")}),
                 "base": {f["rule"]: f.get("base", f["pts"]) for f in pp["fixes"] if f.get("pts")}}
        if (r["id"], r["platform"]) in seen:
            history[seen[(r["id"], r["platform"])]] = entry
        else:
            history.append(entry)
    return history


def tune(history: list[dict], cfg: dict, now: datetime) -> tuple[dict, list[str]]:
    since = (now - timedelta(weeks=WEEKS)).strftime("%Y-%m-%d")
    recent = [h for h in history if h["at"] >= since]
    notes = []
    rho = spearman([h["score"] for h in recent], [h["rel"] for h in recent])
    cfg = {**cfg, "weights": dict(cfg.get("weights") or {})}
    cfg["accuracy"] = {"posts": len(recent), "correlation": rho, "asOf": now.strftime("%Y-%m-%d")}
    if rho is None:
        notes.append(f"Accuracy: not enough measured posts yet ({len(recent)}). Weights unchanged.")
    else:
        notes.append(f"Accuracy over {len(recent)} posts: score vs real results correlation {rho} "
                     "(1 = perfect, 0 = no link, below 0 = backwards).")
    if len(recent) >= MIN_POSTS and rho is not None:
        if rho < 0.1 and cfg.get("enabled", True):
            cfg["enabled"] = False
            notes.append("The score isn't predicting results, so it no longer holds posts (still shown as advice).")
        elif rho >= 0.2 and not cfg.get("enabled", True):
            cfg["enabled"] = True
            notes.append("The score predicts results again, so low scores hold posts again.")
    base: dict[str, float] = {}
    for h in recent:
        base.update(h.get("base") or {})
    mean_all = sum(h["rel"] for h in recent) / len(recent) if recent else 1.0
    for rule, b in sorted(base.items()):
        hit = [h["rel"] for h in recent if rule in h["rules"]]
        miss = [h["rel"] for h in recent if rule not in h["rules"]]
        if len(hit) < MIN_SIDE or len(miss) < MIN_SIDE:
            continue
        effect = (sum(miss) / len(miss) - sum(hit) / len(hit)) / (mean_all or 1.0)  # >0: firing goes with worse results
        target = b * min(2.0, max(0.25, 1 + effect))
        old = float(cfg["weights"].get(rule, b))
        new = round((old + (target - old) / 2) * 2) / 2
        if new != old:
            cfg["weights"][rule] = new
            notes.append(f"`{rule}`: weight {old:g} → {new:g} (posts with it did {'worse' if effect > 0 else 'no worse'}, "
                         f"{len(hit)} with vs {len(miss)} without).")
    return cfg, notes


def run(rows: list[dict], score, prepost_run, now: datetime | None = None, write: bool = True) -> list[str]:
    now = now or datetime.now(timezone.utc)
    history = json.loads(HISTORY.read_text()) if HISTORY.is_file() else []
    history = record([r for r in rows if r.get("spec")], score, prepost_run, now, history)
    cfg = json.loads(CONFIG.read_text())
    cfg, notes = tune(history, cfg, now)
    if write:
        HISTORY.write_text(json.dumps(history, indent=1) + "\n")
        CONFIG.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n")
    return notes
