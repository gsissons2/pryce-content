#!/usr/bin/env python3
"""Style rotation check for the daily mix (WRITER.md "Daily mix").

The platforms hide copies and act against accounts where only the text changes between videos, so a
day's and a week's videos must not all come from one template. Over a set of queue specs this warns when:
  a. one video style family (format + data.scene) appears more than once on one day
  b. the same family sits in the same slot two days running
  c. one family is used more than 5 times in a Monday to Sunday week
  d. two specs on the same platform carry the same script or hook (or the same rendered file)
  e. a week drifts from the funnel mix in config/funnel.json (80% top, 15% middle, 5% bottom, Graham 22 Dec 2026),
     a spec has no "funnel", or a post marked "top" reads like a middle or bottom post (a money sum, a commission
     angle, a comment-word ask, a pitch)
Each account is checked on its own: a lane's posts ("account": "<lane>") never count against the main account's rotation.
Warnings only: it never fails a render or blocks a post.

    python engine/mix.py queue/*.json [--out out] [--only id,id] [--github]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

VIDEOS = {"redesign-video", "stat-video", "story-video", "race-video", "scene-video"}
MAX_PER_WEEK = 5
SLOTS = ((11, "morning"), (16, "lunch"), (20, "evening"), (24, "night"))  # local hour the slot ends before
TAG = re.compile(r"\[[^\]]*\]")
FUNNEL_CONFIG = Path(__file__).resolve().parent.parent / "config" / "funnel.json"
LEVELS = ("top", "middle", "bottom")


def funnel_config() -> dict:
    try:
        return json.loads(FUNNEL_CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"target": {"top": 0.8, "middle": 0.15, "bottom": 0.05}, "slack": 0.05, "minPostsPerWeek": 6, "notTop": []}


SAID = {"vo", "text", "hook", "headline", "line", "title", "body", "items", "kicker", "value", "sub"}
SKIP = {"phone", "voice", "screen", "photo", "photos", "image", "src", "file", "receipt", "sites", "lanes", "screens"}


def words(spec: dict, said_only: bool = False) -> str:
    """What a viewer reads or hears: picked hook, beats, on-screen lines, slides, captions.
    said_only keeps the script and captions and leaves out mock-up details (a price on an invented booking screen)."""
    parts: list[str] = []

    def walk(v, key=""):
        if isinstance(v, str):
            if not said_only or key in SAID:
                parts.append(v)
        elif isinstance(v, dict):
            for k, x in v.items():
                if k not in SKIP:
                    walk(x, k if k in SAID else key)
        elif isinstance(v, list):
            for x in v:
                walk(x, key)

    walk(spec.get("data") or {})
    walk(spec.get("captions") or {}, "text")
    for h in spec.get("hooks") or []:
        if isinstance(h, dict) and h.get("picked"):
            parts.append(str(h.get("text", "")))
    return TAG.sub(" ", " ".join(parts))


def not_top_reasons(spec: dict, cfg: dict | None = None) -> list[str]:
    """Why a post marked top of funnel reads like a middle or bottom post (WRITER.md "Funnel levels")."""
    cfg = cfg or funnel_config()
    text, said = words(spec).lower(), words(spec, said_only=True).lower()
    out = []
    for rule in cfg.get("notTop", []):
        m = re.search(rule["pattern"], said if rule.get("said") else text)
        if m and rule["why"] not in out:
            out.append(f'{rule["why"]} ("{m.group(0).strip()}")')
    return out


def funnel_problems(specs: list[dict]) -> list[tuple[str, set[str], str]]:
    """Week-by-week funnel mix and mislabelled top posts, for one account's specs."""
    cfg = funnel_config()
    target, slack, least = cfg["target"], float(cfg.get("slack", 0.05)), int(cfg.get("minPostsPerWeek", 6))
    out: list[tuple[str, set[str], str]] = []
    weeks: dict[date, list[dict]] = {}
    today = date.today()
    for s in specs:
        at = when(s)
        if not at or at.date() < today - timedelta(days=today.weekday()):
            continue  # weeks already gone are history, not something to fix
        day = at.date()
        weeks.setdefault(day - timedelta(days=day.weekday()), []).append(s)
        level = s.get("funnel")
        if level not in LEVELS:
            out.append((day.isoformat(), {s["id"]}, f'{s["id"]} has no "funnel" (top, middle or bottom). Every post needs one (WRITER.md "Funnel levels").'))
        elif level == "top":
            why = not_top_reasons(s, cfg)
            if why:
                out.append((day.isoformat(), {s["id"]}, f'{s["id"]} is marked top of funnel but has {"; ".join(why)}. Make it a true top post or mark it middle.'))
    for monday, group in sorted(weeks.items()):
        if len(group) < least:
            continue
        n = len(group)
        counts = {lv: sum(1 for s in group if s.get("funnel") == lv) for lv in LEVELS}
        share = {lv: counts[lv] / n for lv in LEVELS}
        off = []
        if share["top"] < target["top"] - slack:
            off.append(f'top is {share["top"]:.0%}, aim for {target["top"]:.0%}')
        if share["bottom"] > target["bottom"] + slack:
            off.append(f'bottom is {share["bottom"]:.0%}, at most {target["bottom"]:.0%}')
        if share["middle"] > target["middle"] + slack:
            off.append(f'middle is {share["middle"]:.0%}, about {target["middle"]:.0%}')
        if off:
            want = {lv: round(target[lv] * n) for lv in LEVELS}
            want["top"] += n - sum(want.values())
            out.append((monday.isoformat(), {s["id"] for s in group},
                        f'Week of {monday:%-d %b}: funnel mix is {counts["top"]} top / {counts["middle"]} middle / {counts["bottom"]} bottom of {n}; '
                        f'{", ".join(off)}. For {n} posts that is about {want["top"]} / {want["middle"]} / {want["bottom"]}.'))
    return out


def family(spec: dict) -> str | None:
    """The style family of a video: its format, plus data.scene (scene-video) or data.mode (race-video).
    None for carousels."""
    f = spec.get("format", "")
    if f not in VIDEOS:
        return None
    d = spec.get("data") or {}
    if f == "scene-video":
        return f"{f}:{d.get('scene') or 'kinetic'}"
    if f == "race-video" and d.get("mode"):
        return f"{f}:{d['mode']}"  # the booking walk is its own family
    return f


def _times(spec: dict) -> dict[str, datetime]:
    out = {}
    for platform, t in (spec.get("schedule") or {}).items():
        try:
            out[platform] = datetime.fromisoformat(str(t).replace("Z", "+00:00"))
        except ValueError:
            continue
    return out


def when(spec: dict) -> datetime | None:
    """The post's slot time as written in the spec (Melbourne time): Instagram's, else the earliest."""
    times = _times(spec)
    return times.get("instagram") or (min(times.values(), key=lambda d: d.replace(tzinfo=None)) if times else None)


def slot(at: datetime) -> str:
    return next(name for end, name in SLOTS if at.hour < end)


def script(spec: dict) -> str:
    """The words a viewer gets, normalised: the spoken script, else the on-screen lines, else the hook."""
    d = spec.get("data") or {}
    beats = d.get("beats") or []
    parts = [b.get("vo") or b.get("text") or "" for b in beats]
    if not any(parts):
        f = d.get("flash") or {}
        hook = d.get("hook")
        parts = [str(f.get(k) or "") for k in ("hook", "value", "line")] if f else [hook.get("text", "") if isinstance(hook, dict) else str(hook or "")]
    text = TAG.sub(" ", " ".join(parts)).lower()
    return " ".join(re.findall(r"[a-z0-9$%]+", text))


def _file_hash(spec: dict, renders: Path | None) -> str | None:
    if not renders:
        return None
    for name in ("video.mp4", "slide-01.jpg"):
        p = Path(renders) / str(spec.get("id")) / name
        if p.is_file():
            return hashlib.sha256(p.read_bytes()).hexdigest()
    return None


def problems(specs: list[dict], renders: Path | None = None, only: set[str] | None = None) -> list[str]:
    """Warnings, in date order. With `only`, just the ones that involve one of those spec ids.
    The rules apply per account: specs with a different top-level "account" (a lane, publish/accounts.py)
    are never compared with each other or with the main account's."""
    groups: dict[str, list[dict]] = {}
    for sp in specs:
        groups.setdefault(str(sp.get("account") or ""), []).append(sp)
    if len(groups) > 1:
        return [m for key in sorted(groups) for m in problems(groups[key], renders, only)]
    out: list[tuple[str, set[str], str]] = []
    vids = sorted(((when(s), family(s), s) for s in specs if family(s) and when(s)), key=lambda r: (r[0].replace(tzinfo=None), r[2].get("id", "")))

    by_day: dict[tuple[date, str], list[dict]] = {}
    by_slot: dict[tuple[date, str, str], list[dict]] = {}
    by_week: dict[tuple[date, str], list[dict]] = {}
    for at, fam, s in vids:
        day = at.date()
        by_day.setdefault((day, fam), []).append(s)
        by_slot.setdefault((day, slot(at), fam), []).append(s)
        by_week.setdefault((day - timedelta(days=day.weekday()), fam), []).append(s)
    ids = lambda group: ", ".join(s["id"] for s in group)
    for (day, fam), group in by_day.items():
        if len(group) > 1:
            out.append((day.isoformat(), {s["id"] for s in group}, f"{day:%a %-d %b}: {fam} is used {len(group)} times in one day ({ids(group)}). One per family a day."))
    for (day, sl, fam), group in by_slot.items():
        prev = by_slot.get((day - timedelta(days=1), sl, fam))
        if prev:
            both = prev + group
            out.append((day.isoformat(), {s["id"] for s in both}, f"{day:%a %-d %b}: {fam} is in the {sl} slot two days running ({ids(both)}). Swap one with another slot."))
    for (monday, fam), group in by_week.items():
        if len(group) > MAX_PER_WEEK:
            out.append((monday.isoformat(), {s["id"] for s in group}, f"Week of {monday:%-d %b}: {fam} is used {len(group)} times, {MAX_PER_WEEK} at most ({ids(group)})."))

    # the same words, or the same file, twice on one platform (carousels included)
    seen: dict[tuple[str, str], dict] = {}
    for s in sorted(specs, key=lambda s: s.get("id", "")):
        keys = [("script", script(s)), ("file", _file_hash(s, renders))]
        for platform in (s.get("schedule") or {}):
            for kind, value in keys:
                if not value:
                    continue
                first = seen.setdefault((platform, kind + value), s)
                if first is not s:
                    what = "the same script or hook" if kind == "script" else "the same rendered file"
                    out.append((str(when(s) or ""), {first["id"], s["id"]}, f"{first['id']} and {s['id']} put {what} on {platform} twice. A variant needs a new opening line and a new first picture."))
    if only is not None:
        out = [o for o in out if o[1] & only]
    seen_msgs, res = set(), []
    for _, _, msg in sorted(out, key=lambda o: o[0]):
        if msg not in seen_msgs:
            seen_msgs.add(msg)
            res.append(msg)
    return res


def funnel_warnings(specs: list[dict], only: set[str] | None = None) -> list[str]:
    """The funnel rules (e above), per account, in date order. With `only`, just the ones that involve those ids."""
    groups: dict[str, list[dict]] = {}
    for sp in specs:
        groups.setdefault(str(sp.get("account") or ""), []).append(sp)
    out = [o for key in sorted(groups) for o in funnel_problems(groups[key])]
    if only is not None:
        out = [o for o in out if o[1] & only]
    return [msg for _, _, msg in sorted(out, key=lambda o: o[0])]


def load(paths: list[str]) -> list[dict]:
    specs = []
    for p in paths:
        try:
            s = json.loads(Path(p).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(s, dict) and s.get("id"):
            specs.append(s)
    return specs


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("specs", nargs="+")
    ap.add_argument("--out", help="render output folder, to also compare rendered files")
    ap.add_argument("--only", help="comma-separated spec ids: report only warnings that involve them")
    ap.add_argument("--github", action="store_true", help="print as GitHub Actions warnings")
    args = ap.parse_args(argv)
    only = {i.strip() for i in args.only.split(",") if i.strip()} if args.only else None
    specs = load(args.specs)
    found = problems(specs, Path(args.out) if args.out else None, only)
    for m in found:
        print(f"::warning title=Style mix::{m}" if args.github else f"warn: {m}")
    funnel = funnel_warnings(specs, only)
    for m in funnel:
        print(f"::warning title=Funnel mix::{m}" if args.github else f"warn: {m}")
    found = found + funnel
    if not found and not args.github:
        print("Style mix OK.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
