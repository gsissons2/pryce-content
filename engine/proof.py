#!/usr/bin/env python3
"""Real proof for posts: run Google Lighthouse (mobile, the same test PageSpeed Insights runs) on real
homepages in CI and keep only anonymised results.

    python engine/proof.py            # runs every target in proof/targets.json that has no result yet

proof/targets.json maps a slug to a base64-encoded URL, so the site's address is not sitting in plain
text in the repo; the script never prints it. For each target it saves, under assets/proof/<slug>/:
  result.json   score, FCP, LCP, speed index and the filmstrip timings (no URL, no page title)
  final.jpg     the loaded page as a grey mosaic, so no business name, logo, face or phone number can be read
Posts may show these as "a real <trade> homepage, name hidden". Never unblur them, and never name the site.

The Claude workspace can't reach outside sites, so this runs in the Render preview workflow."""
import base64, io, json, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGETS = ROOT / "proof" / "targets.json"
OUT = ROOT / "assets" / "proof"
MOSAIC = 24  # blocks across: the layout survives, no name, logo, face or phone number can be read


def anonymise(data_uri: str):
    from PIL import Image, ImageFilter
    raw = base64.b64decode(data_uri.split(",", 1)[1])
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    if im.width != 400:
        im = im.resize((400, round(im.height * 400 / im.width)), Image.LANCZOS)
    small = im.convert("L").resize((MOSAIC, max(1, round(im.height * MOSAIC / im.width))), Image.BILINEAR)
    im = small.resize(im.size, Image.NEAREST).convert("RGB")
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=82); return buf.getvalue()


def run(slug: str, url: str) -> bool:
    dest = OUT / slug
    if (dest / "result.json").exists() and (dest / "final.jpg").exists() and not any(dest.glob("f-*.jpg")):
        return True
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "lh.json"
        cmd = ["npx", "-y", "lighthouse@12", url, "--quiet", "--only-categories=performance", "--form-factor=mobile",
               "--output=json", f"--output-path={out}", "--chrome-flags=--headless=new --no-sandbox"]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
        if r.returncode != 0 or not out.exists():
            print(f"WARN proof {slug}: lighthouse failed (exit {r.returncode})", file=sys.stderr)
            return False
        lh = json.loads(out.read_text())
    a = lh["audits"]
    final = (a.get("final-screenshot", {}).get("details") or {}).get("data")
    dest.mkdir(parents=True, exist_ok=True)
    # no filmstrip frames: Lighthouse's thumbnails come from the unthrottled load, so their timings would
    # contradict the throttled FCP/LCP it scores. Only the loaded page is kept, as a grey mosaic.
    if final:
        (dest / "final.jpg").write_bytes(anonymise(final))
    num = lambda k: a.get(k, {}).get("numericValue")
    res = {"score": round((lh["categories"]["performance"]["score"] or 0) * 100),
           "fcp_ms": num("first-contentful-paint"), "lcp_ms": num("largest-contentful-paint"),
           "si_ms": num("speed-index"), "tbt_ms": num("total-blocking-time"),
           "lighthouse": lh.get("lighthouseVersion"), "fetched": lh.get("fetchTime"),
           "form_factor": "mobile"}
    (dest / "result.json").write_text(json.dumps(res, indent=2) + "\n")
    print(f"proof {slug}: score {res['score']}, LCP {round((res['lcp_ms'] or 0) / 100) / 10} s")
    return True


def main():
    if not TARGETS.exists():
        print("No proof/targets.json"); return 0
    targets = json.loads(TARGETS.read_text())
    for slug, enc in targets.items():
        if slug.startswith("_"):
            continue
        run(slug, base64.b64decode(enc).decode())
    return 0


if __name__ == "__main__":
    sys.exit(main())
