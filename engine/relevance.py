#!/usr/bin/env python3
"""Breakout relevance: how useful is a Reel that beat its account's median to a website studio's content?

The creator scan (publish/swipe.py) finds Reels that beat their own account's usual reach, but most are noise
for Pryce: motivational talk, celebrity and entertainment, non-English feeds, giveaways, comment-word bait and
series (eight near-identical episodes of one show). This scores each row 0-100 from its first caption line,
account, niche and multiple, with every rule and weight in config/relevance.json, and groups series so only
the best of each is shown.

    python engine/relevance.py data/breakouts.json         # re-score the file in place, print the top rows
    python engine/relevance.py data/breakouts.json --dry   # print only

Only the standard library: the English check is a stopword ratio, series use difflib.
"""
from __future__ import annotations

import argparse
import difflib
import json
import math
import re
import sys
import unicodedata
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "relevance.json"

EN_STOP = set("""a about after again all also am an and any are as at be because been before being but by can could
did do does doing don't down each even ever every few for from get got had has have having he her here his how i i'm
if in into is isn't it it's its just let like made make me more most much must my never no not now of off on once one
only or other our out over own really same see she should so some such than that the their them then there these they
this those through to too try under until up very want was we well were what when where which while who why will with
would you you're your yours yourself""".split())
FOREIGN_STOP = set("""não nao que de da do das dos uma um para com sem você voce também tambem esse essa isso meu minha
sua seu nos nós às as vezes tudo gente precisa fazer algo por neste natal mais muito el la las los del en y es por
para una con sin feliz día dia navidad qué como pero más está esta todo""".split()) - {"as", "do", "a", "i"}
WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?")
TAG = re.compile(r"[#@][\w.]+")
BAIT_WORD = re.compile(r"comment\s+[\"“'‘]?[A-Za-z0-9]+[\"”'’]?", re.I)


def load_config(path: Path = CONFIG) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=256)
def _rx(pattern: str) -> re.Pattern:
    return re.compile(rf"(?<![\w]){pattern}(?![\w])", re.I)


def _hits(text: str, patterns: list[str]) -> list[str]:
    return [p for p in patterns if _rx(p).search(text)]


def clean(text: str) -> str:
    return (text or "").replace("’", "'").replace("‘", "'").strip()


def english(text: str, cfg: dict | None = None) -> tuple[bool, str]:
    """(is_english, why). Short or empty captions count as English: there is nothing to judge."""
    e = (cfg or load_config())["english"]
    body = TAG.sub(" ", clean(text))
    letters = [c for c in body if c.isalpha()]
    if letters and sum(1 for c in letters if c.isascii() or unicodedata.name(c, "").startswith("LATIN")) / len(letters) < 0.6:
        return False, "not Latin script"
    words = [w.lower().replace("’", "'") for w in WORD.findall(body)]
    en = sum(1 for w in words if w in EN_STOP)
    fo = sum(1 for w in words if w in FOREIGN_STOP)
    if len(words) >= 3 and fo > en:
        return False, f"{fo} foreign vs {en} English stopwords"
    if len(words) >= e["minWords"] and en / len(words) < e["minRatio"] and fo >= en:
        return False, f"English stopwords {en}/{len(words)}"
    return True, ""


def score(row: dict, cfg: dict | None = None) -> tuple[int, list[str]]:
    """(0-100, reasons) for one breakout row ({hook, account, niche, ratio})."""
    cfg = cfg or load_config()
    text = clean(row.get("hook") or row.get("title") or "")
    account = (row.get("account") or "").lower().lstrip("@")
    s = float(cfg["base"])
    why: list[str] = []

    s += cfg["niche"].get(row.get("niche") or "", 0)
    adj = cfg["accounts"].get(account)
    if isinstance(adj, (int, float)) and adj:
        s += adj
        why.append(f"account {account} {adj:+g}")

    if not text:
        s += cfg["emptyHook"]
        why.append("no caption")
    on_topic = 0
    for g in cfg["groups"]:
        if _hits(text, g["patterns"]):
            s += g["weight"]
            on_topic += 1
            why.append(f"{g['name']} +{g['weight']}")
    for g in cfg["offTopic"]:
        if _hits(text, g["patterns"]):
            s += g["weight"]
            why.append(f"{g['name']} {g['weight']}")

    if _hits(text, cfg["bait"]["patterns"]):
        rest = BAIT_WORD.sub(" ", text)
        substance = any(_hits(rest, g["patterns"]) for g in cfg["groups"] if g["name"] in cfg["bait"]["substance"])
        w = cfg["bait"]["weight"] / (2 if substance else 1)
        s += w
        why.append(f"comment bait {w:+g}")
    if _hits(text, cfg["giveaway"]["patterns"]):
        s += cfg["giveaway"]["weight"]
        why.append(f"giveaway/promo {cfg['giveaway']['weight']}")

    ok, reason = english(text, cfg)
    if not ok:
        s += cfg["english"]["weight"]
        why.append(f"not English ({reason})")
    tags = {t[1:].lower() for t in TAG.findall(text)}
    if tags & set(cfg["english"]["foreignHashtags"]):
        s += cfg["english"]["foreignHashtagWeight"]
        why.append("foreign-audience hashtags")

    n_words = len(WORD.findall(TAG.sub(" ", text)))
    if text and not on_topic:
        s += cfg["noTopic"]["weight"]
        why.append(f"nothing on topic {cfg['noTopic']['weight']}")
    if text and n_words <= cfg["shortHook"]["maxWords"] and not on_topic:
        s += cfg["shortHook"]["weight"]
        why.append("too short to borrow")

    ratio = float(row.get("ratio") or 0)
    if ratio > 1:
        boost = min(cfg["multiple"]["cap"], cfg["multiple"]["perLog10"] * math.log10(ratio))
        s += boost
        if boost >= 1:
            why.append(f"{ratio:g}x +{boost:.0f}")
    return max(0, min(100, round(s))), why


def norm(text: str) -> str:
    t = clean(text).lower()
    t = re.sub(r"\d+", "#", t)
    t = "".join(c if (c.isalnum() or c in " #") else " " for c in t)
    return re.sub(r"\s+", " ", t).strip()


def same_series(a: str, b: str, cfg: dict) -> bool:
    if not a or not b:
        return False
    sc = cfg["series"]
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    if n >= sc["minPrefix"] or (a == b):
        return True
    return difflib.SequenceMatcher(None, a, b).ratio() >= sc["minSimilarity"]


def group_series(rows: list[dict], cfg: dict | None = None, text_key: str = "hook") -> list[list[int]]:
    """Index groups (2 or more) of rows from one account whose captions are near-identical or share a long opening."""
    cfg = cfg or load_config()
    parent = list(range(len(rows)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    by_acct: dict[str, list[int]] = {}
    for i, r in enumerate(rows):
        by_acct.setdefault((r.get("account") or "").lower(), []).append(i)
    normed = [norm(r.get(text_key) or "") for r in rows]
    for idx in by_acct.values():
        for k, i in enumerate(idx):
            for j in idx[k + 1:]:
                if find(i) != find(j) and same_series(normed[i], normed[j], cfg):
                    parent[find(j)] = find(i)
    groups: dict[int, list[int]] = {}
    for i in range(len(rows)):
        groups.setdefault(find(i), []).append(i)
    return [g for g in groups.values() if len(g) > 1]


def series_id(account: str, text: str) -> str:
    slug = "-".join(norm(text).replace("#", "n").split()[:6])[:48]
    return f"{(account or '').lower()}:{slug}"


def best_first(rows: list[dict], group: list[int]) -> list[int]:
    return sorted(group, key=lambda i: (-(rows[i].get("relevance") or 0), -float(rows[i].get("ratio") or 0)))


def annotate(rows: list[dict], cfg: dict | None = None) -> list[dict]:
    """Score every row and mark series in place: each row gets `relevance` (0-100) and `relevanceWhy`; in a
    series the best row keeps `series: null` and gets `seriesSize`, the rest get `series` (hidden by default)."""
    cfg = cfg or load_config()
    for r in rows:
        r["relevance"], why = score(r, cfg)
        r["relevanceWhy"] = "; ".join(why)
        r["series"] = None
        r.pop("seriesSize", None)
    for g in group_series(rows, cfg):
        order = best_first(rows, g)
        best = rows[order[0]]
        sid = series_id(best.get("account"), best.get("hook") or "")
        best["seriesSize"] = len(g)
        for i in order[1:]:
            rows[i]["series"] = sid
    return rows


def visible(rows: list[dict], cfg: dict | None = None) -> list[dict]:
    """Rows worth showing: at or over the threshold and not a hidden series member."""
    cfg = cfg or load_config()
    return [r for r in rows if (r.get("relevance") or 0) >= cfg["threshold"] and not r.get("series")]


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="python engine/relevance.py")
    ap.add_argument("path", nargs="?", default=str(ROOT / "data" / "breakouts.json"))
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--top", type=int, default=15)
    args = ap.parse_args(argv)
    cfg = load_config()
    path = Path(args.path)
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = annotate(data.get("rows", []), cfg)
    shown = visible(rows, cfg)
    hidden = sum(1 for r in rows if r.get("series"))
    print(f"{len(rows)} rows: {len(shown)} at or over {cfg['threshold']} and shown; {hidden} hidden as series repeats.")
    for r in sorted(shown, key=lambda r: (-r["relevance"], -float(r.get("ratio") or 0)))[: args.top]:
        print(f"{r['relevance']:>3}  {r.get('ratio'):>7}x  @{r.get('account'):<16} {(r.get('hook') or '')[:90]}")
    if not args.dry:
        path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
