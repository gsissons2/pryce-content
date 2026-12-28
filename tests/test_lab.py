"""Content Lab v2 (docs/LAB.md, Graham 28 Dec 2026): lab.json built from the repo, and the actions the app can ask for.
No network: GitHub calls go through fakes."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT))

import lab_data  # noqa: E402
from publish import lab_actions  # noqa: E402

NOW = datetime(2026, 12, 28, 9, 0, tzinfo=timezone.utc)


def z(d: datetime) -> str:
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def spec(sid, **kw):
    s = {"id": sid, "format": "scene-video", "funnel": "top", "data": {"scene": "kinetic", "beats": [{"text": f"Hook of {sid}"}]},
         "captions": {"instagram": "Save this."}, "schedule": {}, "published": {}}
    s.update(kw)
    return s


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "queue" / "lanes" / "motels").mkdir(parents=True)
    (tmp_path / "data").mkdir()
    (tmp_path / "config").mkdir()
    specs = {
        "queue/a-scheduled.json": spec("a-scheduled", schedule={"instagram": "2026-12-30T07:30:00+11:00"}),
        "queue/b-posted.json": spec("b-posted", schedule={"instagram": "2026-12-27T07:30:00+11:00"},
                                    published={"instagram": {"id": "1", "url": "https://www.instagram.com/p/X/", "at": "2026-12-26T20:30:00Z"}}),
        "queue/c-draft.json": spec("c-draft", schedule={"tiktok": "2026-12-27T12:50:00+11:00"},
                                   published={"tiktok": {"id": "z1", "url": None, "at": z(NOW - timedelta(days=1)),
                                                         "platform_id": "v_inbox_url~v2.1"}}),
        "queue/d-handposted.json": spec("d-handposted", schedule={"tiktok": "2026-12-27T12:50:00+11:00"},
                                        published={"tiktok": {"id": "z2", "url": None, "at": z(NOW - timedelta(days=2)),
                                                              "platform_id": "v_inbox_url~v2.2", "handPosted": z(NOW)}}),
        "queue/e-failed.json": spec("e-failed", schedule={"linkedin": "2026-12-28T12:00:00+11:00", "youtube": "2026-12-28T12:00:00+11:00"},
                                    failed={"linkedin": {"at": z(NOW - timedelta(hours=2)), "error": "HTTP 401", "gave_up": True,
                                                         "history": [{"at": "x", "error": "HTTP 401"}] * 3},
                                            "youtube": {"at": z(NOW - timedelta(hours=1)), "error": "timeout",
                                                        "history": [{"at": "x", "error": "timeout"}]}}),
        "queue/f-old-draft.json": spec("f-old-draft", schedule={"tiktok": "2026-12-01T12:50:00+11:00"},
                                       published={"tiktok": {"id": "z3", "url": None, "at": "2026-12-01T01:50:00Z",
                                                             "platform_id": "p_inbox_url~v2.3"}}),
        "queue/lanes/motels/g-lane.json": spec("g-lane", account="motels", funnel="top",
                                               data={"beats": [{"text": "Booking.com kept $60 of this $400 weekend."}]},
                                               schedule={"instagram": "2026-12-31T07:30:00+11:00"}),
    }
    for rel, s in specs.items():
        (tmp_path / rel).write_text(json.dumps(s, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    bank = {"_about": "test", "pillars": {"judge": "Judge it", "myths": "Myths"},
            "ideas": [{"id": "idea-001", "title": "Old idea", "funnel": "top", "pillar": "judge", "bigQuestion": "Q?",
                       "hooks": ["a", "b", "c"], "status": "new", "specs": []},
                      {"id": "idea-002", "title": "A breakout", "funnel": None, "pillar": None, "bigQuestion": "", "hooks": [],
                       "source": {"kind": "breakout", "url": "https://www.instagram.com/reel/AAA/"}, "status": "breakout", "specs": []},
                      {"id": "idea-003", "title": "Used", "funnel": "top", "pillar": "judge", "status": "scheduled", "specs": ["x"]}]}
    (tmp_path / "data" / "ideas.json").write_text(json.dumps(bank, indent=1) + "\n")
    (tmp_path / "data" / "breakouts.json").write_text(json.dumps({"rows": [{"account": "x", "url": "https://www.instagram.com/reel/AAA/", "ratio": 4, "firstSeen": "2026-12-27T00:00Z"}]}))
    (tmp_path / "data" / "swipe-state.json").write_text(json.dumps({"active": {"x": {"lastScan": "2026-12-28T08:00:00+00:00"}}, "candidates": ["y"]}))
    (tmp_path / "data" / "goal-progress.json").write_text(json.dumps({
        "days": [{"date": "2026-12-28", "total": 42, "views": {"instagram": 42}}],
        "posts": {"b-posted/instagram": {"views": 42, "read": "2026-12-28"}}}))
    (tmp_path / "config" / "goal.json").write_text(json.dumps({"target": 1000000, "start": "2026-12-20T00:00:00+11:00", "end": "2027-02-01T00:00:00+11:00"}))
    (tmp_path / "config" / "swipe.json").write_text(json.dumps({"accounts": ["wix"], "broadAccounts": ["garyvee"], "block": ["spam"]}, indent=2) + "\n")
    return tmp_path


def states(lab):
    return {p["id"]: {k: v["state"] for k, v in p["platforms"].items()} for p in lab["posts"]}


# ---------------------------------------------------------------- lab_data

def test_platform_states(repo):
    lab = lab_data.build(repo, now=NOW)
    st = states(lab)
    assert st["a-scheduled"] == {"instagram": "scheduled"}
    assert st["b-posted"] == {"instagram": "posted"}
    assert st["c-draft"] == {"tiktok": "draft"}
    assert st["d-handposted"] == {"tiktok": "posted"}
    assert st["e-failed"] == {"linkedin": "gave-up", "youtube": "failed"}
    post = next(p for p in lab["posts"] if p["id"] == "b-posted")
    assert post["platforms"]["instagram"]["views"] == 42 and post["platforms"]["instagram"]["url"].startswith("https://")
    assert next(p for p in lab["posts"] if p["id"] == "a-scheduled")["platforms"]["instagram"]["views"] is None
    assert post["hook"] == "Hook of b-posted" and post["family"] == "scene-video:kinetic" and post["account"] == "main"


def test_needs_you_lists_recent_drafts_newest_first_then_failures(repo):
    lab = lab_data.build(repo, now=NOW)
    ny = lab["needsYou"]
    assert [(n["kind"], n["id"]) for n in ny] == [("tiktok-draft", "c-draft"), ("failed", "e-failed"), ("gave-up", "e-failed")]
    assert ny[0]["action"] == "mark_tiktok_posted"


def test_needs_you_includes_held_batches_and_github_is_optional(repo):
    lab = lab_data.build(repo, now=NOW)
    assert lab["running"]["batches"] is None and lab["running"]["workflows"] is None

    def get(url, headers):
        if url.endswith("pulls?state=open&per_page=50"):
            return [{"number": 140, "title": "Week 1", "html_url": "https://github.com/x/pull/140", "head": {"ref": "week/1", "sha": "s"},
                     "labels": [{"name": "on-hold"}]},
                    {"number": 141, "title": "Code", "head": {"ref": "fix/x", "sha": "t"}, "labels": []}]
        if "/files" in url:
            return [{"filename": "queue/a.json", "status": "added"}, {"filename": "docs/x.md", "status": "added"}]
        if "workflows/" in url:
            raise RuntimeError("HTTP 403")
        return {}
    lab = lab_data.build(repo, now=NOW, github=lab_data.GitHubReader("t", "o/r", get=get))
    assert lab["running"]["batches"] == [{"pr": 140, "title": "Week 1", "url": "https://github.com/x/pull/140", "state": "on-hold",
                                          "posts": 1, "autoApproveAt": None}]
    assert lab["running"]["workflows"] is None
    assert lab["needsYou"][-1]["kind"] == "held-batch" and lab["needsYou"][-1]["action"] == "approve_batch"


def test_lab_json_has_the_contract_keys(repo):
    lab = lab_data.build(repo, now=NOW)
    assert {"built", "today", "needsYou", "running", "posts", "ideas", "pillars", "breakouts", "results", "goal"} <= set(lab)
    assert lab["pillars"] == {"judge": "Judge it", "myths": "Myths"}
    assert lab["goal"] == {"target": 1000000, "start": "2026-12-20T00:00:00+11:00", "by": "2027-02-01", "total": 42, "asOf": "2026-12-28"}
    assert lab["results"]["topPosts"][0]["id"] == "b-posted" and lab["results"]["byFunnel"]["top"] == {"posts": 1, "views": 42}
    assert lab["running"]["scan"]["active"] == 1 and lab["running"]["scan"]["candidates"] == 1
    assert all("score" in i for i in lab["ideas"])
    lane = next(p for p in lab["posts"] if p["id"] == "g-lane")
    assert lane["account"] == "motels" and any("money sum" in w for w in lane["funnelWarnings"])


def test_cli_writes_the_file(repo, tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    out = tmp_path / "out" / "lab.json"
    assert lab_data.main(["--out", str(out)]) == 0
    assert json.loads(out.read_text())["posts"]


# ---------------------------------------------------------------- actions

class FakeGitHub:
    def __init__(self, pr=None, status=None):
        self.calls = []
        self.pr = pr if pr is not None else {"state": "open", "head": {"ref": "week/2027-01-04"}}
        self.status = status or {}

    def call(self, method, path, body=None):
        self.calls.append((method, path, body))
        if method == "GET" and path.startswith("pulls/"):
            return (self.pr and 200 or 404), self.pr
        return self.status.get((method, path.split("/")[-1]), 204), None


def run(repo, action, payload, gh=None, by="Graham"):
    return lab_actions.apply(action, payload, by, lab_actions.Repo(repo), gh)


def bank(repo):
    return json.loads((repo / "data" / "ideas.json").read_text())


def idea(repo, iid):
    return next(i for i in bank(repo)["ideas"] if i["id"] == iid)


def test_add_idea(repo):
    msg = run(repo, "add_idea", {"title": "Guess the price", "funnel": "top", "pillar": "judge", "bigQuestion": "What?", "hooks": ["one"]})
    assert "idea-004" in msg
    i = idea(repo, "idea-004")
    assert i["status"] == "new" and i["source"] == {"kind": "graham", "by": "Graham"} and i["hooks"] == ["one"]
    with pytest.raises(lab_actions.Refused, match="pillar"):
        run(repo, "add_idea", {"title": "X", "funnel": "top", "pillar": "nope"})
    with pytest.raises(lab_actions.Refused, match="funnel"):
        run(repo, "add_idea", {"title": "X", "funnel": "sideways", "pillar": "judge"})


def test_scratch_idea(repo):
    run(repo, "scratch_idea", {"id": "idea-001", "reason": "stale"})
    assert idea(repo, "idea-001")["status"] == "dropped" and idea(repo, "idea-001")["dropped"]["reason"] == "stale"
    with pytest.raises(lab_actions.Refused, match="no idea"):
        run(repo, "scratch_idea", {"id": "idea-999"})
    with pytest.raises(lab_actions.Refused, match="scheduled"):
        run(repo, "scratch_idea", {"id": "idea-003"})


def test_promote_and_dismiss_breakout(repo):
    run(repo, "promote_breakout", {"id": "idea-002", "pillar": "myths"})
    i = idea(repo, "idea-002")
    assert (i["status"], i["funnel"], i["pillar"]) == ("new", "top", "myths")
    with pytest.raises(lab_actions.Refused, match="not a breakout"):
        run(repo, "dismiss_breakout", {"id": "idea-002"})
    with pytest.raises(lab_actions.Refused, match="not a breakout"):
        run(repo, "promote_breakout", {"id": "idea-001"})


def test_dismiss_breakout(repo):
    run(repo, "dismiss_breakout", {"id": "idea-002"})
    assert idea(repo, "idea-002")["status"] == "dropped"


def test_pin_idea(repo):
    run(repo, "pin_idea", {"id": "idea-001"})
    assert idea(repo, "idea-001")["pinned"] is True
    with pytest.raises(lab_actions.Refused):
        run(repo, "pin_idea", {"id": "idea-002"})


def test_add_find_dispatches_the_link_reader_and_adds_a_breakout(repo):
    gh = FakeGitHub()
    run(repo, "add_find", {"url": "https://www.tiktok.com/@a/video/123", "note": "look at the pace"}, gh)
    method, path, body = gh.calls[0]
    assert (method, path) == ("POST", "actions/workflows/link.yml/dispatches")
    assert body["inputs"]["url"] == "https://www.tiktok.com/@a/video/123" and body["inputs"]["note"] == "look at the pace"
    i = idea(repo, "idea-004")
    assert i["status"] == "breakout" and i["source"]["kind"] == "find"


@pytest.mark.parametrize("url", ["http://www.instagram.com/reel/x/", "https://evil.com/instagram.com/x",
                                 "https://instagram.com.evil.com/x", "https://www.instagram.com/", "javascript:alert(1)",
                                 "https://user@www.instagram.com/reel/x/"])
def test_add_find_rejects_other_links(repo, url):
    gh = FakeGitHub()
    with pytest.raises(lab_actions.Refused):
        run(repo, "add_find", {"url": url, "note": ""}, gh)
    assert gh.calls == [] and len(bank(repo)["ideas"]) == 3


def test_block_and_add_creator(repo):
    run(repo, "block_creator", {"handle": "@Some.One"})
    cfg = json.loads((repo / "config" / "swipe.json").read_text())
    assert "some.one" in cfg["block"]
    run(repo, "add_creator", {"handle": "spam", "niche": "broad"})
    cfg = json.loads((repo / "config" / "swipe.json").read_text())
    assert "spam" in cfg["broadAccounts"] and "spam" not in cfg["block"]
    with pytest.raises(lab_actions.Refused, match="handle"):
        run(repo, "block_creator", {"handle": "bad handle!"})
    with pytest.raises(lab_actions.Refused, match="already"):
        run(repo, "add_creator", {"handle": "wix", "niche": "web"})


def test_mark_tiktok_posted_only_adds_hand_posted(repo):
    path = repo / "queue" / "c-draft.json"
    before = json.loads(path.read_text())
    run(repo, "mark_tiktok_posted", {"id": "c-draft"})
    after = json.loads(path.read_text())
    assert after["published"]["tiktok"]["handPosted"] and after["published"]["tiktok"]["handPostedBy"] == "Graham"
    for k in ("data", "schedule", "captions"):
        assert after[k] == before[k]
    assert states(lab_data.build(repo, now=NOW))["c-draft"] == {"tiktok": "posted"}
    with pytest.raises(lab_actions.Refused, match="already"):
        run(repo, "mark_tiktok_posted", {"id": "c-draft"})
    with pytest.raises(lab_actions.Refused, match="no TikTok draft"):
        run(repo, "mark_tiktok_posted", {"id": "a-scheduled"})
    with pytest.raises(lab_actions.Refused):
        run(repo, "mark_tiktok_posted", {"id": "../../etc/passwd"})


def test_hold_and_approve_batch(repo):
    gh = FakeGitHub()
    run(repo, "hold_batch", {"pr": 140}, gh)
    assert ("POST", "issues/140/labels", {"labels": ["on-hold"]}) in gh.calls
    gh = FakeGitHub()
    run(repo, "approve_batch", {"pr": "140"}, gh)
    assert ("DELETE", "issues/140/labels/on-hold", None) in gh.calls
    with pytest.raises(lab_actions.Refused, match="isn't a batch"):
        run(repo, "hold_batch", {"pr": 141}, FakeGitHub(pr={"state": "open", "head": {"ref": "fix/x"}}))
    with pytest.raises(lab_actions.Refused, match="number"):
        run(repo, "hold_batch", {"pr": "abc"}, FakeGitHub())


def test_unknown_action_and_bad_payload_and_cli_exit_codes(repo, monkeypatch, capsys):
    with pytest.raises(lab_actions.Refused, match="unknown action"):
        run(repo, "delete_everything", {})
    with pytest.raises(lab_actions.Refused, match="JSON"):
        run(repo, "add_idea", "{nope")
    with pytest.raises(lab_actions.Refused, match="by"):
        run(repo, "pin_idea", {"id": "idea-001"}, by="$(rm -rf /)")
    assert lab_actions.main(["--action", "nope", "--by", "Graham"]) == 2
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)   # GitHub actions fail cleanly before touching any file
    assert lab_actions.main(["--action", "hold_batch", "--payload", '{"pr": 1}', "--by", "Graham"]) == 1
    out = capsys.readouterr().out.strip().splitlines()
    assert out[-1].startswith("Failed:") and len(out) == 2


def test_carousel_has_no_tiktok_slot_unless_already_sent():
    from datetime import datetime, timezone
    import lab_data
    now = datetime(2026, 12, 28, tzinfo=timezone.utc)
    spec = {"id": "c1", "format": "list-carousel", "funnel": "top",
            "schedule": {"instagram": "2026-12-29T19:00:00+11:00", "tiktok": "2026-12-29T19:00:00+11:00"}}
    post = lab_data.build_posts([spec], now, {}, None)[0]
    assert "tiktok" not in post["platforms"] and "instagram" in post["platforms"]


def test_promote_breakout_takes_the_angle(tmp_path):
    import json as _j
    bank = {"pillars": {"build": "x"}, "ideas": [{"id": "idea-001", "title": "raw", "status": "breakout",
                                                    "source": {"kind": "breakout", "url": "https://www.instagram.com/reel/x/"}}]}
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "ideas.json").write_text(_j.dumps(bank))
    repo = lab_actions.Repo(tmp_path)
    lab_actions.promote_breakout(repo, {"id": "idea-001", "title": "Angled", "pillar": "build",
                                        "bigQuestion": "Why?", "hooks": ["a", "b"], "why": "shape"}, "Daily angling")
    idea = _j.loads((tmp_path / "data" / "ideas.json").read_text())["ideas"][0]
    assert idea["status"] == "new" and idea["hooks"] == ["a", "b"] and idea["bigQuestion"] == "Why?"


def test_public_tiktok_without_url_is_not_a_draft():
    import lab_data
    assert not lab_data.is_tiktok_draft({"platform_id": "v_pub_url~v2.123", "url": None})
    assert lab_data.is_tiktok_draft({"platform_id": "v_inbox_url~abc", "url": None})
    assert lab_data.is_tiktok_draft({"draft": True})
