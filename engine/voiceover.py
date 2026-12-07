"""Voiceover for story-video specs, from ElevenLabs.

Each beat's `vo` line becomes one audio clip. Clips are cached by text + voice + settings, so
re-rendering an unchanged spec costs nothing. Neighbouring lines are sent as context
(previous_text / next_text) so the delivery flows like one read, not a list of sentences.

Settings (env): ELEVENLABS_API_KEY (secret), ELEVENLABS_VOICE_ID (optional, default below),
ELEVENLABS_MODEL (optional). A spec's data.voice overrides the voice and delivery for that video.
"""
import hashlib, json, os, subprocess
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
    if not key:
        return [], [{"level": "error", "msg": "No ELEVENLABS_API_KEY, so no voiceover. Add the secret, or render with --silent for a local preview"}]
    import requests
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
    cache.mkdir(parents=True, exist_ok=True)
    lines = [(b.get("vo") or "").strip() for b in beats]
    out, checks = [], []
    for i, text in enumerate(lines):
        if not text:
            out.append(None)
            continue
        body = {"text": text, "model_id": model, "voice_settings": settings,
                "previous_text": None if tagged else " ".join(l for l in lines[:i] if l)[-600:] or None,
                "next_text": None if tagged else " ".join(l for l in lines[i + 1:] if l)[:600] or None}
        h = hashlib.sha256(json.dumps([voice, body, tempo], sort_keys=True).encode()).hexdigest()[:20]
        path = cache / f"{h}.mp3"
        if not path.exists():
            r = requests.post(API.format(voice=voice), params={"output_format": "mp3_44100_128"},
                              headers={"xi-api-key": key, "accept": "audio/mpeg"},
                              json={k: v for k, v in body.items() if v is not None}, timeout=120)
            if r.status_code != 200:
                checks.append({"level": "error", "msg": f"Voiceover beat {i + 1}: ElevenLabs HTTP {r.status_code} {r.text[:160]}"})
                out.append(None)
                continue
            raw = path.with_suffix(".raw.mp3")
            raw.write_bytes(r.content)
            # cut the silence ElevenLabs leaves at each end, so lines run into each other
            trim = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.03"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-af",
                            f"{trim},areverse,{trim},areverse" + (f",atempo={tempo}" if tempo != 1.0 else ""), "-c:a", "libmp3lame", "-b:a", "128k", str(path)], check=True)
            raw.unlink()
        out.append({"path": path, "secs": round(_secs(path), 3)})
    return out, checks
