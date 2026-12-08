# Getting better every week

Graham approved this loop on 8 Dec 2026. Parts 1 and 2 are live; 3 to 5 are built and switched off so they can't touch current posts.

## 1. Outside audits before big changes (live)
An organic-social expert with no context audits the posts cold, the fixes go in, the same auditor re-checks. First audit and re-audit: Claude Docs "Pryce Digital: outside audit of short-form social posts" and "... outside re-audit of revised social posts".

## 2. What works on short-form (live, in WRITER.md "What works on short-form")
Hook and pacing patterns from published retention research, folded into the brief and the design 2 templates.

## 3. Weekly hook A/B test (off)
`config/experiments.json`, `hookTest`. Two hook styles on the same kind of post each week: 2 of the 4 redesigns get variant A, 2 get B, on both their carousel and video, tagged `"experiment": {"name": "hook-style", "variant": "A"}` in the spec. The Monday review averages results by variant.
**Turn on:** set `"enabled": true` in `config/experiments.json` (any PR, or ask Claude). The Friday writer reads it.

## 4. Monday review (off)
`.github/workflows/weekly-review.yml` and `publish/review.py`. Monday 8:17am Melbourne it pulls each post from the last 7 days from Zernio's analytics (views, average watch time on Reels, completion, likes, comments, shares, saves), ranks them, averages by format and hook variant, and opens a GitHub issue labelled `weekly-review`. The Friday writer reads it, says in the PR body what it's repeating and dropping, and closes it.
Numbers come from Zernio, so they cover TikTok and YouTube now, and Instagram once it's connected in Zernio. On older Zernio plans analytics is a paid add-on; the run says so if it is.
**Turn on:** GitHub, Settings, Secrets and variables, Actions, Variables, add `WEEKLY_REVIEW` = `on`. To test first: Actions, Weekly review, Run workflow (prints the report, opens no issue while the variable is off).

## 5. Monthly outside audit (off)
A scheduled task in Claude, "Pryce monthly outside social audit (off)". Each run starts a fresh, no-context auditor that reviews the last full week's posts, writes a Claude Doc with scores and fixes, then compares with earlier audits and the latest weekly review.
**Turn on:** ask Claude to give it a schedule, e.g. the first Monday of each month at 9:13am Melbourne (it has none now, so it never runs on its own). It can also be run once by asking Claude to run it now.
