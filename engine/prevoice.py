"""Voice queued videos ahead of time, so a render needs no ElevenLabs API call for them.

The takes are made outside the API (in Claude, with the ElevenLabs connector, which gives the same
voice and model at half the credits until 31 Dec 2026) and filed into the saved voice folder under the
same names engine/voiceover.py looks up. The folder is a checkout of the `voice` branch:

    python -m publish.media checkout _voice --branch voice
    python engine/prevoice.py need --from 2026-12-21 --to 2027-01-10     # what still has no saved voice
    python engine/prevoice.py add queue/ID.json --audio take.mp3 --starts "0,0.08,0.4,..."
    python -m publish.media push _voice --branch voice -m "voice: ID"

`need` prints one JSON line per video: the script to read (the beats joined by a space, [audio tags]
kept) plus the voice and model to read it with. One take per video, read in one go.
`add` takes that recording and the start time, in seconds, of every word in the script in order
(each [tag] counts as a word, as the connector returns them). A one-take video keeps the recording
whole; any other video has it cut into one clip per line, trimmed and sped up as the engine would.
"""
import argparse, json, os, re, shutil, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import voiceover as vo  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
VIDEO = ("story-video", "race-video", "scene-video")


def lines_of(spec):
    d = spec.get("data", {})
    if spec.get("format") == "scene-video" and d.get("scene") == "flash":
        return [(d.get("vo") or "").strip()]  # a number flash has one optional spoken sentence
    return [(b.get("vo") or "").strip() for b in d.get("beats", [])]


def plan(spec):
    """What the engine will look up for this spec, or None if it has nothing spoken."""
    if spec.get("format") not in VIDEO:
        return None
    lines = lines_of(spec)
    if not any(lines):
        return None
    voice, model, settings, tempo, tagged = vo.delivery(spec)
    text, spans = vo.take_script(lines)
    one = bool((spec.get("data", {}).get("voice") or {}).get("oneTake")) and sum(1 for l in lines if l) > 1
    p = {"voice": voice, "model": model, "settings": settings, "tempo": tempo, "text": text, "spans": spans,
         "lines": lines, "oneTake": one}
    if one:
        h = vo.take_key(voice, text, model, settings, tempo)
        p["files"] = [f"{h}.take.mp3", f"{h}.take.json"]
    else:
        p["keys"] = [vo.line_key(voice, vo.line_body(lines, i, model, settings, tagged), tempo) if l else None
                     for i, l in enumerate(lines)]
        p["files"] = [f"{k}{ext}" for k in p["keys"] if k for ext in (".mp3", ".words.json")]
    return p


def alignment(text, starts, total):
    """Per-character start and end times from one start time per word."""
    toks = list(re.finditer(r"\S+", text))
    if len(toks) != len(starts):
        raise SystemExit(f"{len(starts)} start times for {len(toks)} words: {[t.group() for t in toks]}")
    if any(b < a for a, b in zip(starts, starts[1:])) or starts[0] < 0 or starts[-1] >= total:
        raise SystemExit("start times must rise and stay inside the recording")
    s, e = [0.0] * len(text), [0.0] * len(text)
    for i, t in enumerate(toks):
        a, b = starts[i], starts[i + 1] if i + 1 < len(toks) else total
        n = t.end() - t.start()
        for j in range(n):
            s[t.start() + j] = round(a + (b - a) * j / n, 3)
            e[t.start() + j] = round(a + (b - a) * (j + 1) / n, 3)
        if t.end() < len(text):  # the space after the word
            s[t.end()] = e[t.end()] = round(b, 3)
    return {"s": s, "e": e}


def add(spec, audio: Path, starts, shared: Path, force=False):
    p = plan(spec)
    if not p:
        raise SystemExit("nothing spoken in this spec")
    shared.mkdir(parents=True, exist_ok=True)
    if not force and all((shared / f).exists() for f in p["files"]):
        return "already saved"
    al = alignment(p["text"], starts, vo._secs(audio))
    if p["oneTake"]:
        shutil.copyfile(audio, shared / p["files"][0])
        (shared / p["files"][1]).write_text(json.dumps(al))
        return "saved whole (one take)"
    paths = [shared / f"{k}.mp3" if k else None for k in p["keys"]]
    for q in paths:
        if q:
            q.unlink(missing_ok=True)
    cuts = vo.cut_take(audio, al, p["spans"], p["text"], p["tempo"], paths)
    bad = [i + 1 for i, (k, c) in enumerate(zip(p["keys"], cuts)) if k and not c]
    if bad:
        raise SystemExit(f"line(s) {bad} could not be cut from the recording")
    for k, c in zip(p["keys"], cuts):
        if k:
            (shared / f"{k}.words.json").write_text(json.dumps(c["words"]))
    return f"saved as {sum(1 for k in p['keys'] if k)} line clip(s)"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python engine/prevoice.py")
    ap.add_argument("--shared", default=os.environ.get("VO_SHARED") or str(ROOT / "_voice"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("need")
    n.add_argument("specs", nargs="*")
    n.add_argument("--from", dest="lo", default="0000")
    n.add_argument("--to", dest="hi", default="9999")
    n.add_argument("--all", action="store_true", help="also list videos that already have saved voice")
    a = sub.add_parser("add")
    a.add_argument("spec")
    a.add_argument("--audio", required=True)
    a.add_argument("--starts", required=True)
    a.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    shared = Path(args.shared)
    if args.cmd == "add":
        starts = [float(x) for x in args.starts.replace(",", " ").split()]
        print(add(json.loads(Path(args.spec).read_text()), Path(args.audio), starts, shared, args.force))
        return 0
    files = [Path(f) for f in args.specs] or sorted((ROOT / "queue").glob("2*.json"))
    for f in files:
        if not (args.lo <= f.name[:10] <= args.hi + "~"):
            continue
        p = plan(json.loads(f.read_text()))
        if not p:
            continue
        saved = all((shared / x).exists() for x in p["files"])
        if saved and not args.all:
            continue
        print(json.dumps({"spec": str(f.relative_to(ROOT)) if f.is_absolute() else str(f), "saved": saved,
                          "chars": len(p["text"]), "words": len(p["text"].split()), "voice": p["voice"],
                          "model": p["model"], "settings": p["settings"], "text": p["text"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
