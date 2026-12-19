"""The voiceover must return exactly one clip (or None) per beat, in beat order.

13 Dec 2026: a bad merge appended every clip twice, so beat 2 played beat 1's line again and the
last two beats both played beat 2's. The Pennycress video went out like that."""
import base64
import subprocess
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "engine"))
import voiceover  # noqa: E402


def test_one_clip_per_beat_in_order(tmp_path, monkeypatch):
    said = []

    class Resp:
        status_code = 200

        def __init__(self, text):
            self._t = text

        def json(self):
            n = len(self._t)
            al = {"characters": list(self._t), "character_start_times_seconds": [i * 0.05 for i in range(n)],
                  "character_end_times_seconds": [(i + 1) * 0.05 for i in range(n)]}
            return {"audio_base64": base64.b64encode(b"x" * 4000).decode(), "alignment": al}

    def post(url, json=None, **kw):
        said.append(json["text"])
        return Resp(json["text"])

    def run(cmd, **kw):  # stand-in for ffmpeg: write the output file
        Path(cmd[-1]).write_bytes(b"x" * 4000)
        return types.SimpleNamespace(stdout="1.0", returncode=0)

    monkeypatch.setitem(sys.modules, "requests", types.SimpleNamespace(post=post))
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(voiceover, "_secs", lambda p: 1.0)
    monkeypatch.setenv("ELEVENLABS_API_KEY", "test")
    spec = {"data": {"beats": [{"vo": "Line one."}, {"vo": ""}, {"vo": "Line three."}, {"vo": "Line four."}]}}
    out, checks = voiceover.synthesize(spec, tmp_path / "cache")
    assert len(out) == 4
    assert out[1] is None
    paths = [o["path"] for o in out if o]
    assert len(set(paths)) == 3, "each spoken beat gets its own clip"
    assert said == ["Line one.", "Line three.", "Line four."]


def _fake_audio(monkeypatch):
    def run(cmd, **kw):  # stand-in for ffmpeg: write the output file
        Path(cmd[-1]).write_bytes(b"x" * 4000)
        return types.SimpleNamespace(stdout="1.0", returncode=0)

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(voiceover, "_secs", lambda p: 10.0)


def test_saved_voice_needs_no_key_and_no_api_call(tmp_path, monkeypatch):
    """19 Dec 2026: takes made ahead of time are filed in the saved voice; a render must use them
    without calling ElevenLabs, with or without a key."""
    import prevoice

    def post(*a, **kw):
        raise AssertionError("the API was called for a line that is in the saved voice")

    monkeypatch.setitem(sys.modules, "requests", types.SimpleNamespace(post=post))
    _fake_audio(monkeypatch)
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    monkeypatch.delenv("ELEVENLABS_VOICE_ID", raising=False)
    shared = tmp_path / "voice"
    monkeypatch.setenv("VO_SHARED", str(shared))
    take = tmp_path / "take.mp3"
    take.write_bytes(b"x" * 4000)
    beats = [{"vo": "[dry] Line one here."}, {"vo": ""}, {"vo": "[warm] Line three."}]
    starts = [0, 0.1, 0.5, 0.9, 3.0, 3.1, 3.6]
    for voice in ({"oneTake": True}, None):  # kept whole, or cut into a clip per line
        spec = {"format": "scene-video", "data": {"beats": beats, "voice": voice}}
        assert prevoice.add(spec, take, starts, shared).startswith("saved")
        out, checks = voiceover.synthesize(spec, tmp_path / f"cache-{bool(voice)}")
        assert not [c for c in checks if c["level"] == "error"], checks
        assert [bool(o) for o in out] == [True, False, True]
        assert [w for w, _ in out[0]["words"]] == ["Line", "one", "here."]
        assert out[2]["words"][0] == ["Line", 0.0]
        assert prevoice.add(spec, take, starts, shared) == "already saved"


def test_new_clip_is_shared_and_missing_key_is_an_error(tmp_path, monkeypatch):
    calls = []

    class Resp:
        status_code = 200

        def __init__(self, text):
            self._t = text

        def json(self):
            n = len(self._t)
            return {"audio_base64": base64.b64encode(b"x" * 4000).decode(),
                    "alignment": {"characters": list(self._t), "character_start_times_seconds": [i * 0.05 for i in range(n)],
                                  "character_end_times_seconds": [(i + 1) * 0.05 for i in range(n)]}}

    def post(url, json=None, **kw):
        calls.append(json["text"])
        return Resp(json["text"])

    monkeypatch.setitem(sys.modules, "requests", types.SimpleNamespace(post=post))
    _fake_audio(monkeypatch)
    monkeypatch.setenv("VO_SHARED", str(tmp_path / "voice"))
    spec = {"data": {"beats": [{"vo": "Line one."}]}}
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    out, checks = voiceover.synthesize(spec, tmp_path / "a")
    assert out == [None] and checks[0]["level"] == "error" and not calls
    monkeypatch.setenv("ELEVENLABS_API_KEY", "test")
    voiceover.synthesize(spec, tmp_path / "a")      # one branch pays for the line...
    voiceover.synthesize(spec, tmp_path / "b")      # ...and another branch's run finds it saved
    assert calls == ["Line one."]


def test_one_take_cuts_land_on_their_own_lines(tmp_path):
    """19 Dec 2026: with the 1.15x speed-up, every cut after the first started 15% late and the last
    line (the call to action) came out almost empty. Real ffmpeg: three 3 s tones, cut at 3 s and 6 s."""
    import shutil
    import pytest
    if not shutil.which("ffmpeg"):
        pytest.skip("needs ffmpeg")
    take = tmp_path / "take.mp3"
    tones = [f"sine=frequency={f}:duration=3" for f in (300, 500, 700)]
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for t in tones:
        cmd += ["-f", "lavfi", "-i", t]
    subprocess.run(cmd + ["-filter_complex", "[0][1][2]concat=n=3:v=0:a=1", str(take)], check=True)
    text = "aaa bbb ccc"
    al = {"s": [0, 0, 0, 3, 3, 3, 3, 6, 6, 6, 6], "e": []}
    spans = [(0, 3), (4, 7), (8, 11)]
    cuts = voiceover.cut_take(take, al, spans, text, 1.15, [tmp_path / f"{i}.mp3" for i in range(3)])
    assert all(cuts)
    for c in cuts:
        assert abs(c["secs"] - 3 / 1.15) < 0.2, [x["secs"] for x in cuts]
