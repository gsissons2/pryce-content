# Getting better every week

Graham approved this loop on 8 Dec 2026. Parts 1 and 2 are live; 3 to 5 are built and switched off so they can't touch current posts.

## 1. Outside audits before big changes (live)
An organic-social expert with no context audits the posts cold, the fixes go in, the same auditor re-checks. First audit and re-audit: Claude Docs "Pryce Digital: outside audit of short-form social posts" and "... outside re-audit of revised social posts".

## 2. What works on short-form (live, in WRITER.md "What works on short-form")
Hook and pacing patterns from published retention research, folded into the brief and the design 2 templates.

## 3. Weekly hook A/B test (off)
`config/experiments.json`, `hookTest`. Two hook styles on the same kind of post each week: 2 of the 4 redesigns get variant A, 2 get B, on both their carousel and video, tagged `"experiment": {"name": "hook-style", "variant": "A"}` in the spec. The Monday review averages results by variant.
**Turn on:** set `"enabled": true` in `config/experiments.json` (any PR, or ask Claude). The Friday writer reads it.

## 4. Monday review (on since 18 Dec 2026)
`.github/workflows/weekly-review.yml` and `publish/review.py`. Monday 8:17am Melbourne it pulls each post from the last 7 days from Zernio's analytics (views, average watch time on Reels, completion, likes, comments, shares, saves), ranks them, averages by format and hook variant, and opens a GitHub issue labelled `weekly-review`. The Friday writer reads it, says in the PR body what it's repeating and dropping, and closes it.
Numbers come from Zernio, so they cover TikTok and YouTube now, and Instagram once it's connected in Zernio. On older Zernio plans analytics is a paid add-on; the run says so if it is.
Instagram posts we publish direct get their numbers from Instagram's own insights (`IG_ACCESS_TOKEN`), not Zernio.
It also picks the clear winners (twice the median score, plus a comment, save, share or 300+ views) and lists three remixes for each: same angle with a new hook, same hook in the other format, same idea for another industry. The writer queues them with `"remixOf"`.
**Turn off:** add the repository variable `WEEKLY_REVIEW` = `off`. Run it now: Actions, Weekly review, Run workflow.

## 5. Monthly outside audit (off)
A scheduled task in Claude, "Pryce monthly outside social audit (off)". Each run starts a fresh, no-context auditor that reviews the last full week's posts, writes a Claude Doc with scores and fixes, then compares with earlier audits and the latest weekly review.
**Turn on:** ask Claude to give it a schedule, e.g. the first Monday of each month at 9:13am Melbourne (it has none now, so it never runs on its own). It can also be run once by asking Claude to run it now.

## 6. Ripping-style loop (Graham, 18 Dec 2026)

Graham saw Ripping (getripping.com, a paid Reels tool on Claude Code) and asked for its methods in our own system:

- **Pre-post check (live).** `engine/prepost.py` scores every rendered post out of 100 and pins each fix to a second: hook said by 3 s, "website" said early, a number or "you" in the opening line, one idea per line, no dead air or long holds, 15 to 20 s, a live comment keyword, render warnings. It draws a rough retention guide (rules, not measured). The PR preview and Telegram show the score. A post under `config/prepost.json` `holdBelow` (60) fails the preview, so its batch can't auto-post until it's fixed or the spec sets `"prepostOverride": "reason"`. Check a spec without rendering: `python engine/prepost.py queue/<spec>.json`.
- **Instagram trial reels.** Set `data.trialReel: true` on a Reel and Instagram shows it to non-followers first, then shares it with followers if it does well (publish/instagram.py, FORMATS.md).
- **Swipe file (built, needs SETUP.md section J).** `publish/swipe.py`, Friday 8:07am: Reels from `config/swipe.json` accounts that beat their own median by 2x, into a "swipe-file" issue. The writer copies hook structures only.
- **Remix winners (live).** The Monday review lists remixes for clear winners (section 4).
- **Style from a reference.** `python engine/reference.py <clip or link> --name <style>` measures a Reel we like (length, cuts, cuts in the first 3 s, longest hold, palette) and draws a contact sheet; a Claude Code session builds a new style family from the card in our own look.

