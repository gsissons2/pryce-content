"""Caption-only spec changes are checked as text, not rendered again (publish/preview.py)."""
import json
import subprocess
from pathlib import Path

from publish import preview

ROOT = Path(__file__).resolve().parent.parent


def _spec():
    p = next(q for q in sorted((ROOT / "queue").glob("*.json")) if "captions" in json.loads(q.read_text()))
    return p, json.loads(p.read_text())


def _fake_show(old_text):
    def run(cmd, **kw):
        return subprocess.CompletedProcess(cmd, 0, stdout=old_text, stderr="")
    return run


def test_caption_change_is_text_only(monkeypatch):
    path, spec = _spec()
    old = json.loads(json.dumps(spec))
    old["captions"] = {k: "something else" for k in old["captions"]}
    old["experiment"] = {"caption": "medium"}
    monkeypatch.setattr(preview.subprocess, "run", _fake_show(json.dumps(old)))
    assert preview.text_only(path, "origin/main")


def test_other_change_is_rendered(monkeypatch):
    path, spec = _spec()
    old = json.loads(json.dumps(spec))
    old["data"] = {**old.get("data", {}), "hook": "A different hook"}
    monkeypatch.setattr(preview.subprocess, "run", _fake_show(json.dumps(old)))
    assert not preview.text_only(path, "origin/main")


def test_no_base_renders(monkeypatch):
    path, _ = _spec()
    assert not preview.text_only(path, None)


def test_new_file_renders(monkeypatch):
    path, _ = _spec()
    def boom(cmd, **kw):
        raise subprocess.CalledProcessError(128, cmd)
    monkeypatch.setattr(preview.subprocess, "run", boom)
    assert not preview.text_only(path, "origin/main")


def test_text_section_runs_checks():
    path, _ = _spec()
    md, failed = preview.text_section(path)
    assert "caption change only" in md and "Pre-post check" in md
