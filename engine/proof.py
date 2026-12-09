#!/usr/bin/env python3
"""Real proof for posts: run Google Lighthouse (mobile, the same test PageSpeed Insights runs) on real
homepages in CI and keep only anonymised results.

    python engine/proof.py            # runs every target in proof/targets.json that has no result yet

proof/targets.json maps a slug to a base64-encoded URL, so the site's address is not sitting in plain
text in the repo; the script never prints it. For each target it saves, under assets/proof/<slug>/:
  result.json   score, FCP, LCP, speed index and the filmstrip timings (no URL, no page title)
  f-<ms>.jpg    filmstrip frames, blurred so no business name, phone number or logo can be read
  final.jpg     the loaded page, blurred the same way
Posts may show these as "a real <trade> homepage, name hidden". Never unblur them, and never name the site.

The Claude workspace can't reach outside sites, so this runs in the Render preview workflow."""
import base64, io, json, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGETS = ROOT / "proof" / "targets.json"
OUT = ROOT / "assets" / "proof"
BLUR = 6  # px at 400 px wide: shapes and colours survive, text does not


def anonymise(data_uri: str):
    from PIL import Image, ImageFilter
    raw = base64.b64decode(data_uri.split(",", 1)[1])
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    if im.width != 400:
        im = im.resize((400, round(im.height * 400 / im.width)), Image.LANCZOS)
    im = im.filter(ImageFilter.GaussianBlur(BLUR))
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=82); return buf.getvalue()


def run(slug: str, url: str) -> bool:
    dest = OUT / slug
    if (dest / "result.json").exists():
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
    frames = (a.get("screenshot-thumbnails", {}).get("details") or {}).get("items", [])
    final = (a.get("final-screenshot", {}).get("details") or {}).get("data")
    dest.mkdir(parents=True, exist_ok=True)
    kept = []
    for f in frames:
        ms = int(round(f["timing"]))
        (dest / f"f-{ms:05d}.jpg").write_bytes(anonymise(f["data"])); kept.append(ms)
    if final:
        (dest / "final.jpg").write_bytes(anonymise(final))
    num = lambda k: a.get(k, {}).get("numericValue")
    res = {"score": round((lh["categories"]["performance"]["score"] or 0) * 100),
           "fcp_ms": num("first-contentful-paint"), "lcp_ms": num("largest-contentful-paint"),
           "si_ms": num("speed-index"), "tbt_ms": num("total-blocking-time"),
           "frames_ms": kept, "lighthouse": lh.get("lighthouseVersion"), "fetched": lh.get("fetchTime"),
           "form_factor": "mobile"}
    (dest / "result.json").write_text(json.dumps(res, indent=2) + "\n")
    print(f"proof {slug}: score {res['score']}, LCP {round((res['lcp_ms'] or 0) / 100) / 10} s, {len(kept)} frames")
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
