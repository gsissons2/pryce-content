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
