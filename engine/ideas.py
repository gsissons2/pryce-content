#!/usr/bin/env python3
"""Idea bank: where every post starts (WRITER.md "Idea bank", Graham 22 Dec 2026).

Ideas live in data/ideas.json, one post-worthy question each, tagged with a funnel level (top, middle,
bottom) and a pillar. Breakouts (Reels that beat their own account's median, publish/swipe.py ->
data/breakouts.json) come in as status "breakout" until the writer gives them a Pryce angle. The writer
picks ideas at the funnel mix in config/funnel.json (80% top, 15% middle, 5% bottom) and links each spec
with "idea": "<id>"; `sync` then marks the idea scheduled or posted.

    python engine/ideas.py check                # schema, funnel levels, top ideas that read like middle
    python engine/ideas.py plan 28              # pick 28 ideas at the funnel mix, spread over pillars
    python engine/ideas.py breakouts            # turn new breakouts into ideas to angle
    python engine/ideas.py sync queue           # mark ideas used by specs in queue/ (and queue/lanes/*)
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mix  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BANK = ROOT / "data" / "ideas.json"
BREAKOUTS = ROOT / "data" / "breakouts.json"
STATUSES = ("breakout", "new", "picked", "scheduled", "posted", "dropped")
LEVELS = mix.LEVELS


def load(path: Path = BANK) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def save(bank: dict, path: Path = BANK) -> None:
    path.write_text(json.dumps(bank, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def as_spec(idea: dict) -> dict:
    """An idea dressed as a spec, so the funnel rules in engine/mix.py can read its words."""
    return {"id": idea["id"], "funnel": idea.get("funnel"),
            "data": {"text": [idea.get("title", ""), idea.get("bigQuestion", ""), *idea.get("hooks", [])]}}


def check(bank: dict) -> list[str]:
    out, seen = [], set()
    pillars = bank.get("pillars", {})
    for i in bank.get("ideas", []):
        iid = i.get("id", "?")
        if iid in seen:
            out.append(f"{iid}: duplicate id")
        seen.add(iid)
        if i.get("status") not in STATUSES:
            out.append(f"{iid}: status must be one of {', '.join(STATUSES)}")
        if i.get("status") in ("breakout", "dropped"):
            continue  # not angled (or set aside): no funnel or pillar needed
        if i.get("funnel") not in LEVELS:
            out.append(f"{iid}: funnel must be top, middle or bottom")
        if i.get("pillar") not in pillars:
            out.append(f"{iid}: pillar '{i.get('pillar')}' is not in pillars")
        if not i.get("bigQuestion"):
            out.append(f"{iid}: needs a bigQuestion (the one question the post answers)")
        if len(i.get("hooks") or []) < 3:
            out.append(f"{iid}: needs at least 3 hook ideas")
        if i.get("funnel") == "top":
            why = mix.not_top_reasons(as_spec(i))
            if why:
                out.append(f"{iid}: marked top but has {'; '.join(why)}")
    return out


def plan(bank: dict, n: int, cfg: dict | None = None) -> dict[str, list[dict]]:
    """Pick n unused ideas at the funnel mix, taking pillars in turn so no pillar dominates."""
    cfg = cfg or mix.funnel_config()
    target = cfg["target"]
    want = {lv: round(target[lv] * n) for lv in LEVELS}
    want["top"] += n - sum(want.values())
    picked: dict[str, list[dict]] = {}
    for lv in LEVELS:
        pool = [i for i in bank.get("ideas", []) if i.get("status") == "new" and i.get("funnel") == lv]
        by_pillar: dict[str, list[dict]] = {}
        for i in pool:
            by_pillar.setdefault(i.get("pillar", ""), []).append(i)
        order, rows = sorted(by_pillar), []
        while len(rows) < want[lv] and any(by_pillar.values()):
            for p in order:
                if by_pillar[p] and len(rows) < want[lv]:
                    rows.append(by_pillar[p].pop(0))
        picked[lv] = rows
    return picked


def from_breakouts(bank: dict, rows: list[dict], today: str | None = None) -> list[dict]:
    """New breakout rows become ideas with status 'breakout' (once per post address)."""
    today = today or date.today().isoformat()
    known = {(i.get("source") or {}).get("url") for i in bank.get("ideas", [])}
    n = max([int(i["id"].split("-")[-1]) for i in bank.get("ideas", []) if i.get("id", "").startswith("idea-")] or [0])
    added = []
    for r in sorted(rows, key=lambda r: -float(r.get("ratio") or 0)):
        if not r.get("url") or r["url"] in known:
            continue
        n += 1
        idea = {"id": f"idea-{n:03d}", "title": r.get("hook") or f"Breakout from @{r.get('account')}",
                "funnel": None, "pillar": None, "format": None, "bigQuestion": "", "hooks": [],
                "why": f"{r.get('ratio')}x @{r.get('account')}'s usual reach",
                "source": {"kind": "breakout", "account": r.get("account"), "url": r["url"], "ratio": r.get("ratio"),
                           "niche": r.get("niche"), "at": r.get("at")},
                "status": "breakout", "specs": [], "added": today}
        bank.setdefault("ideas", []).append(idea)
        known.add(r["url"])
        added.append(idea)
    return added


def sync(bank: dict, specs: list[dict], today: date | None = None) -> list[str]:
    """Mark ideas that specs use: scheduled, or posted once every scheduled platform has a published entry."""
    today = today or date.today()
    ideas = {i["id"]: i for i in bank.get("ideas", [])}
    notes = []
    for s in specs:
        iid = s.get("idea")
        if not iid:
            continue
        idea = ideas.get(iid)
        if idea is None:
            notes.append(f"{s.get('id')}: idea {iid} is not in data/ideas.json")
            continue
        if s["id"] not in idea["specs"]:
            idea["specs"].append(s["id"])
        sched, pub = set(s.get("schedule") or {}), set(s.get("published") or {})
        status = "posted" if sched and sched <= pub else "scheduled"
        if idea.get("status") != "posted" and idea.get("status") != status:
            idea["status"] = status
            notes.append(f"{iid} -> {status} ({s['id']})")
        if s.get("funnel") and idea.get("funnel") and s["funnel"] != idea["funnel"]:
            notes.append(f"{s['id']}: funnel {s['funnel']} but its idea {iid} is {idea['funnel']}")
    return notes


def queue_specs(queue: Path) -> list[dict]:
    return mix.load([str(p) for p in sorted(queue.glob("*.json"))] + [str(p) for p in sorted(queue.glob("lanes/*/*.json"))])


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    p = sub.add_parser("plan")
    p.add_argument("n", type=int)
    sub.add_parser("breakouts")
    s = sub.add_parser("sync")
    s.add_argument("queue", nargs="?", default=str(ROOT / "queue"))
    args = ap.parse_args(argv)
    bank = load()
    if args.cmd == "check":
        found = check(bank)
        for m in found:
            print(f"warn: {m}")
        counts = {lv: sum(1 for i in bank["ideas"] if i.get("funnel") == lv and i.get("status") == "new") for lv in LEVELS}
        print(f"{len(bank['ideas'])} ideas; unused: {counts['top']} top / {counts['middle']} middle / {counts['bottom']} bottom; "
              f"{sum(1 for i in bank['ideas'] if i.get('status') == 'breakout')} breakouts to angle.")
        return 1 if found else 0
    if args.cmd == "plan":
        picked = plan(bank, args.n)
        for lv in LEVELS:
            print(f"## {lv} ({len(picked[lv])})")
            for i in picked[lv]:
                print(f"- {i['id']} [{i['pillar']}] {i['title']} | {i.get('format') or ''}")
        short = args.n - sum(len(v) for v in picked.values())
        if short:
            print(f"warn: the bank is {short} ideas short. Add ideas (WRITER.md 'Idea bank') before writing the batch.")
        return 0
    if args.cmd == "breakouts":
        rows = json.loads(BREAKOUTS.read_text()).get("rows", []) if BREAKOUTS.is_file() else []
        added = from_breakouts(bank, rows)
        save(bank)
        print(f"{len(added)} new breakouts added to the idea bank.")
        for i in added:
            print(f"- {i['id']} {i['why']}: {i['title'][:80]} {i['source']['url']}")
        return 0
    if args.cmd == "sync":
        notes = sync(bank, queue_specs(Path(args.queue)))
        save(bank)
        for m in notes:
            print(m)
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
