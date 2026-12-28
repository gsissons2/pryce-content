# Content Lab app (v2 UI)

`index.html` is the whole app: one file, inline CSS and JS, no build step. The only outside request is Google Fonts (Big Shoulders Display, Gloock). The contract it reads and writes is in `docs/LAB.md`.

## Where it runs

The admin site (admin.prycedigital.com/content) shows it as an iframe `srcDoc` with
`sandbox="allow-scripts allow-same-origin allow-popups allow-forms"`, so it runs on the admin origin and can call the CRM:

- **Data:** `GET /api/content-lab/data` with `Authorization: Bearer <localStorage 'pryce-crm-token'>`, which returns `lab.json`.
- **Actions:** `POST /api/content-lab/action` with JSON `{action, payload}` and the same header. The server answers `{ok, message}`.

Data sources, first match wins:

1. `window.LAB_DATA`, if the page that embeds the app sets it.
2. `?data=<url>`, for local preview.
3. `/api/content-lab/data`.

With no token the app is read only: buttons are disabled and the header says "Read only".

## Preview locally

```sh
cd engine/lab_app
python -m http.server 8000
# open http://localhost:8000/index.html?data=sample-lab.json
```

To try the buttons, set a token in the browser console with `localStorage.setItem('pryce-crm-token', 'x')`. In preview the action POST has no server behind it, so every change fails with an error toast and is rolled back. That is how a real failure looks too.

## Tabs

| Tab | What it shows | Actions |
|---|---|---|
| `#today` | Needs you (TikTok drafts, held batches, failures), Running (scan, workflows, batches with auto-approve time), Next 24 hours | `mark_tiktok_posted`, `approve_batch`, `hold_batch`, `retry` |
| `#calendar` | 14 days of every account, filter by account and platform, coloured by funnel, a state icon per platform, a side panel with the detail | `mark_tiktok_posted` (from the panel) |
| `#ideas` | Kanban (Breakouts to angle, Ready, Pinned, Scheduled, Posted), funnel mix against 80/15/5, + New idea | `add_idea`, `pin_idea`, `scratch_idea`, `promote_breakout` (Make it an idea), `dismiss_breakout` |
| `#finds` | Paste a link, Add creator, breakouts sorted by relevance (niche, minimum multiple, search), one card per series | `add_find`, `add_creator`, `promote_breakout`, `dismiss_breakout`, `block_creator` |
| `#results` | Goal progress to 1,000,000 views by 1 Feb 2027, views by day, top posts, views by funnel and by style family | none |

## How saving works

Every action updates the screen straight away and shows "Saving…". Once the server answers `ok`, it shows "Saved, live in about a minute". If the server fails, an error toast appears and the change is rolled back.

Saved changes are kept in `localStorage['pryce-lab-pending']` for up to 30 minutes. They are applied again on top of each new `lab.json` until a `lab.json` built at least 3 minutes after the change arrives. That way a refresh doesn't make the change seem to disappear before GitHub has applied it. The app reloads the data every 3 minutes, and 75 seconds after each saved change.

## Notes

- Every string from `lab.json` is escaped before it goes into HTML. Only `http(s)` links are rendered as links.
- Emoji in scraped captions are stripped for display.
- `results.byDay` is treated as running totals when it rises every day and its last value matches `goal.total`, like `data/goal-progress.json`. The bars then show the views gained each day. Otherwise each day's `total` is drawn as it is.
- `sample-lab.json` is built from real repo data from 28 Dec 2026: queue specs (ids, hooks, schedules, published and failed states, funnel warnings from `engine/mix.py`), `data/ideas.json`, `data/breakouts.json` and `data/goal-progress.json`. Views per post, relevance scores, the batches and the workflow runs are made up.
