# Content Lab: the one place to run Pryce's content (plan of 28 Dec 2026)

Graham, 28 Dec: "this content lab does not seem that useful... it should be automated, but i can go in and find things to help it as well, or scratch ideas, see whats running, see what needs posting etc. see everything."

## What was wrong with v1 (engine/board.py)

- Read-only. Nothing could be added, scratched, held or marked done.
- Breakouts were mostly noise (motivational clips, eight copies of one series), and none became ideas without a Claude session.
- It didn't show what needs Graham (TikTok drafts to post by hand, held batches, failures), what is running (workflows, last scan, next posts), or results (views per post, per account).
- It refreshed once a day.

## How v2 works

```
 GitHub Actions (every scan, publish and review run)          admin.prycedigital.com/content
 ──────────────────────────────────────────────────           ─────────────────────────────
 engine/lab_data.py  ──>  media branch lab/lab.json  ──read──>  Lab app (engine/lab_app/index.html,
                                                                 served the same way as the board)
 publish/lab_actions.py  <──  workflow lab-action.yml  <──dispatch──  CRM /api/content-lab/action
   (applies one action: edits data/ideas.json,                        (Bearer login, then GitHub
    queue/ fields the socials thread agreed to,                         workflow_dispatch with a
    PR labels, dispatches the link reader)                              token held only by the worker)
```

Every change made in the app is a commit or a label on GitHub, so the real idea bank and queue change, and the history shows who did what (`lab: <action> by Graham`).

## lab.json (contract between lab_data.py and the app)

```json
{
  "built": "2026-12-28T08:40Z",
  "today": "2026-12-28",
  "needsYou": [ {"kind": "tiktok-draft|held-batch|failed|gave-up|card", "id": "...", "title": "...", "detail": "...", "url": "...", "action": "mark_tiktok_posted|approve_batch|retry"} ],
  "running": {"scan": {"lastRun": "...", "active": 70, "candidates": 12, "breakoutsThisWeek": 40},
              "workflows": [{"name": "Publish", "lastRun": "...", "conclusion": "success", "url": "..."}],
              "batches": [{"pr": 140, "title": "...", "state": "open|on-hold", "posts": 28, "autoApproveAt": "..."}]},
  "posts": [ {"id": "spec id", "account": "main|motels|parks|trades", "format": "scene-video", "family": "scene-video:kinetic",
              "funnel": "top", "idea": "idea-012", "hook": "...", "at": "2026-12-29T07:30:00+11:00",
              "platforms": {"instagram": {"state": "scheduled|posted|failed|gave-up|draft", "at": "...", "url": "...", "views": 123}},
              "thumb": "https://raw.githubusercontent.com/.../media/...jpg or null", "funnelWarnings": ["..."]} ],
  "ideas": [ ...data/ideas.json ideas, plus "score" ],
  "breakouts": [ ...data/breakouts.json rows that pass the relevance filter, plus "relevance" 0-100 and "series" ],
  "results": {"byDay": [{"date": "...", "total": 0, "views": {"instagram": 0}}], "topPosts": [{"id": "...", "views": 0, "platform": "..."}],
              "byFunnel": {"top": {"posts": 0, "views": 0}}, "byFamily": {"scene-video:kinetic": {"posts": 0, "views": 0}}},
  "goal": {"target": 1000000, "by": "2027-02-01", "total": 0}
}
```

Fields can be null when a source can't be read; the app shows "not known" rather than failing.

What engine/lab_data.py actually fills in (28 Dec build):

- `posts`: every spec in queue/ and queue/lanes/*/, sorted by time. A platform is listed when it is in the spec's `schedule`, `published` or `failed`. Extra per-platform fields: `handPosted` (TikTok, when ticked off), `error` and `failedAt` (failed / gave-up), `missed: true` (still scheduled but more than 6 h past its slot, so the publisher will never post it).
- TikTok `draft`: Zernio's inbox drafts are recorded with an inbox `platform_id` (`v_inbox_url~…` / `p_inbox_url~…`) and `url: null`. `mark_tiktok_posted` adds `published.tiktok.handPosted` (and `handPostedBy`), which makes it `posted`.
- `views`: only where data/goal-progress.json `posts["<spec id>/<platform>"]` has a reading (Instagram and YouTube today; Facebook reads null, TikTok drafts are never read). Otherwise null.
- `thumb`: only when lab_data.py is given `--media-dir` (a media branch checkout) and `media/<id>/cover.jpg` or `slide-01.jpg` is staged there.
- `needsYou` failures (`failed` / `gave-up`, last 7 days) carry `action: null`: there is no retry action yet.
- `running.workflows` and `running.batches` need GITHUB_TOKEN (with actions and pull-requests read); otherwise null. Batches are open `week/*` PRs; `autoApproveAt` = the `preview` check's success + 24 h, null when on hold.
- Also present: top-level `pillars` (from data/ideas.json), `results.byAccount`, `goal.start` and `goal.asOf`.
- `breakouts` gets `relevance` / `series` from `engine/relevance.py`'s `annotate(rows)` when that exists; until then they are null and every row is kept. Each idea's `score` is the relevance of its source breakout, else null.

## Actions (lab-action.yml inputs: action, payload JSON, by)

| Action | What it changes | Owner of that data |
|---|---|---|
| `add_idea` {title, funnel, pillar, bigQuestion, hooks[]} | appends to data/ideas.json (status new, source kind "graham") | this lab |
| `scratch_idea` {id, reason?} | status dropped | this lab |
| `promote_breakout` {id, title?, funnel?, pillar?} | breakout -> new (funnel defaults to top; pillar stays empty unless given, for the writer to set) | this lab |
| `dismiss_breakout` {id} | status dropped | this lab |
| `pin_idea` {id, pinned?} | `pinned: true` (or `pinned: false` to unpin), the next writer run must use it | this lab |
| `add_find` {url, note} | dispatches link.yml with the note; the issue lands in the writer's inputs; also adds an idea with status breakout, source kind "find" | this lab |
| `block_creator` {handle} / `add_creator` {handle, niche: web or broad} | config/swipe.json block / seeds | this lab |
| `mark_tiktok_posted` {id} | queue spec `published.tiktok.handPosted` = time | socials thread agreed (28 Dec) |
| `hold_batch` / `approve_batch` {pr} | adds/removes the on-hold label (same as Telegram Hold/Approve) | socials thread's existing rule |

No action deletes a file or changes a post's words or schedule. Those stay with the writer and the socials thread.

## Build order

1. lab_data.py + lab.json on every scan and publish run (agent 1).
2. lab_actions.py + lab-action.yml with tests (agent 1).
3. The app UI (agent 2): Today (needs you / running / next 24 h), Calendar (all accounts, 14 days, colour by funnel, posted ticks), Ideas (kanban, add, scratch, pin), Finds (breakouts by relevance, promote, dismiss, paste a link), Results (views by day, top posts, by funnel and by style).
4. Breakout quality (agent 3): relevance score, series dedupe, a daily angling run that turns the best 5 breakouts into ideas.
5. CRM bridge (Mac): /api/content-lab/action and the iframe allowed to run scripts.
