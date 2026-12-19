"""Voiceover for story-video specs, from ElevenLabs.

Each beat's `vo` line becomes one audio clip. Clips are cached by text + voice + settings, so
re-rendering an unchanged spec costs nothing. Neighbouring lines are sent as context
(previous_text / next_text) so the delivery flows like one read, not a list of sentences.

Settings (env): ELEVENLABS_API_KEY (secret), ELEVENLABS_VOICE_ID (optional, default below),
ELEVENLABS_MODEL (optional). A spec's data.voice overrides the voice and delivery for that video.

Saved voice (env VO_SHARED, a folder): clips are looked up there before the API is called, and every
clip the API makes is copied there. The workflows point it at a checkout of the `voice` branch, so a
line is paid for once, whichever PR or run voiced it first (19 Dec 2026: previews re-voiced every
rewrite on every push and used the whole month's credits in a night). engine/prevoice.py fills the
same folder with takes made ahead of time, so a render needs no API call at all for those.
"""
import hashlib, json, os, shutil, subprocess
from pathlib import Path

API = "https://api.elevenlabs.io/v1/text-to-speech/{voice}"
# "Emma", an Australian English voice from the ElevenLabs library, on Eleven v4 with [audio tags]
# in the script for delivery (Graham's pick, 7 Dec 2026). Swap the voice with the ELEVENLABS_VOICE_ID
# variable (e.g. Graham's own cloned voice) without touching code.
DEFAULT_VOICE = "56bWURjYFHyYyVf490Dp"
DEFAULT_MODEL = "eleven_v4"
DEFAULT_TEMPO = 1.15  # v4 has no speed setting; the finished clip is sped up, pitch kept
# Plain delivery, not an ad read, but quick: Graham found 1.0 and 1.15 too slow. 1.2 is the API maximum.
SETTINGS = {"stability": 0.0, "similarity_boost": 0.75, "style": 0.15, "use_speaker_boost": True, "speed": 1.2}


def _shared():
    d = os.environ.get("VO_SHARED")
    return Path(d) if d else None


def _pull(cache: Path, *names) -> bool:
    """Copy a clip's files from the saved voice into the working cache. True if all are now there."""
    sh = _shared()
    if sh and not all((cache / n).exists() for n in names) and all((sh / n).exists() for n in names):
        cache.mkdir(parents=True, exist_ok=True)
        for n in names:
            shutil.copyfile(sh / n, cache / n)
    return all((cache / n).exists() for n in names)


def _share(cache: Path, *names):
    """Copy a clip the API just made into the saved voice, so no other run pays for it again."""
    sh = _shared()
    if not sh:
        return
    sh.mkdir(parents=True, exist_ok=True)
    for n in names:
        if (cache / n).exists():
            shutil.copyfile(cache / n, sh / n)


def delivery(spec: dict):
    """(voice, model, settings, tempo, tagged) for a spec, from the defaults, the env and data.voice."""
    # A spec can try another voice or delivery: "voice": {"id", "speed", "stability", "style"}.
    over = spec.get("data", {}).get("voice") or {}
    voice = over.get("id") or os.environ.get("ELEVENLABS_VOICE_ID") or DEFAULT_VOICE
    model = over.get("model") or os.environ.get("ELEVENLABS_MODEL") or DEFAULT_MODEL
    settings = {**SETTINGS, **{k: over[k] for k in ("speed", "stability", "style", "similarity_boost") if k in over}}
    # v3/v4 models take [audio tags] for delivery but only stability and similarity; they have no
    # speed control, so "tempo" speeds the finished clip up instead (pitch kept).
    tagged = model.startswith(("eleven_v3", "eleven_v4"))
    if tagged:
        settings = {k: settings[k] for k in ("stability", "similarity_boost")}
    elif "stability" not in over:
        settings["stability"] = 0.5  # v2 models get muddy at 0
    tempo = float(over.get("tempo", DEFAULT_TEMPO if tagged else 1.0))
    return voice, model, settings, tempo, tagged


def line_body(lines, i, model, settings, tagged):
    return {"text": lines[i], "model_id": model, "voice_settings": settings,
            "previous_text": None if tagged else " ".join(l for l in lines[:i] if l)[-600:] or None,
            "next_text": None if tagged else " ".join(l for l in lines[i + 1:] if l)[:600] or None}


def line_key(voice, body, tempo):
    return hashlib.sha256(json.dumps([voice, body, tempo, "ts"], sort_keys=True).encode()).hexdigest()[:20]


def take_script(lines):
    """The whole script as one text, and each line's (first spoken character, end) in it."""
    import re
    text, spans = "", []
    for l in lines:
        if not l:
            spans.append(None)
            continue
        if text:
            text += " "
        # start on the first spoken character, after any leading [audio tags]
        lead = re.match(r"(\s*\[[^\]]*\]\s*)*", l).end()
        spans.append((len(text) + lead, len(text) + len(l)))
        text += l
    return text, spans


def take_key(voice, text, model, settings, tempo):
    body = {"text": text, "model_id": model, "voice_settings": settings}
    return hashlib.sha256(json.dumps([voice, body, tempo, "onetake"], sort_keys=True).encode()).hexdigest()[:20]


def _secs(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


def synthesize(spec: dict, cache: Path, silent: bool = False):
    """Returns ([{"path", "secs"} or None per beat], checks)."""
    beats = spec.get("data", {}).get("beats", [])
    key = os.environ.get("ELEVENLABS_API_KEY")
    if silent:
        return [], [{"level": "warn", "msg": "Rendered without voiceover (--silent)"}]
    over = spec.get("data", {}).get("voice") or {}
    voice, model, settings, tempo, tagged = delivery(spec)
    cache.mkdir(parents=True, exist_ok=True)
    lines = [(b.get("vo") or "").strip() for b in beats]
    out, checks = [], []
    # "oneTake": read the whole script in one go and cut it at the beat boundaries, so the voice
    # carries through like a person talking instead of resetting on every line (Dec 2026 trial).
    took = [None] * len(lines)
    if over.get("oneTake") and sum(1 for l in lines if l) > 1:
        try:
            took = _one_take(lines, voice, model, settings, tempo, key, cache)
        except Exception as e:  # fall back to line-by-line rather than fail the render
            checks.append({"level": "warn", "msg": f"One-take voiceover failed ({str(e)[:120]}), read line by line instead"})
        miss = [i + 1 for i, l in enumerate(lines) if l and not took[i]]
        if miss and any(took):
            checks.append({"level": "warn", "msg": f"One-take: beat(s) {miss} read on their own"})
    for i, text in enumerate(lines):
        if not text:
            out.append(None)
            continue
        if took[i]:
            out.append(took[i])
            continue
        body = line_body(lines, i, model, settings, tagged)
        h = line_key(voice, body, tempo)
        path, wpath = cache / f"{h}.mp3", cache / f"{h}.words.json"
        if not path.exists():
            _pull(cache, path.name, wpath.name)
        if not path.exists() and not key:
            # the key is only needed for a line that is not in the saved voice
            checks.append({"level": "error", "msg": f"Voiceover beat {i + 1}: not in the saved voice and no ELEVENLABS_API_KEY. "
                                                    "Add the secret, or render with --silent for a local preview"})
            out.append(None)
            continue
        if not path.exists():
            import requests
            # with timestamps, so the on-screen words can appear as they're said
            r = requests.post(API.format(voice=voice) + "/with-timestamps", params={"output_format": "mp3_44100_128"},
                              headers={"xi-api-key": key},
                              json={k: v for k, v in body.items() if v is not None}, timeout=120)
            if r.status_code != 200:
                checks.append({"level": "error", "msg": f"Voiceover beat {i + 1}: ElevenLabs HTTP {r.status_code} {r.text[:160]}"})
                out.append(None)
                continue
            import base64
            j = r.json()
            raw = path.with_suffix(".raw.mp3")
            raw.write_bytes(base64.b64decode(j["audio_base64"]))
            al = _alignment(j, text)
            ws = _words(al, 0, len(text), text) if al else []
            wpath.write_text(json.dumps(_rebase(ws, tempo)))
            # cut the silence ElevenLabs leaves at each end, so lines run into each other
            trim = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.03"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-af",
                            f"{trim},areverse,{trim},areverse" + (f",atempo={tempo}" if tempo != 1.0 else ""), "-c:a", "libmp3lame", "-b:a", "128k", str(path)], check=True)
            raw.unlink()
            _share(cache, path.name, wpath.name)
        words = json.loads(wpath.read_text()) if wpath.exists() else []
        out.append({"path": path, "secs": round(_secs(path), 3), "words": words})
    if len(out) != len(lines):  # one clip (or None) per beat, always: a mismatch plays lines over the wrong beats
        raise RuntimeError(f"voiceover: {len(out)} clips for {len(lines)} beats")
    return out, checks


def _alignment(j, text):
    """Per-character start times that line up with the text sent, or None."""
    for k in ("alignment", "normalized_alignment"):
        al = j.get(k) or {}
        if len(al.get("characters") or []) == len(text):
            return al["character_start_times_seconds"]
    return None


def _words(starts, lo, hi, text):
    """[[word, start s], ...] for text[lo:hi], skipping [audio tags]."""
    out, cur, t0, tag = [], "", None, False
    for k in range(lo, hi):
        ch = text[k]
        if ch == "[":
            tag = True
        if tag:
            tag = ch != "]"
            continue
        if ch.isspace():
            if cur:
                out.append([cur, t0])
            cur, t0 = "", None
        else:
            if not cur:
                t0 = starts[k]
            cur += ch
    if cur:
        out.append([cur, t0])
    return out


def _rebase(ws, tempo):
    """Times from the first spoken word (the trim cuts the lead-in), at the sped-up tempo."""
    if not ws:
        return []
    t0 = ws[0][1]
    return [[w, round(max(0.0, (t - t0) / tempo), 3)] for w, t in ws]


_TRIM = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.03"


def _one_take(lines, voice, model, settings, tempo, key, cache: Path):
    """Whole script in one request (with timestamps), split into one clip per beat."""
    import base64
    text, spans = take_script(lines)
    body = {"text": text, "model_id": model, "voice_settings": settings}
    h = take_key(voice, text, model, settings, tempo)
    raw, meta = cache / f"{h}.take.mp3", cache / f"{h}.take.json"
    if not _pull(cache, raw.name, meta.name):
        if not key:
            raise RuntimeError("not in the saved voice and no ELEVENLABS_API_KEY")
        import requests
        r = requests.post(API.format(voice=voice) + "/with-timestamps", params={"output_format": "mp3_44100_128"},
                          headers={"xi-api-key": key}, json=body, timeout=180)
        if r.status_code != 200:
            raise RuntimeError(f"ElevenLabs HTTP {r.status_code} {r.text[:120]}")
        j = r.json()
        al = j.get("alignment") or {}
        if len(al.get("characters") or []) != len(text):
            al = j.get("normalized_alignment") or al
        if len(al.get("characters") or []) != len(text):
            raise RuntimeError("timestamps don't line up with the script")
        raw.write_bytes(base64.b64decode(j["audio_base64"]))
        meta.write_text(json.dumps({"s": al["character_start_times_seconds"], "e": al["character_end_times_seconds"]}))
        _share(cache, raw.name, meta.name)
    al = json.loads(meta.read_text())
    return cut_take(raw, al, spans, text, tempo, [cache / f"{h}.b{i}.mp3" for i in range(len(spans))])


def cut_take(raw: Path, al: dict, spans, text, tempo, paths):
    """Cut one recording of the whole script into a clip per beat, at `paths`."""
    total = _secs(raw)
    real = [sp for sp in spans if sp]
    out = []
    for i, sp in enumerate(spans):
        if not sp:
            out.append(None)
            continue
        k = real.index(sp)
        start = 0.0 if k == 0 else max(0.0, al["s"][sp[0]] - 0.04)
        end = total if k == len(real) - 1 else max(start + 0.1, al["s"][real[k + 1][0]] - 0.04)
        if not (0 <= start < end <= total + 0.05):
            out.append(None)  # cut out of range: read this beat on its own
            continue
        path = paths[i]
        if not path.exists():
            # trim the silence at each end; a very short or quiet cut can trim to nothing, so then keep it whole
            # The cut is made inside the filter chain, before the speed-up. As output options, -ss/-to are
            # applied after atempo has squeezed the timeline, so with tempo 1.15 every beat after the first
            # started 15% late (into the next line) and the last one came out nearly empty (found 19 Dec 2026).
            cut = f"atrim={start:.3f}:{end:.3f},asetpts=PTS-STARTPTS"
            for af in (f"{cut},{_TRIM},areverse,{_TRIM},areverse", cut):
                af += f",atempo={tempo}" if tempo != 1.0 else ""
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw),
                                "-af", af, "-c:a", "libmp3lame", "-b:a", "128k", str(path)], check=True)
                if path.exists() and path.stat().st_size > 2000:
                    break
            else:
                path.unlink(missing_ok=True)
                out.append(None)  # this beat is read on its own instead
                continue
        out.append({"path": path, "secs": round(_secs(path), 3), "words": _rebase(_words(al["s"], sp[0], sp[1], text), tempo)})
    return out
