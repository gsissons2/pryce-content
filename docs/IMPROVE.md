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

- **Is the pre-post check any good?** Not proven yet. Its rules come from published retention research and our Dec 2026 audits, and the point values are a starting guess. So it learns: every Monday `engine/calibrate.py` records each measured post (which rules fired, its score, how it did against the other posts on the same platform that week) in `data/prepost-calibration.json`. Over the last 8 weeks it reports how well the score predicts results, moves each rule's weight half a step toward what the results show (5+ posts each side, between a quarter and double its starting weight, saved in `config/prepost.json` "weights"), and once there are 20+ posts it stops holding posts by itself if the score doesn't predict results. The weekly-review issue shows what it learned.
- **Pre-post check (live).** `engine/prepost.py` scores every rendered post out of 100 and pins each fix to a second: hook said by 3 s, "website" said early, a number or "you" in the opening line, the hook rubric's measurable points on carousels and videos (a number or dollar figure, the reader named, no banned opener, the hook on screen in the first beat; docs/HOOKS.md), one idea per line, no dead air or long holds, 15 to 20 s, a live comment keyword, render warnings. It draws a rough retention guide (rules, not measured). The PR preview and Telegram show the score. A post under `config/prepost.json` `holdBelow` (60) fails the preview, so its batch can't auto-post until it's fixed or the spec sets `"prepostOverride": "reason"`. Check a spec without rendering: `python engine/prepost.py queue/<spec>.json`.
- **Instagram trial reels.** Set `data.trialReel: true` on a Reel and Instagram shows it to non-followers first, then shares it with followers if it does well (publish/instagram.py, FORMATS.md).
- **Swipe file (built, needs SETUP.md section K).** `publish/swipe.py`, Friday 8:07am. Our niche is web design studios and website builders (Graham, 18 Dec 2026), so it reads their Reels, keeps the ones that beat their own account's median by 2x, downloads the top 5 and measures their pace (length, cuts, cuts in the first 3 s), and opens a "swipe-file" issue. The writer copies hook structures and pace only, rewritten for accommodation and trades owners. The account list improves itself (`data/swipe-state.json`): each run tries up to 5 new accounts (seeds in `config/swipe.json`, and accounts that standout Reels mention), keeps those with 4+ Reels, drops any unreadable twice in a row or with no standout Reel in 6 weeks.
- **Remix winners (live).** The Monday review lists remixes for clear winners (section 4).
- **Style from a reference.** `python engine/reference.py <clip or link> --name <style>` measures a Reel we like (length, cuts, cuts in the first 3 s, longest hold, palette) and draws a contact sheet; a Claude Code session builds a new style family from the card in our own look.


## 7. Hooks first, and the 1,000,000 views goal (Graham, 19 Dec 2026)

- **Hooks (live in the writer's run).** `docs/HOOKS.md` is the rulebook: eight structures taken from four Reels Graham sent, each rewritten for owners with worked examples for videos and covers, a score out of 10, banned openers and carousel rules. Every post gets five scored hooks (spec `hooks`, shown in the PR preview); the best is the post and the runner-up ships as a `variantOf` edit. The pre-post check measures what a spec can show.
- **The goal (live in the daily socials report).** `config/goal.json`: 1,000,000 views across Instagram, Facebook, TikTok and YouTube on posts published from 20 Dec 2026 up to 1 Feb 2027, Melbourne time. `publish/goal.py` reads each of those posts' lifetime views every morning, adds them up and writes one snapshot a day to `data/goal-progress.json` (the Inbox report workflow commits it). The report opens with the total, the percent, days left, the pace needed, yesterday's gain, the 7-day average, "On track" or "Behind: at this pace we finish at about N", the split by platform, the top three posts with their hooks and views a post by style family.
- **What counts as a view.** Instagram: the post's `views` insight. Facebook: `post_media_view` on a photo post and `fb_reels_total_plays` on a Reel (older names are tried if Meta refuses those; the Page token needs `read_insights`). TikTok and YouTube: `views` from Zernio's analytics. A platform that can't be read says "no data", never 0; a post read on an earlier day keeps that reading until it can be read again. TikTok inbox drafts and posts published before 20 Dec are not counted. `python -m publish.goal` prints the section without writing anything.
