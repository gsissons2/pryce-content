"""Render changed specs on a PR, stage previews on the media branch, and write one PR comment.

    python -m publish.preview --pr 12 --changed changed.txt --comment comment.md --media-dir _media

Previews go to _media/previews/pr-<n>/<id>/ (the workflow pushes the branch) and the comment links
them through raw.githubusercontent.com, so PRs never deploy Pages.
Exit code 1 if any render check failed (the workflow still posts the comment first).
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from . import captions
from . import media
from .common import Assets, PublishError, kind_of
from .run import ROOT, render

MARKER = "<!-- pryce-preview -->"


def specs_to_render(changed: list[str], queue_dir: Path) -> list[Path]:
    """Changed queue/*.json files, plus any queue spec that uses a changed screen."""
    changed = [c.strip() for c in changed if c.strip()]
    picked = []
    for c in changed:
        p = ROOT / c
        if c.startswith("queue/") and c.endswith(".json") and p.is_file() and p.parent == queue_dir:
            picked.append(p)
    screens = {c for c in changed if c.startswith("screens/")}
    if screens:
        for p in sorted(queue_dir.glob("*.json")):
            text = p.read_text(encoding="utf-8")
            if p not in picked and any(f'"{s}"' in text for s in screens):
                picked.append(p)
    return picked


def _checks_table(checks) -> str:
    if not isinstance(checks, list) or not checks:
        return "No layout or fact-check problems.\n"
    rows = ["| level | where | problem |", "|---|---|---|"]
    for c in checks:
        if not isinstance(c, dict):
            continue
        where = f"slide {c['slide']}" if "slide" in c else ""
        msg = str(c.get("msg", "")).replace("|", "\\|").replace("\n", " ")
        rows.append(f"| {c.get('level', '')} | {where} | {msg} |")
    return "\n".join(rows) + "\n"


def build_section(spec: dict, code: int, log: str, checks, assets: Assets | None, urls: dict, note: str,
                  prepost: dict | None = None) -> str:
    sid = spec["id"]
    status = "FAIL" if code != 0 else "HOLD" if prepost and prepost.get("hold") else "PASS"
    lines = [f"### {status} `{sid}` ({spec.get('format', '?')})", ""]
    sched = spec.get("schedule") or {}
    if sched:
        lines.append("Schedule: " + ", ".join(f"{p} {t}" for p, t in sched.items()))
        lines.append("")
    if assets and urls:
        if assets.kind == "carousel":
            lines.append(" ".join(f'<a href="{urls[p.name]}"><img src="{urls[p.name]}" width="200"></a>'
                                  for p in assets.slides if p.name in urls))
            if assets.pdf and assets.pdf.name in urls:
                lines += ["", f"LinkedIn PDF: [carousel.pdf]({urls[assets.pdf.name]})"]
        else:
            if assets.cover and assets.cover.name in urls:
                lines.append(f'<a href="{urls[assets.video.name]}"><img src="{urls[assets.cover.name]}" width="200"></a>')
            lines += ["", f"Video: [video.mp4]({urls[assets.video.name]}) (tap the cover to open it)"]
        lines.append("")
    elif note:
        lines += [f"_{note}_", ""]
    lines += hooks_table(spec)
    lines += ["**Checks**", "", _checks_table(checks)]
    if prepost:
        lines += [prepost_md(prepost)]
    warnings = captions.check_spec(spec)
    if warnings:
        lines += ["**Caption warnings**", ""]
        lines += [f"- {w}" for ws in warnings.values() for w in ws]
        lines.append("")
    if code != 0:
        lines += ["<details><summary>Render log</summary>", "", "```", log.strip()[-1500:], "```", "</details>", ""]
    return "\n".join(lines)


def hooks_table(spec: dict) -> list[str]:
    """The hooks written for this post (spec "hooks", docs/HOOKS.md): the picked one, the runner-up and the rest."""
    rows = [h for h in spec.get("hooks") or [] if isinstance(h, dict) and h.get("text")]
    if not rows:
        return []
    rows.sort(key=lambda h: (not h.get("picked"), -(h.get("score") or 0)))
    out = ["**Hooks written** (docs/HOOKS.md: write five, ship the best two)", "", "| hook | score /10 | |", "|---|---|---|"]
    for i, h in enumerate(rows):
        second = h.get("runnerUp") or (i == 1 and rows[0].get("picked") and not any(r.get("runnerUp") for r in rows))
        mark = "picked" if h.get("picked") else "runner-up, ships as a variant" if second else ""
        text = " ".join(str(h["text"]).split()).replace("|", "\\|")
        out.append(f"| {text} | {h.get('score', '')} | {mark} |")
    return out + [""]


def prepost_md(r: dict) -> str:
    sys.path.insert(0, str(ROOT / "engine"))
    import prepost
    return prepost.markdown(r)


def load_prepost(out_dir: Path) -> dict | None:
    f = out_dir / "prepost.json"
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None
    except ValueError:
        return None


def summary_entry(spec: dict, code: int, assets: Assets | None, urls: dict, prepost: dict | None = None) -> dict:
    """One post for the Telegram notifier: image links, video link, first caption."""
    caps = spec.get("captions") or {}
    caption = next((caps[k] for k in ("instagram", "tiktok", "linkedin") if caps.get(k)), "")
    images, video = [], ""
    if assets and urls:
        if assets.kind == "carousel":
            images = [urls[p.name] for p in assets.slides if p.name in urls]
        else:
            if assets.cover and assets.cover.name in urls:
                images = [urls[assets.cover.name]]
            video = urls.get(assets.video.name, "")
    return {"id": spec["id"], "format": spec.get("format", "?"), "status": "FAIL" if code != 0 else "HOLD" if prepost and prepost.get("hold") else "PASS",
            "schedule": spec.get("schedule") or {}, "caption": caption,
            "captions": {k: v for k, v in caps.items() if isinstance(v, str) and v.strip()},
            "images": images, "video": video,
            "prepost": None if not prepost else {"score": prepost["score"], "hold": prepost["hold"],
                                                 "top": [f["msg"] for f in prepost["fixes"] if f["pts"]][:2]}}


def grid_preview(specs: list[dict], out: Path, media_root: Path | None, pr, summary: dict) -> str:
    """The Instagram grid these posts make (newest top left) and any rotation problems (engine/grid.py)."""
    sys.path.insert(0, str(ROOT / "engine"))
    import grid
    ig = [s for s in specs if grid.on_grid(s)]
    if len(ig) < 3:
        return ""
    problems = grid.rotation_problems(ig, out)
    summary["gridNotes"] = problems
    lines = ["### Instagram grid", ""]
    try:
        dest = grid.compose([grid.cover_file(s, out) for s in grid.grid_order(ig)], out / "grid.jpg")
        if media_root is not None:
            media.stage_files([dest], media_root)
            url = media.url_for(f"previews/pr-{pr}/grid.jpg", dest.read_bytes(), media.RAW_BASE)
            summary["grid"] = url
            lines += [f'<img src="{url}" width="420">', ""]
    except Exception as e:  # the grid is a nice-to-have, never block the preview
        lines += [f"Grid not made: {e}", ""]
    lines += [f"- {m}" for m in problems] or ["Cover rotation OK: no neighbours share a layout or background."]
    return "\n".join(lines) + "\n\n"


def mix_preview(specs: list[dict], queue_dir: Path, out: Path, summary: dict) -> str:
    """Style rotation warnings for these posts against the whole queue (engine/mix.py). Never fails the check."""
    if not specs:
        return ""
    sys.path.insert(0, str(ROOT / "engine"))
    import mix
    try:
        everything = mix.load([str(p) for p in sorted(queue_dir.glob("*.json"))])
        notes = mix.problems(everything, out, {s["id"] for s in specs})
    except Exception as e:  # a nice-to-have, never block the preview
        return f"### Style mix\n\nNot checked: {e}\n\n"
    summary["mixNotes"] = notes
    for n in notes:
        print(f"::warning title=Style mix::{n}")  # shows on the workflow run; a warning, not a failure
    if not notes and not any(mix.family(s) for s in specs):
        return ""
    lines = ["### Style mix", ""] + ([f"- {n}" for n in notes] or ["Video styles rotate OK: no family twice in a day or in the same slot two days running."])
    return "\n".join(lines) + "\n\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m publish.preview")
    ap.add_argument("--pr", required=True)
    ap.add_argument("--changed", required=True, help="file with one changed path per line")
    ap.add_argument("--comment", required=True, help="write the comment markdown here")
    ap.add_argument("--queue", default=str(ROOT / "queue"))
    ap.add_argument("--out", default=str(ROOT / "out"))
    ap.add_argument("--media-dir", help="media branch checkout to stage previews into")
    ap.add_argument("--summary", help="also write a JSON summary here (for the Telegram notifier)")
    args = ap.parse_args(argv)

    queue_dir = Path(args.queue).resolve()
    paths = specs_to_render(Path(args.changed).read_text(encoding="utf-8").splitlines(), queue_dir)
    sections, failed = [], False
    summary_posts, rendered = [], []
    media_root = None
    if args.media_dir:
        media_root = Path(args.media_dir) / "previews" / f"pr-{args.pr}"
        if media_root.exists():
            shutil.rmtree(media_root)  # each run replaces this PR's previews
    for path in paths:
        spec = json.loads(path.read_text(encoding="utf-8"))
        code, log = render(path, Path(args.out))
        print(log.rstrip())
        failed |= code != 0
        out_dir = Path(args.out) / spec["id"]
        checks = []
        if (out_dir / "checks.json").is_file():
            checks = json.loads((out_dir / "checks.json").read_text(encoding="utf-8"))
        assets, urls, note = None, {}, ""
        try:
            kind_of(spec)
            assets = Assets.from_dir(spec, out_dir)
            if media_root is None:
                note = "Previews not staged (no --media-dir)."
            else:
                files = assets.all_files()
                media.stage_files(files, media_root / spec["id"])
                urls = {f.name: media.url_for(f"previews/pr-{args.pr}/{spec['id']}/{f.name}", f.read_bytes(),
                                              media.RAW_BASE) for f in files}
        except PublishError as e:
            note = f"Previews not staged: {e}"
        pp = load_prepost(out_dir)
        if pp and pp.get("hold"):
            failed = True  # a held post fails the preview check, so its batch can't auto-post
        sections.append(build_section(spec, code, log, checks, assets, urls, note, pp))
        summary_posts.append(summary_entry(spec, code, assets, urls, pp))
        rendered.append(spec)

    head = [MARKER, "## Render preview", ""]
    if not paths:
        head.append("No post specs changed in this PR, nothing to render.")
    else:
        head.append(f"{len(paths)} spec(s) rendered. {'Some checks FAILED, fix before merging.' if failed else 'All checks passed.'}")
        head.append("Merging this PR approves these posts for publishing on their schedule.")
    summary = {"posts": summary_posts}
    grid_md = grid_preview(rendered, Path(args.out), media_root, args.pr, summary)
    grid_md += mix_preview(rendered, queue_dir, Path(args.out), summary)
    summary_json = json.dumps(summary, indent=2)
    if args.summary:
        Path(args.summary).write_text(summary_json, encoding="utf-8")
    if media_root is not None and paths:
        # Kept on the media branch so the Telegram bot can resend the full batch on /pending.
        media_root.mkdir(parents=True, exist_ok=True)
        (media_root / "summary.json").write_text(summary_json, encoding="utf-8")
    Path(args.comment).write_text("\n".join(head) + "\n\n" + grid_md + "\n---\n\n".join(sections), encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
