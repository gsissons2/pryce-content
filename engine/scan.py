"""Real proof for accommodation posts: a survey of independent Gippsland accommodation homepages.

Runs in CI (the render-preview "photos" job), never locally (the container can't reach outside sites).
It finds independent caravan parks, cabin parks and motels from the regional tourism board's public
product listings (visitgippsland.com.au sitemap -> product page -> its "View website" link), opens each
homepage once, and counts two things a guest looks for on the first page:

  - does the homepage mention dogs or pets at all? (cabin and caravan parks)
  - does the homepage show a price? (all)

Only counts are saved, in assets/proof/scan-gippsland/result.json. No business names or URLs are written
anywhere: the repo is public. Chains (BIG4, NRMA, Ingenia, Discovery, Tasman, G'day) are left out.
Skips itself if the result already exists (delete it to rerun)."""
from __future__ import annotations

import html
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "proof" / "scan-gippsland" / "result.json"
SITEMAP = "https://www.visitgippsland.com.au/sitemaps-1-section-products-{}-sitemap.xml"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"}
PARK = re.compile(r"caravan|holiday-park|tourist-park|cabin|cottage")
MOTEL = re.compile(r"motel|motor-inn")
CHAIN = re.compile(r"big4|big-4|nrma|ingenia|discovery|tasman|gday|g-day|top-tourist|reflections")
WEB = re.compile(r'<a\b[^>]*?href=["\'](https?://[^"\']+)["\'][^>]*>(?:(?!</a>).){0,300}?View website', re.I | re.S)
DOG = re.compile(r"\b(dogs?|pets?|pet[- ]friendly)\b", re.I)
PRICE = re.compile(r"\$\s?\d{2,3}(?:\.\d{2})?\b")
MAX_SITES = 120


def text_of(page: str) -> str:
    page = re.sub(r"(?is)<(script|style|noscript|template)[^>]*>.*?</\1>", " ", page)
    return html.unescape(re.sub(r"(?s)<[^>]+>", " ", page))


def get(url: str, timeout: int = 20) -> str | None:
    try:
        r = requests.get(url, headers=UA, timeout=timeout, allow_redirects=True)
        return r.text if r.ok else None
    except requests.RequestException:
        return None


def main() -> int:
    if OUT.exists():
        print("scan-gippsland: result exists, skipping")
        return 0
    products = []
    for n in range(1, 10):
        sm = get(SITEMAP.format(n))
        if not sm or "<loc>" not in sm:
            break
        products += re.findall(r"<loc>\s*(https://www\.visitgippsland\.com\.au/products/[^<\s]+)\s*</loc>", sm)
    if not products:
        print("scan-gippsland: sitemap unavailable")
        return 1
    picked = []
    for u in products:
        slug = u.rstrip("/").rsplit("/", 1)[-1]
        if CHAIN.search(slug):
            continue
        kind = "park" if PARK.search(slug) else "motel" if MOTEL.search(slug) else None
        if kind:
            picked.append((kind, u))
    print(f"scan-gippsland: {len(products)} products, {len(picked)} independent parks/motels")
    seen, rows = set(), []
    stats = {"product_ok": 0, "link": 0, "home_ok": 0, "js_shell": 0}
    for kind, u in picked[:MAX_SITES]:
        page = get(u)
        time.sleep(0.5)
        if page:
            stats["product_ok"] += 1
            if stats["product_ok"] == 1:
                i = page.find("View website")
                print("scan-gippsland: first product page, around 'View website':", re.sub(r"https?://[^\s\"']+", "<url>", page[max(0, i - 400):i + 40]) if i >= 0 else "not found")
        m = WEB.search(page or "")
        if not m:
            continue
        stats["link"] += 1
        site = m.group(1)
        host = re.sub(r"^https?://(www\.)?", "", site).split("/")[0].lower()
        if host in seen or "visitgippsland" in host or "facebook" in host or "booking.com" in host:
            continue
        seen.add(host)
        home = get(site)
        time.sleep(0.5)
        if not home:
            continue
        stats["home_ok"] += 1
        t = text_of(home)
        if len(t.split()) < 40:  # a JS-only shell: we can't tell what a guest sees, so leave it out
            stats["js_shell"] += 1
            continue
        rows.append({"kind": kind, "dog": bool(DOG.search(t)), "price": bool(PRICE.search(t))})
    parks = [r for r in rows if r["kind"] == "park"]
    motels = [r for r in rows if r["kind"] == "motel"]
    pct = lambda a, b: round(100 * a / b) if b else None
    res = {
        "source": "Independent Gippsland accommodation listed on the regional tourism board's site; each homepage opened once; chains left out",
        "fetched": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "n_all": len(rows),
        "all_no_price": sum(not r["price"] for r in rows),
        "all_no_price_pct": pct(sum(not r["price"] for r in rows), len(rows)),
        "n_parks": len(parks),
        "parks_no_dog": sum(not r["dog"] for r in parks),
        "parks_no_dog_pct": pct(sum(not r["dog"] for r in parks), len(parks)),
        "parks_no_price": sum(not r["price"] for r in parks),
        "n_motels": len(motels),
        "motels_no_price": sum(not r["price"] for r in motels),
        "motels_no_price_pct": pct(sum(not r["price"] for r in motels), len(motels)),
    }
    print("scan-gippsland:", stats)
    if len(rows) < 15:
        print("scan-gippsland: too few homepages read to say anything, not saving")
        return 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
