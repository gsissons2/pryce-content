"""Out of ElevenLabs credits: the publisher posts without a voice, previews still fail."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
import voiceover  # noqa: E402


class _Resp:
    status_code = 401
    text = '{"detail":{"code":"quota_exceeded","message":"This request exceeds your quota"}}'


def _spec():
    return {"data": {"beats": [{"vo": "One."}, {"vo": "Two."}]}}


def _patch(monkeypatch):
    import requests
    monkeypatch.setenv("ELEVENLABS_API_KEY", "x")
    monkeypatch.setattr(requests, "post", lambda *a, **k: _Resp())


def test_quota_error_without_fallback(monkeypatch, tmp_path):
    _patch(monkeypatch)
    monkeypatch.delenv("VOICE_QUOTA_FALLBACK", raising=False)
    out, checks = voiceover.synthesize(_spec(), tmp_path)
    assert any(c["level"] == "error" for c in checks)


def test_quota_falls_back_to_silent(monkeypatch, tmp_path):
    _patch(monkeypatch)
    monkeypatch.setenv("VOICE_QUOTA_FALLBACK", "silent")
    out, checks = voiceover.synthesize(_spec(), tmp_path)
    assert out == []
    assert [c["level"] for c in checks] == ["warn"]
