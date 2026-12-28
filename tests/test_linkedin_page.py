"""LinkedIn posts only as the Pryce Digital company page (config/linkedin.json)."""
import json
from pathlib import Path

from publish import captions, linkedin

ROOT = Path(__file__).resolve().parent.parent


def test_org_defaults_to_the_pryce_page(monkeypatch):
    monkeypatch.delenv("LINKEDIN_ORG_URN", raising=False)
    assert linkedin.org_urn() == "urn:li:organization:114324384"


def test_env_overrides_and_bare_ids_become_urns(monkeypatch):
    monkeypatch.setenv("LINKEDIN_ORG_URN", "999")
    assert linkedin.org_urn() == "urn:li:organization:999"


def test_expiry_comes_from_config_when_env_is_empty(monkeypatch):
    monkeypatch.delenv("LINKEDIN_TOKEN_EXPIRES", raising=False)
    monkeypatch.setattr(linkedin, "config", lambda: {"token_expires": "2027-02-20"})
    assert str(linkedin.token_expires_at()) == "2027-02-20"


def test_queued_linkedin_posts_are_carousels_with_their_own_caption():
    found = 0
    for f in sorted((ROOT / "queue").glob("*.json")):
        s = json.loads(f.read_text())
        if "linkedin" not in s.get("schedule", {}):
            continue
        found += 1
        assert s["format"].endswith("carousel"), f.name
        # 12:00 Melbourne, or a one-off on the hour or half hour (28 Dec: a missed post re-slotted to that evening)
        assert s["schedule"]["linkedin"][13:] in (":00:00+11:00", ":30:00+11:00"), f.name
        text = s["captions"]["linkedin"]
        assert "Comment " not in text, f"{f.name}: LinkedIn has no comment-keyword replies"
        assert not captions.linkedin_commentary(s)[1], f.name
    assert found >= 19
