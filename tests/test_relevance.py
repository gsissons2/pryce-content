"""Breakout relevance (engine/relevance.py, config/relevance.json): score, English check, series, triage."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT))

import ideas  # noqa: E402
import relevance  # noqa: E402
from publish import swipe  # noqa: E402

CFG = relevance.load_config()
T = CFG["threshold"]


def rel(hook, account="someone", niche="broad", ratio=5.0):
    return relevance.score({"hook": hook, "account": account, "niche": niche, "ratio": ratio}, CFG)[0]


def test_useful_formats_and_topics_pass():
    for hook, acct, niche in [
        ("Playing safe with colours? Try adding one bold accent. Watch the whole design transform.", "uxui_shrut", "web"),
        ("Here's what most people don't realize about AI search. Before it recommends your business, it looks at Google", "neilpatel", "broad"),
        ("Guest loyalty is a long game, and this hostel is getting a head start.", "cloudbeds", "broad"),
        ("Before and after: we redesigned a motel website in 10 minutes", "newstudio", "web"),
        ("Top 5 website mistakes small business owners make", "newstudio", "broad"),
    ]:
        assert rel(hook, acct, niche) >= T, hook


def test_off_topic_motivation_celebrity_finance_fitness_fail():
    for hook, acct in [
        ("We are all human. Who you admire and want to be has shortcomings and pain too", "garyvee"),
        ("Imagine if we raised little girls to get as excited about creating a life they LOVE", "marieforleo"),
        ("If you want to do something exceptional, you have to be okay with being misunderstood.", "leilahormozi"),
        ("Can't wait to watch Avengers Doomsday with the boys", "mrbeast"),
        ("If you have accumulated money there are ways to take on debt", "someone"),
        ("Tomorrow is my first Hyrox race competing in Women's Doubles", "someone"),
        ("Who got their maletas ready? 🧳 #newyear #latino #latina", "someone"),
    ]:
        assert rel(hook, acct) < T, hook


def test_on_topic_words_beat_a_noisy_account_only_partly():
    # an account nudge is a nudge: the same caption scores lower from a motivational feed
    hook = "Your website is losing bookings: 3 things to fix tonight"
    assert rel(hook, "garyvee") < rel(hook, "neilpatel")


def test_english_check():
    assert relevance.english("Try adding one bold accent and watch the design transform", CFG)[0]
    assert not relevance.english("Neste Natal, não se deixe de fora da sua própria lista. Você também merece esse cuidado!", CFG)[0]
    assert not relevance.english("Às vezes, tudo o que a gente precisa é de um tempinho para sair do automático", CFG)[0]
    assert not relevance.english("这是一个非常好的网站设计", CFG)[0]
    assert relevance.english("", CFG)[0] and relevance.english("Rolex waitlist", CFG)[0]  # nothing to judge
    assert rel("Às vezes, tudo o que a gente precisa é de um website para o seu negócio", niche="web") < T


def test_bait_and_giveaway_penalties():
    bait = rel('Comment "AI" to register for my free AI Freedom Workshop on Jan 16.')
    real = rel("AI tools that write your website copy, tested on a motel site")
    assert bait < T <= real
    assert rel("My biggest giveaway ever? I bought 100 cars and I'm giving them to you for free") < T
    # a comment ask on a post with real substance loses less than one with none
    assert rel('Comment "SITE" and I\'ll send the website checklist') > rel('Comment "OS" and I\'ll send you the repo.')


def test_high_multiple_is_a_moderate_boost():
    hook = "Struggle to make geometric logos? Try this."
    assert 0 < rel(hook, ratio=1000) - rel(hook, ratio=3) <= CFG["multiple"]["cap"]
    assert rel("Nice people need you to like them.", "leilahormozi", ratio=10000) < T


def test_series_grouped_best_kept_rest_hidden():
    rows = [{"account": "garyvee", "hook": f"Welcome to Episode {n} of Slide & Reply, the show where you slide into my DMs",
             "ratio": r, "url": f"u{n}"} for n, r in ((4, 99.0), (5, 65.0), (6, 30.0))]
    rows += [{"account": "danmartell", "hook": 'Comment "AI" to register for my free AI Freedom Workshop on Jan 16.', "ratio": 9.0, "url": "d1"},
             {"account": "danmartell", "hook": 'Comment "AI" to register for my FREE AI Freedom Workshop on Jan 16', "ratio": 4.0, "url": "d2"},
             {"account": "other", "hook": "Welcome to Episode 4 of Slide & Reply, the show where you slide into my DMs", "ratio": 3.0, "url": "o1"},
             {"account": "garyvee", "hook": "", "ratio": 3.0, "url": "e1"}, {"account": "garyvee", "hook": "", "ratio": 3.0, "url": "e2"}]
    relevance.annotate(rows, CFG)
    by = {r["url"]: r for r in rows}
    assert by["u4"]["series"] is None and by["u4"]["seriesSize"] == 3
    assert by["u5"]["series"] == by["u6"]["series"] and by["u5"]["series"].startswith("garyvee:")
    assert by["d1"]["series"] is None and by["d2"]["series"]
    assert by["o1"]["series"] is None  # another account's caption is never the same series
    assert by["e1"]["series"] is None and by["e2"]["series"] is None  # empty captions aren't a series
    assert all(r["url"] not in ("u5", "u6", "d2") for r in relevance.visible(rows, CFG))


def test_breakouts_only_relevant_rows_become_ideas():
    bank = {"pillars": {}, "ideas": []}
    rows = [{"account": "uxui_shrut", "niche": "web", "url": "https://i/1", "ratio": 40.0,
             "hook": "Playing safe with colours? Try adding one bold accent. Watch the whole design transform."},
            {"account": "garyvee", "niche": "broad", "url": "https://i/2", "ratio": 200.0, "hook": "And I want this to be your mantra too"}]
    added = ideas.from_breakouts(bank, rows, "2026-12-28")
    assert [i["source"]["url"] for i in added] == ["https://i/1"]
    assert added[0]["source"]["relevance"] >= T and added[0]["status"] == "breakout"


def test_triage_drops_noise_and_repeats_but_leaves_angled_ideas():
    def idea(n, title, account, status="breakout", **kw):
        return {"id": f"idea-{n:03d}", "title": title, "status": status, "specs": [], "funnel": None, "pillar": None,
                "bigQuestion": "", "hooks": [], "source": {"kind": "breakout", "account": account, "ratio": 10.0, "niche": "broad"}, **kw}
    noise = "We are all human. Who you admire has shortcomings and pain too"
    bank = {"pillars": {}, "ideas": [
        idea(1, "Here's what most people don't realize about AI search and your website", "neilpatel"),
        idea(2, noise, "garyvee"),
        idea(3, noise, "garyvee", status="new"),
        idea(4, noise, "garyvee", status="scheduled"),
        idea(5, noise, "garyvee", status="posted"),
        idea(6, noise, "garyvee", pinned=True),
        idea(7, "Welcome to Episode 4 of Slide & Reply: website roasts for small business owners", "studio"),
        idea(8, "Welcome to Episode 5 of Slide & Reply: website roasts for small business owners", "studio"),
    ]}
    notes = ideas.triage(bank)
    st = {i["id"]: i for i in bank["ideas"]}
    assert st["idea-001"]["status"] == "breakout" and st["idea-001"]["source"]["relevance"] >= T
    assert st["idea-002"]["status"] == "dropped" and st["idea-002"]["dropReason"].startswith("relevance")
    assert [st[k]["status"] for k in ("idea-003", "idea-004", "idea-005")] == ["new", "scheduled", "posted"]
    assert st["idea-006"]["status"] == "breakout"  # pinned: left alone
    assert all("dropReason" not in st[k] for k in ("idea-003", "idea-004", "idea-005", "idea-006"))
    assert sorted(st[k]["status"] for k in ("idea-007", "idea-008")) == ["breakout", "dropped"]
    assert any("series" in n for n in notes)
    assert ideas.triage(bank) == []  # running it again changes nothing


def test_swipe_saves_relevance_and_series_on_every_row(tmp_path):
    path = tmp_path / "b.json"
    now = datetime(2026, 12, 28, 5, tzinfo=timezone.utc)
    old = {"rows": [{"account": "garyvee", "url": "https://i/old", "ratio": 50.0, "at": "2026-12-20", "hook": "And I want this to be your mantra too",
                     "firstSeen": "2026-12-21T05:00Z"}]}
    path.write_text(json.dumps(old))
    swipe.keep_breakouts([{"account": "uxui_shrut", "niche": "web", "url": "https://i/new", "ratio": 9.0, "at": "2026-12-27",
                           "hook": "Try adding one accent colour and watch the design transform"}], now, path)
    rows = {r["url"]: r for r in json.loads(path.read_text())["rows"]}
    assert rows["https://i/new"]["relevance"] >= T > rows["https://i/old"]["relevance"]
    assert all("series" in r and r["relevanceWhy"] is not None for r in rows.values())
