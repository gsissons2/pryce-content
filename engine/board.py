#!/usr/bin/env python3
"""Content Lab board: one HTML page with the whole content system at a glance (Graham, 22 Dec 2026).

Breakouts (data/breakouts.json), the idea bank (data/ideas.json) by status, the next 14 days of the queue
coloured by funnel level, the funnel mix per week against config/funnel.json, and the scan's account list
(data/swipe-state.json). No network, no secrets: everything it reads is already in the repo.

    python engine/board.py --out out/board/index.html
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ideas as idea_bank  # noqa: E402
import mix  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
COLOURS = {"top": "#8DC8E8", "middle": "#F5B841", "bottom": "#FF5C5C", None: "#8A867D"}
NAMES = {"top": "Top", "middle": "Middle", "bottom": "Bottom", None: "Not set"}
FORMAT = {"scene-video": "Video", "race-video": "Race", "story-video": "Story", "redesign-carousel": "Carousel",
          "stat-carousel": "Carousel", "list-carousel": "List", "redesign-video": "Video", "stat-video": "Video"}


def esc(v) -> str:
    return html.escape(str(v or ""))


def _json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def hook_of(spec: dict) -> str:
    for h in spec.get("hooks") or []:
        if isinstance(h, dict) and h.get("picked"):
            return h.get("text", "")
    d = spec.get("data") or {}
    beats = d.get("beats") or []
    if beats:
        return mix.TAG.sub("", beats[0].get("text") or beats[0].get("vo") or "").strip()
    hook = d.get("hook")
    if isinstance(hook, dict):
        hook = hook.get("text")
    cover = d.get("cover") if isinstance(d.get("cover"), dict) else {}
    return hook or cover.get("hook") or cover.get("title") or d.get("headline") or d.get("title") or spec.get("id", "")


def lane(spec: dict) -> str:
    return str(spec.get("account") or "main")


def pill(level) -> str:
    return f'<span class="pill" style="--c:{COLOURS.get(level, COLOURS[None])}">{NAMES.get(level, NAMES[None])}</span>'


def section_breakouts(rows: list[dict], n: int = 18) -> str:
    rows = sorted(rows, key=lambda r: (r.get("firstSeen", "")[:10], r.get("ratio", 0)), reverse=True)[:n]
    if not rows:
        return '<p class="empty">No breakouts yet. The scan runs every hour and fills this in.</p>'
    cards = []
    for r in rows:
        cards.append(f'''<a class="brk" href="{esc(r.get("url"))}" target="_blank" rel="noopener">
<div class="x">{esc(r.get("ratio"))}x</div><div class="meta">@{esc(r.get("account"))} · {esc(r.get("niche") or "web")} · {esc(r.get("at"))}</div>
<div class="hook">{esc((r.get("hook") or "(no caption)")[:110])}</div>
<div class="meta">{esc(r.get("views") or "")} views · {esc(r.get("comments") or "")} comments{(" · " + esc(r["pace"])) if r.get("pace") else ""}</div></a>''')
    return '<div class="grid">' + "".join(cards) + "</div>"


def section_ideas(bank: dict) -> str:
    cols = [("breakout", "Breakouts to angle"), ("new", "Ready to use"), ("scheduled", "Scheduled"), ("posted", "Posted")]
    pillars = bank.get("pillars", {})
    out = ['<div class="kanban">']
    for status, title in cols:
        items = [i for i in bank.get("ideas", []) if i.get("status") == status]
        out.append(f'<div class="col"><h3>{title} <span class="n">{len(items)}</span></h3>')
        for i in items[:60]:
            p = pillars.get(i.get("pillar") or "", "")
            src = i.get("source") or {}
            extra = f'<div class="meta">from @{esc(src.get("account"))}, {esc(src.get("ratio"))}x</div>' if src.get("kind") == "breakout" else ""
            out.append(f'''<div class="card" style="--c:{COLOURS.get(i.get("funnel"), COLOURS[None])}">
<div class="top">{pill(i.get("funnel"))}<span class="meta">{esc(p.split(":")[0])}</span></div>
<div class="t">{esc(i.get("title"))}</div><div class="q">{esc(i.get("bigQuestion"))}</div>{extra}</div>''')
        if len(items) > 60:
            out.append(f'<p class="meta">and {len(items) - 60} more</p>')
        out.append("</div>")
    out.append("</div>")
    return "".join(out)


def section_calendar(specs: list[dict], today: date, days: int = 14) -> str:
    by_day: dict[date, list[tuple[datetime, dict]]] = {}
    for s in specs:
        at = mix.when(s)
        if at and today <= at.date() < today + timedelta(days=days):
            by_day.setdefault(at.date(), []).append((at, s))
    out = ['<div class="cal">']
    for k in range(days):
        d = today + timedelta(days=k)
        items = sorted(by_day.get(d, []), key=lambda r: (r[0].replace(tzinfo=None), lane(r[1])))
        out.append(f'<div class="day"><h4>{d:%a} <b>{d:%-d %b}</b></h4>')
        for at, s in items:
            sched, pub = set(s.get("schedule") or {}), set(s.get("published") or {})
            state = "posted" if sched and sched <= pub else ("failed" if s.get("failed") else "queued")
            tag = "" if lane(s) == "main" else f'<span class="lane">{esc(lane(s))}</span>'
            out.append(f'''<div class="post {state}" style="--c:{COLOURS.get(s.get("funnel"), COLOURS[None])}" title="{esc(s.get("id"))}">
<div class="meta">{at:%H:%M} · {esc(FORMAT.get(s.get("format"), s.get("format")))} {tag}{" · ✓" if state == "posted" else ""}</div>
<div class="t">{esc(hook_of(s)[:90])}</div></div>''')
        out.append("</div>")
    out.append("</div>")
    return "".join(out)


def section_mix(specs: list[dict], today: date) -> str:
    cfg = mix.funnel_config()
    target = cfg["target"]
    monday = today - timedelta(days=today.weekday())
    rows = []
    for w in range(3):
        start = monday + timedelta(weeks=w)
        group = [s for s in specs if lane(s) == "main" and (at := mix.when(s)) and start <= at.date() < start + timedelta(days=7)]
        if not group:
            continue
        n = len(group)
        bars = "".join(f'<div style="width:{100 * sum(1 for s in group if s.get("funnel") == lv) / n:.1f}%;background:{COLOURS[lv]}"></div>' for lv in mix.LEVELS)
        unset = sum(1 for s in group if s.get("funnel") not in mix.LEVELS)
        counts = " / ".join(str(sum(1 for s in group if s.get("funnel") == lv)) for lv in mix.LEVELS)
        rows.append(f'<div class="mixrow"><div class="lbl">Week of {start:%-d %b}<br><span class="meta">{counts} of {n}{f", {unset} unset" if unset else ""}</span></div><div class="bar">{bars}</div></div>')
    aim = "".join(f'<div style="width:{100 * target[lv]:.0f}%;background:{COLOURS[lv]}"></div>' for lv in mix.LEVELS)
    rows.append(f'<div class="mixrow aim"><div class="lbl">Aim<br><span class="meta">80 / 15 / 5</span></div><div class="bar">{aim}</div></div>')
    ahead = [s for s in specs if mix.when(s) and mix.when(s).date() >= monday]
    warns = [m for m in mix.funnel_warnings(ahead) if "funnel mix" not in m][:12]
    w = "".join(f"<li>{esc(m)}</li>" for m in warns)
    return "".join(rows) + (f'<details><summary>{len(warns)} posts to fix</summary><ul class="warn">{w}</ul></details>' if warns else "")


def build(today: date | None = None) -> str:
    today = today or date.today()
    bank = _json(ROOT / "data" / "ideas.json", {"ideas": [], "pillars": {}})
    rows = _json(ROOT / "data" / "breakouts.json", {}).get("rows", [])
    st = _json(ROOT / "data" / "swipe-state.json", {"active": {}, "candidates": []})
    specs = idea_bank.queue_specs(ROOT / "queue")
    week_ago = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")
    unused = {lv: sum(1 for i in bank["ideas"] if i.get("status") == "new" and i.get("funnel") == lv) for lv in mix.LEVELS}
    niches = {}
    for v in st.get("active", {}).values():
        niches[v.get("niche", "web")] = niches.get(v.get("niche", "web"), 0) + 1
    stats = [
        (len(st.get("active", {})), "creators scanned daily", " · ".join(f"{k} {v}" for k, v in sorted(niches.items())) + f" · {len(st.get('candidates', []))} waiting"),
        (sum(1 for r in rows if r.get("firstSeen", "") >= week_ago), "breakouts this week", "posts that beat their own median"),
        (sum(unused.values()), "ideas ready", f"{unused['top']} top · {unused['middle']} middle · {unused['bottom']} bottom"),
        (sum(1 for s in specs if (at := mix.when(s)) and at.date() >= today), "posts queued", "all accounts, from today"),
    ]
    stat_html = "".join(f'<div class="stat"><div class="big">{v}</div><div class="lbl">{esc(l)}</div><div class="meta">{esc(m)}</div></div>' for v, l, m in stats)
    return f'''<!DOCTYPE html><html lang="en-AU"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>Pryce Content Lab</title>
<style>
:root{{--ink:#0B0B0B;--ink2:#121212;--ink3:#1A1A1A;--paper:#F4F1EA;--dim:#8A867D;--blue:#8DC8E8}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--ink);color:var(--paper);font:15px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Inter,sans-serif}}
header{{padding:28px 28px 8px;display:flex;justify-content:space-between;align-items:flex-end;gap:16px;flex-wrap:wrap}}
h1{{font:400 34px/1 Georgia,"Gloock",serif;margin:0}}h1 b{{color:var(--blue);font-weight:400}}
h2{{font:600 13px/1 inherit;letter-spacing:.12em;text-transform:uppercase;color:var(--dim);margin:34px 0 14px}}
nav a{{color:var(--paper);text-decoration:none;margin-left:16px;opacity:.7}}nav a:hover{{opacity:1}}
main{{padding:0 28px 60px}}.meta{{color:var(--dim);font-size:12px}}.empty{{color:var(--dim)}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin-top:18px}}
.stat{{background:var(--ink2);border:1px solid #222;border-radius:14px;padding:16px}}.big{{font:800 40px/1 "Big Shoulders Display",Impact,sans-serif;color:var(--blue)}}
.stat .lbl{{margin:6px 0 2px;font-weight:600}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:10px}}
.brk{{display:block;background:var(--ink2);border:1px solid #222;border-radius:12px;padding:12px;color:inherit;text-decoration:none}}
.brk:hover{{border-color:var(--blue)}}.brk .x{{font:800 28px/1 "Big Shoulders Display",Impact,sans-serif;color:var(--blue)}}.brk .hook{{margin:6px 0}}
.kanban{{display:grid;grid-template-columns:repeat(4,minmax(220px,1fr));gap:12px;overflow-x:auto}}
.col{{background:var(--ink2);border-radius:14px;padding:10px;max-height:720px;overflow-y:auto}}.col h3{{font-size:14px;margin:4px 4px 10px}}.n{{color:var(--dim);font-weight:400}}
.card{{background:var(--ink3);border-left:3px solid var(--c);border-radius:10px;padding:10px;margin-bottom:8px}}
.card .top{{display:flex;justify-content:space-between;align-items:center}}.card .t{{font-weight:600;margin:6px 0 3px}}.card .q{{color:#c9c5bb;font-size:13px}}
.pill{{font-size:11px;font-weight:700;color:var(--ink);background:var(--c);border-radius:99px;padding:2px 8px}}
.cal{{display:grid;grid-template-columns:repeat(7,minmax(150px,1fr));gap:8px;overflow-x:auto}}
.day{{background:var(--ink2);border-radius:12px;padding:8px;min-height:120px}}.day h4{{margin:2px 4px 8px;font-size:12px;color:var(--dim);font-weight:500}}.day h4 b{{color:var(--paper)}}
.post{{background:color-mix(in srgb,var(--c) 16%,var(--ink3));border-left:3px solid var(--c);border-radius:8px;padding:6px 8px;margin-bottom:6px}}
.post .t{{font-size:13px}}.post.posted{{opacity:.55}}.post.failed{{outline:1px solid #FF5C5C}}
.lane{{background:#2a2a2a;border-radius:6px;padding:0 5px}}
.mixrow{{display:grid;grid-template-columns:170px 1fr;gap:12px;align-items:center;margin-bottom:10px}}
.bar{{display:flex;height:22px;border-radius:8px;overflow:hidden;background:#222}}.aim .bar{{opacity:.5}}
.legend span{{display:inline-flex;align-items:center;gap:6px;margin-right:14px;font-size:13px}}.legend i{{width:10px;height:10px;border-radius:3px;background:var(--c)}}
details{{margin-top:10px}}summary{{cursor:pointer;color:var(--amber,#F5B841)}}.warn{{color:#c9c5bb;font-size:13px}}
footer{{padding:20px 28px;color:var(--dim);font-size:12px}}
</style></head><body>
<header><div><div class="meta">PRYCE DIGITAL</div><h1>Content <b>Lab</b></h1></div>
<nav><a href="#breakouts">Breakouts</a><a href="#ideas">Idea bank</a><a href="#calendar">Calendar</a><a href="#mix">Funnel mix</a></nav></header>
<main>
<div class="stats">{stat_html}</div>
<div class="legend" style="margin-top:16px">{"".join(f'<span style="--c:{COLOURS[lv]}"><i></i>{NAMES[lv]} of funnel</span>' for lv in mix.LEVELS)}</div>
<h2 id="breakouts">Breakouts: posts beating their own account's usual numbers</h2>{section_breakouts(rows)}
<h2 id="ideas">Idea bank</h2>{section_ideas(bank)}
<h2 id="calendar">Next 14 days</h2>{section_calendar(specs, today)}
<h2 id="mix">Funnel mix, main account</h2>{section_mix(specs, today)}
</main><footer>Built {datetime.now(timezone.utc):%d %b %Y, %H:%M} UTC from the pryce-content repo. Breakouts are for studying structure only: never copy words, footage, music or looks.</footer>
</body></html>'''


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(ROOT / "out" / "board" / "index.html"))
    args = ap.parse_args(argv)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build(), encoding="utf-8")
    print(f"Board written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
