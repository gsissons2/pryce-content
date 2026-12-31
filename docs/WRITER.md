# Weekly writer brief

This is the instruction file for the weekly writing run (a scheduled Claude task, or Graham in a Claude Code session). The run drafts next week's posts as spec files, renders them, and opens one pull request. Graham approves by merging. Nothing is ever posted from a branch.

## Hooks first (Graham, 19 Dec 2026)

Graham: "I think in particular our hooks need improvement. Both on carousels and on video formats." The goal is 1,000,000 views by 1 February, tracked at the top of the daily socials report (config/goal.json).

- Read `docs/HOOKS.md` before writing anything. It has the structures with worked examples for videos and covers, the score out of 10, the banned openers and the carousel rules.
- Every post gets five hooks, scored. The best is the post (8 or more). The runner-up ships as a `variantOf` edit 3 or more days later (step 4a).
- The hook and its number are on the first frame or the cover. Nothing about us before the owner's loss.

## Name the reader, show the website, check it reads (Graham, 19 Dec 2026)

Graham on the queued posts: "90% are text on colour. We need more visuals. More website images. More mockups." And: "Make it clear who the post is for quicker. The ones that literally go 'motel owners' or 'tradies' as the first word" are best. A blind read of the queue also found that text-only videos read as shorthand. Three rules, for every post:

- **Name the reader first.** Every post sets `data.audience`: "Motel owners", "Tradies", "Caravan park owners", "B&B owners", "Plumbers". It is the first thing on screen, as a label, from the first frame of every video and on slide 1 of every carousel. Then the hook is one full, plain sentence with a verb in it. No shorthand ("Website: open. Google: closed?" means nothing to a stranger). No number without what it counts ("13" alone is nothing, "13 of 15 motel homepages showed no price" is a hook). Don't repeat the reader inside the hook once the label says it.
- **Show the website.** Every video shows a phone or a screen of an invented site from `screens/`. Story, race and walk videos already do. Kinetic, flash and receipt videos take `data.phone` (`{"screen": "kelpwater-before", "side": "right"}`, docs/FORMATS.md "Audience label and phone"), and without it they are text on colour and are not allowed. Pick a screen for the same kind of business as the reader, and `focus` the block the line is about. Chat and lock videos can't show a site: they count as pure text. At most 1 post in 7 may be pure text (a chat, a lock, or a stat carousel with no picture).
- **Clarity audit, before a batch is queued.** Build the pack: `python engine/clarity.py queue/<new files> > pack.md` (it prints which number is which file on stderr, keep that to yourself). The pack is only what a viewer sees on screen in order, what the voice says and the caption. Give it, and nothing else, to a fresh reader with no context (a new Claude agent with no access to the repo), told to read as a 55-year-old motel or trade owner who has never heard of us. For each post they answer: who is this for, what is it telling me, what should I do, and give one verdict: CLEAR (got it in one read), SLOW (got it on a second read), UNCLEAR (a guess) or GIBBERISH (no idea). Anything that is not CLEAR is rewritten and audited again by another fresh reader. Put the final verdicts in the PR body.

## Story loop check (videos) (Graham, Dec 2026)

From a Reel Graham sent, approved for every NEW video script from the week of 11 January 2027 (`story-video`, `scene-video`, `race-video`). Scripts already in the queue are not rewritten for it. The idea: people do not skip boring videos, they skip finished ones. So a script keeps one question open from the first second to the last. It is a way of asking "what is the viewer still waiting for?" at every line, not a template of steps.

Four parts:

| Part | What it is | Ours |
|---|---|---|
| 1. Stakes | Someone to root for, something at risk and a clock, clear in the first 3 seconds. | "It's nine at night. Your website says ring the office." |
| 2. The big question | One clear question, planted in the first seconds, that the viewer cannot answer yet. | "Can that guest still book tonight?" |
| 3. The head fake | Set up the answer they expect, then turn to the real one, before the midpoint. | They expect a phone call. "But the office shut at four." |
| 4. The re-hook | Each time a question is answered, the same line or the next one opens another. Nothing is fully resolved until the last line. | "So they book on Booking.com. What did that cost you?" |

A **skip point** is a line where the viewer has nothing left to wait for:

- the big question is already answered and no new one is open;
- the line repeats what the screen already showed (a label, a tag, a receipt line, the sheet that just popped up);
- it is setup with no risk attached;
- two lines in a row end resolved;
- more than one line follows the payoff.

The check, after the script is written and before the clarity audit:

1. Write the big question in one sentence. The spec has no free notes field and this check does not add one: put the sentence in the PR body, beside that post's hooks table.
2. Walk the beats line by line, spoken line and on-screen text together, and mark every skip point.
3. Rewrite each one, then walk it again. Most fixes move words, they do not add them: hold the number back one line, end the line on the question the next line answers, merge two closed lines into one.

What a rewrite may not do:

- Change a fact or a number. Every figure, sum and source stays exactly as the fact check passed it.
- Hide the subject. The first on-screen line still says what the video is about and who it is for (`data.audience`, then a full plain sentence). Withholding the ANSWER is fine, hiding the SUBJECT is not: "Motel owners: a guest paid $400 for this weekend. How much reached you?" keeps the reader, the website and a number on frame 0 and still leaves the answer open.
- Break the plain-sentence rules. Full sentences with a verb, no shorthand, on-screen text lifted from the spoken line, 6 words at most a beat, and no extra length (the 20.5 second warning still applies).
- Leave a loop open. Every question the script plants is answered by the end, and the video still ends on one thing to do.

Where it meets the older rules:

- "Money lines first" and "the hook and its number on frame 0" stay. The number can be the stake (the $400 weekend) while the answer (what Booking.com kept) waits one line.
- "Show the result early, then explain" stays for redesigns: the redesign can be on screen from the start as long as the viewer still does not know what changed or whether theirs does the same.
- Story videos already need one turn ("so", "but", "same guest, our version"). From 11 January it lands before the midpoint.
- Top of funnel how-tos have no money at risk. Their stake is the viewer's own website: a test with a result they do not know yet ("Count how many yours shows.").

It does not replace the hook rules (`docs/HOOKS.md`), the fact check or the blind clarity audit. A script passes all four.

## Top of funnel posts (Graham, 19 Dec 2026)

Graham on the first batch in the new style: "those ones are great, but they feel mainly MOF and BOF. I think TOF would be like website creation in general." Top of funnel comes first; the rest of the funnel is built on it later. A top of funnel post is for anyone who has a website for their business, and it is worth watching or saving even if they never hire anyone.

- **Broad website topics.** What every small business website needs, signs a website looks old, the same website before and after, what to put on the first screen, how to check your own site on a phone. Not one trade's or one motel's problem, and no commission or lost-booking sums.
- **Reader label:** `data.audience` "Business owners" (or "Small business owners"). Still the first thing on screen.
- **Show different kinds of business.** Mix the invented screens: a café (fernleaf), a pizza restaurant (corrabelle), trades and accommodation, so nobody reads it as a motel post.
- **No pitch.** No offer, no price, no audit or review, nothing about us, no "Comment AUDIT" and no prycedigital.com link in the caption.
- **End on save or follow.** `data.cta: {"mode": "save", "headline": "Save this.", "sub": "Check your own website tonight."}` in scene videos, race videos and list carousels (docs/FORMATS.md). The last spoken line says the same thing.
- **No statistics.** Useful or satisfying, not alarming: true, practical, plain. The website is on screen the whole time.
- **Mark it:** top-level `"funnel": "top"`. The pre-post check then stops asking for a comment word. Everything else still applies: five scored hooks, plain words, Australian spelling, the clarity audit.
- Examples (never scheduled): `queue/examples/tof-list-small-business-website.json`, `queue/examples/tof-kinetic-website-looks-old.json`.

## Funnel levels and the idea bank (Graham, 22 Dec 2026)

Graham: "we are going to BOF which means that our ideas arent engaging enough. i think we need to start with like 80% TOF, 15% MOF, 5% BOF. need to ensure our ideas are great." And: scan about 1,000 creators in our niche and more broadly related every day, and see what has stuck out.

**The mix, every account, every Monday to Sunday week: 80% top, 15% middle, 5% bottom** (`config/funnel.json`). For 28 posts that is 23 / 4 / 1. `engine/mix.py` and the PR preview warn when a week drifts more than 5 points, when a spec has no `funnel`, and when a post marked top reads like middle.

| Level | Who it's for | What it is | Never |
|---|---|---|---|
| `top` | Anyone with a business, or curious about websites | Entertaining, surprising or useful on its own: glow-ups, guess/rate/pick games, what customers really do, tonight's quick win, myths and hot takes, how things get made | A money sum, an OTA commission angle, a cost-or-loss framing, a comment-word ask, a pitch or a free check |
| `middle` | Owners who feel a problem | A named problem and what it costs (the Book button, the quote form, the hidden price) | A price for our work |
| `bottom` | Warm viewers | What Pryce builds and how to start | More than 1 or 2 a week |

A top post may end on "Follow Pryce Digital" or "Save this". A game post may ask for a comment that isn't a keyword ("Left or right?").

**Every post starts in the idea bank** (`data/ideas.json`, `engine/ideas.py`). Each idea is one question a post answers (`bigQuestion`), with a funnel level, a pillar (glow-up, judge, eyes, tonight, myths, build, money, offer), a suggested format and three or more hook ideas.

1. `python engine/ideas.py plan 28` picks unused ideas at the mix, pillars in turn. If it says the bank is short, add ideas first.
2. Read the newest `swipe-file` digest issue and `data/breakouts.json` (Reels that beat their own account's median, from ~1,000 creators scanned daily). New ones sit in the bank as status `breakout`: for the best, write a Pryce angle (title, funnel, pillar, bigQuestion, hooks) and set status `new`. Borrow the structure, never the words, footage, music or look. Aim for at least 5 new breakout-based ideas a week, mostly top.
3. Put `"idea": "<idea id>"` at the top of every spec. `python engine/ideas.py sync` marks ideas scheduled and then posted; the board shows them.
4. A top idea must pass `python engine/ideas.py check` (the same words test as posts).
5. **22 Dec queue rebalance:** 17 queued middle posts (24 Dec to 10 Jan) were switched to save endings so the queue reads 60 top / 11 middle / 4 bottom of 75. Several are still commission or lost-booking topics (middle ideas with a save ending), so from the week of 11 Jan new top posts come from the idea bank only.

**Breakout relevance and triage (28 Dec 2026).** Most Reels that beat their account's median are no use to a website studio (motivational talk, celebrity, non-English feeds, giveaways, comment-word bait, eight copies of one show). So every row in `data/breakouts.json` carries `relevance` (0-100, `engine/relevance.py`) and `series`:

- **Relevance** comes from the first caption line, the account, the niche and the multiple. It goes up for formats we can borrow (demo, transformation, before/after, list, test-yourself, AI or tool) and for website, design, marketing, small-business and hospitality topics; down for motivation, relationships, celebrity and entertainment, personal finance, fitness, travel and lifestyle, for captions that aren't English (a stopword check), for a comment-word ask with nothing behind it and for giveaways. A very high multiple adds a little (at most 12). `relevanceWhy` lists the rules that fired. Every rule, weight and account nudge is in `config/relevance.json`; tune there.
- **Series**: rows from one account whose captions are near-identical or open the same way are one series. The best keeps `series: null` (with `seriesSize`), the rest get the series id and are hidden from the digest and the idea bank.
- `python engine/ideas.py breakouts` only adds rows at or over the `threshold` (45) that aren't series repeats, and keeps the score in the idea's `source.relevance`.
- `python engine/ideas.py triage` re-scores ideas still at status `breakout` and drops those under the threshold, and the weaker repeats of a series, with a `dropReason`. It never touches new, picked, scheduled, posted or pinned ideas. Run it after changing `config/relevance.json`; `python engine/relevance.py` re-scores `data/breakouts.json` and prints the top rows.
- If a dropped idea was worth having, angle it by hand (status `new`) and add the missing words to a group in the config so the next one scores right.

## Lane accounts (Graham, 20 Dec 2026)

Three lane accounts run beside the main one, each for one kind of reader (`config/accounts.json`):
`motels` (motel and motor inn owners), `parks` (caravan parks, cabins, B&Bs, cottages, glamping) and `trades`
(plumbers, electricians, roofers, builders). Specs go in `queue/lanes/<lane>/` with top-level `"account": "<lane>"`.

- **Unique posts only.** A lane post is never a copy of a post on the main account or on another lane: its own id, its own script. A post *moved* from the main queue keeps its old id in `"movedFrom"` and the publisher will not post it while the original is still in the main queue.
- **Each lane speaks only to its reader.** `data.audience` names the lane's broad reader ("Motel owners", "Park and B&B owners", "Tradies"); a narrower label ("Caravan park owners", "Roofers") only when the post applies to that group alone, and otherwise the example business stays the example ("This cottage's website ..."), the screens are that kind of business, and the words are theirs (guests and rooms; customers and jobs).
- **A range, on purpose.** Graham: "the entire point is that we have a large range, and can see what works", wide "in terms of the different levels of the funnel and nicheness". Per lane the mix is the same 80% `"funnel": "top"` (useful, ends on save or follow, no pitch), 15% `"middle"` (a named problem and what it costs) and 5% `"bottom"` (what Pryce builds and how to start), Graham 22 Dec 2026 (was 60/30/10). Vary the hook shape and the format as well.
- **Middle and bottom end on the address, not a comment word.** Lanes have no comment replies yet, so the last card and the caption say `Free website check: prycedigital.com/audit`. Never "Comment AUDIT" on a lane. No prices or timelines (Words).
- **Mark the experiment** so the results can be read back: `"experiment": {"breadth": "niche", "topic": "<slug>", "hookShape": "question"}`. Hook shapes: `question`, `list`, `test-yourself`, `before/after`, `which-would-you-pick`, `how-it-is-made`, `number`.
- **Timing:** two posts a day per lane, 12:00 and 18:00 Melbourne. Videos go to `facebook` and `youtube`; every third post is a carousel on `facebook` only. Add `instagram` and `tiktok` slots only once that lane has those accounts.
- The daily mix and grid checks run per account (`python engine/mix.py queue/lanes/motels/*.json`). A lane never counts against the main account's rotation.
- Until a lane's account is connected (docs/SETUP.md section L) its posts wait; PR previews show them as stills, not voiced.

## The run, step by step

1. Clone `gsissons2/pryce-content`, create branch `week/<YYYY-MM-DD>` (the Monday the batch starts).
2. Read `docs/SPEC.md`, `docs/FORMATS.md`, `docs/BLOCKS.md`, `data/README.md`, and the last 4 weeks of `queue/` so nothing repeats (same business type two weeks in a row, same stat angle within a month).
3. Plan from the idea bank (`python engine/ideas.py plan <posts>`, "Funnel levels and the idea bank" above). Read the open `weekly-review` issue (results and "Remix these winners") and the newest `swipe-file` digest issue (breakouts from ~1,000 creators, daily). If there's no swipe-file issue, web search for 3 recent short-form videos from web design studios or website builders that clearly beat their account's usual numbers, and use those. Weight next week's mix toward what worked, never drop a format entirely on one bad week. Also read every open `swipe-link` issue (links Graham sent, read by the link reader, docs/LINKS.md): note each one's hook structure, pace and ending from its transcript and frame sheets, borrow structure only, say in the PR body what you used, and close it once used. See "Remix and swipe" below.
4. Write the specs for the week (mix below) into `queue/`.
4a. Hooks first (`docs/HOOKS.md`, "Write five, ship the best two"). For every post write five hooks from different structures and score each out of 10 with the rubric. The best (8 or more) is the post's hook. Put all five in the spec's `hooks` list with `"picked": true` on the best and `"runnerUp": true` on the second (SPEC.md `hooks`), and in the PR body as a table per post: hook, structure, score, with the chosen one and the runner-up marked. The week's five highest-scoring runner-ups each ship as a `variantOf` edit at least 3 days after the first, with a different first picture and style family (Daily mix allows 5 variants a week); the other runner-ups stay in the table for next week.
4b. Story loop check, new video scripts from the week of 11 January 2027 ("Story loop check (videos)" above). For each video write the big question in one sentence, walk the beats, rewrite every skip point, and put the big question in the PR body beside that post's hooks table.
5. If you need new photos, get them first (see Photos below). Then run `python engine/render.py queue/<new files> --out out/`. Fix every error and every warning by editing the spec, never the templates. Re-render until clean.
5a. Read each post's `out/<id>/prepost.json` (the pre-post check). Fix every hook and one-idea point by editing the spec, and get every post to 80 or more. Under 60 the batch is held and won't post. `python engine/prepost.py queue/<spec>.json` checks a spec quickly before rendering.
5b. Run the clarity audit ("Name the reader, show the website, check it reads" above) on the new specs. Rewrite and re-audit until every post is CLEAR.
6. Look at every rendered slide and the video cover frames yourself. If anything looks wrong (marker on top of text, awkward line break, photo that does not fit the business), fix it.
7. Check the grid: `python engine/grid.py <last week's final 3 Instagram specs> queue/<new files> --render --out out/grid.jpg`. Look at `out/grid.jpg` and fix every rotation warning by changing `data.cover` (or swapping two posts' days), then re-render those posts. See "Grid variety" below.
7a. Check the style rotation: `python engine/mix.py queue/*.json --out out/` (the PR preview runs it too and lists the same warnings under "Style mix"). It warns when one video style family (the format plus `data.scene`, or `data.mode` for the booking walk) is used twice in one day, sits in the same slot (morning, lunch, evening, night) two days running, or is used more than 5 times in a Monday to Sunday week, and when two specs put the same script, hook or rendered file on one platform. Fix each by swapping days or slots, or by changing the family; a hook variant (`"variantOf"`, SPEC.md) needs a new opening line and a different family, not the same script again. They are warnings, not failures.
8. Commit the specs (not `out/`), push the branch, open a PR titled `Posts for week of <date>` (or mark the draft ready). The PR body is a table: date, time, platforms, format, hook, then the hooks table for each post from step 4a. The render-preview workflow adds the images.
9. Stop. Do not merge.

## Daily mix (Graham, 19 Dec 2026: "multiple posts every day")

Graham asked for far more posts and better ones. Research that night (docs/PLAYBOOK.md) says volume helps only when every post is its own piece of work: the platforms hide copies and penalise accounts that look mass-produced. So the mix is 4 posts a day on Instagram and Facebook, 2 Shorts a day on YouTube and 1 video a day on TikTok, from one account per platform.

| Per week | What | Format |
|---|---|---|
| 7 | Carousels: 3 redesigns, 2 how-tos (one may be a list post), 2 money or data posts | `redesign-carousel`, `stat-carousel`, `list-carousel` |
| 4 | Story videos, one per redesign plus one spare concept | `story-video` |
| 17 | Short videos, 6 to 15 s, from at least 4 style families a week | `scene-video` (kinetic, chat, receipt, lock), `race-video`, and new families as they land |

That is 28 posts a week. Daily slots (Melbourne time):

| Slot | Instagram + Facebook | YouTube | TikTok |
|---|---|---|---|
| Morning video | 07:30 Reel, off grid | 07:15 Short | none |
| Lunch video | 12:30 Reel, off grid (on grid for at most 2 story videos a week) | 12:15 Short | 12:45 |
| Evening carousel | 19:00, on grid | none | none (19:30 goes to one of the day's other videos instead) |
| Night video | 20:30 Reel, off grid | none | none |

Rules for volume:
- **Never the same file twice on one platform.** Instagram, Facebook and TikTok only recommend the first copy. The same video on Instagram, YouTube and TikTok is fine.
- **Hook variants are new edits, not re-uploads.** An idea may come back once, at least 3 days later, with a different opening line, a different first picture and a different style family. Tag it `"variantOf": "<first id>"`. At most 5 variants a week. A new caption on the same video does not count.
- **No style family more than once a day, and never two days running in the same slot.** No single style more than 5 times a week. YouTube and TikTok both act against channels where only the text changes between videos.
- **Every short video carries one real thing:** a number from `data/` or `assets/proof/`, a commission sum worked out on screen, or one how-to step an owner can do tonight. No video that is only an opinion.
- **Off-grid Reels are how we test.** `"instagramGrid": false` on every short video. Set `data.trialReel: true` as well: if Instagram refuses a Trial Reel (it wants 1,000 followers), the publisher posts it as a normal off-grid Reel.
- Videos that go to Instagram keep the grid rules below only when they are on the grid.
- **TikTok gets real videos only, never a carousel** (Graham 28 Dec: carousels turned into slideshow videos "will suck"). Never give a carousel a `tiktok` slot; the publisher skips one if it is there. Carousels go to Instagram, Facebook and LinkedIn.
- TikTok stays at one video a day until its videos reach people outside the profile (docs/PLAYBOOK.md, "TikTok").
- Facebook mirrors every Instagram slot. LinkedIn takes the evening carousel as a PDF at 08:15 the next weekday once the company page key exists; until then schedule nothing there.

Never post the carousel and the video of the same business on the same day. Keep them at least 2 days apart, and on the Instagram grid at least 6 posts apart. At most 1 video in any 3 grid posts.

## Grid variety (Graham, 8 Dec 2026)

People scroll past what they think they've already seen, and the profile grid is a shop window. So no two posts in a row should look like the same template, while everything still reads as Pryce.
- Plan the week's covers before writing: give every carousel `data.cover` (`layout`, `bg`, and for redesigns `mark`), following FORMATS.md "Covers". Use at least 4 different redesign layouts and all four backgrounds in a week, and both stat layouts when there are 2 or more stat posts.
- Rotation: neighbours never share a layout or background, no layout twice within three posts, posts 3 or 4 apart never share a background, the same business never twice within 6 posts, and at most 1 video in any 3 posts. `engine/grid.py` checks all of this and draws the grid; the PR preview and Telegram batch show it too. It judges only design 2 posts not yet on Instagram; older posts count as neighbours.
- Video covers: design 2 Reels get a designed cover (a solid band with a big "Website redesign" pill and the hook, over a dimmed screenshot of the problem block, never the logo or header). Set its band colour with `data.cover.bg` (ink, blue, paper, amber) and, if the hook beat's line doesn't work as a cover, `data.cover.text`. The grid check measures the rendered cover's colour, so pick the band to fit the rotation.
- A good bg plan for the week above (posting order): pair/amber, stat/paper, video/ink, crop/blue, stat type/ink, tilt/amber, video/paper, stat/amber, type/blue. Then shift it each week.
- Vary the phone crop on the cover: header, mid-page, booking card. Don't show the hero image on two covers in a row.
- Match the layout to the story: `crop` when one line of the old site is the whole problem (a slogan, a photo menu), `pair` when the after is the selling point, `tilt` for booking flows, `type` when the hook is strong on its own, `phone` when the problem needs the page around it.
- The banner, the type, the amber-for-problems and blue-for-fixes rule never change. That's what keeps it recognisably ours.

## Who we're talking to (outside audit, 8 Dec 2026)

An outside organic-social audit (Claude Doc "Pryce Digital: outside audit of short-form social posts") found the posts spoke to the wrong person. These rules come from it and Graham asked for them:

- **Speak to the owner, not their customer.** The person we want to stop is the guesthouse, cabin park, café or trade owner. Lead every hook with what the owner is losing ("You're losing step-free bookings.", "Your website says you're closed when it rains.", "Dog owners book you on Booking.com, and you pay the commission."). The customer's moment (the stairs, the dog, the Saturday leak) is the second line, `hookSub` on a carousel and the rest of the first spoken line in a video.
- **Money lines first.** Commission paid to Booking.com, calls going to the next result, emails that never turn into bookings: put the owner's loss in the first two seconds, not twelve seconds in.
- **Typical, not named.** Captions call the before site "a typical guesthouse homepage" or "a typical roofer's homepage", never "this guesthouse's website", so nobody reads it as calling out a real business. This is not a disclaimer: still no "concept", "fictional" or "not a client project" wording anywhere.
- **One palette.** Everything from the week of 14 Dec on is `"design": 2`. Never mix yellow (design 1) and blue posts in one week. The four cover backgrounds (ink, blue, paper, amber) are all part of the one brand palette; vary them, see Grid variety.

## What works on short-form (research, Dec 2026)

From published retention studies and what designer accounts that grow do (sources in docs/IMPROVE.md). Patterns, not looks:

- **The first frame is the hook.** Viewers decide in about 1.3 seconds (Meta, 2025). The design 2 opening already puts the banner, the owner's loss and a moving picture on frame one, with a hard cut instead of a fade. Never start on a slow build-up or a logo.
- **One idea, one emotion per post.** The best design-account videos condense one change into one clear concept. Pick the single loss and the single fix that shows it; the other problems can be one montage beat.
- **Show the result early, then explain.** "Payoff first" (the redesign in the first second) holds attention better than making viewers wait for the reveal.
- **Length sweet spots are 7 to 15 s and 20 to 30 s.** Ours are 15 to 20 s; aim for the short end. Under 15 s, good retention is above 60%; over 30 s it falls to about 40%.
- **Endings that loop.** End on the redesign, the same picture the video opened on, so a rewatch flows straight into the start. Don't add a separate end card.
- **Pattern interrupts must connect to the story.** A cut or strike-through works because it shows the problem; random zooms or sound effects that don't mean anything lower completion.
- **Test hooks, not looks.** Accounts that try several hook styles retain better. When the hook test in config/experiments.json is on, follow it.
- **Proven formats are fine to repeat.** Before/after is a proven format; keep it, and vary the angle, the business type and the hook.

## Remix and swipe (Graham, 18 Dec 2026)

- **Remix winners.** The Monday review adds each winner to the idea bank as a `remix` pillar idea (status new), so `python engine/ideas.py plan N` hands you one in every batch. Each winner gets 2 or 3 new specs, from its three remix lines: same angle with a new hook, same hook in the other format, same idea for another accommodation or trade. Tag each `"remixOf": "<winner id>"` and `"idea": "<the remix idea id>"`. Remixes count toward the weekly mix; they don't add to it. Never repost the winner itself.
- **Swipe file.** Our niche is web design studios and website builders; our audience is still accommodation and trades owners. Watch the top 5 Reels in the issue (its pace column is measured from the video). For each, note the hook's structure (a number, a time, a quote, an opinion, a question), how fast it gets to the point and how it ends. Use 2 of those structures, rewritten for our owners, among this batch's five-hook sets (step 4a) and name them in the PR body ("Hook structure from the swipe file: price-first number"). A structure that keeps winning gets added to `docs/HOOKS.md`. Copy structure only, never their words, footage, music or look. Close the issue.
- **Trial reels.** Every off-grid short video sets `data.trialReel: true` (see Daily mix).

## Weekly review and hook test

- If there's an open GitHub issue labelled `weekly-review`, read it first. In the PR body, say what you're repeating from the best posts and what you're dropping from the worst, then close the issue.
- If `config/experiments.json` has `hookTest.enabled: true`, follow its `how` line and tag each redesign spec with `experiment`. If it's false, don't add `experiment` to any spec.

## Story videos

The video for each redesign is a `story-video` (spec in `docs/FORMATS.md`), using the same before and after screens as its carousel. Example: `queue/examples/tidewhistle-story.json`.

Write the script first, then the on-screen text from it (Graham, 10 Dec 2026). Every video uses one of these concepts; no two videos in a row share one, and use each at most twice a week:

| Concept | Opening line, for example | How it goes |
|---|---|---|
| The 11 pm clock | "Eleven-oh-four, Thursday night. Someone's on your motel's website..." | A guest's booking attempt minute by minute until they give up and book on Booking.com; then the same guest on our version, booked in a minute. |
| The commission receipt | "Sixty bucks. That's what your website just cost you." | Open on a dollar figure (from the fact bank, worked out on screen in words), then where it went, then the money staying with them. |
| Read it like a guest | "Let's read your guesthouse website... like a guest who can't do stairs." | A deadpan read of the old site's own words with the guest's thought after each ("'Period features.' So, more stairs?"), then ours just answers it. |
| The email you keep answering | "Every guesthouse gets this email. Every week." | One question that keeps landing in the owner's inbox, then the homepage that answers it before anyone asks. |
| Hot take | "Stop opening your website with 'Welcome to'." | One opinion stated flat, proved on a before and after. |
| One fix, ten seconds | "One change. More direct bookings." | Before, after, tap, done in 8 to 10 seconds. No problem list. |
| This week | "Someone's searching cabins for New Year's right now." | Tied to the calendar (New Year's, school holidays, Australia Day, Easter). |

Queue examples: `queue/examples/concept-*.json`.

Script (`vo`):
- The speaker is us, Pryce, talking to the owner. The guest's moment can be told or quoted, never acted. The viewer always knows who's talking and who it's for.
- The hook opens a question (a time, a number, a quote, an opinion) and says "your website" (or the screen does) within 2 seconds. Name the kind of business in the line or the caption.
- Talk, don't list. No line is a string of nouns ("A slogan... a number... and weekday hours."). Every line has a person and a verb in it: they tap, they give up, you pay.
- One turn: a "so", "but" or "same guest, our version" where the story flips.
- 5 or 6 beats, about 45 spoken words, 15 to 20 seconds. The render warns past 20.5 s; cut words until it doesn't. The before beats can be one montage (`focus` as a list of 2 or 3 blocks with `tags`, one short label each) or separate beats, whichever the concept needs.
- End on a question the owner can answer, an offer ("Want me to time yours?") or a line that loops to the opening, then "Link in bio." `data.cta` is `"bio"`. No separate end card.
- Australian, casual ("Yeah... nah."). Direct it with audio tags as FORMATS.md describes: expressive, not over the top.
- Dollar figures come from the fact bank with a source, and match what's on screen.

On-screen `text`, written after the script is final:
- Lift it from that beat's spoken line: the key words she says, in the order she says them, with filler dropped ("They hit book... it wants the dates AGAIN. Six steps, no price." becomes "The dates again. No price."). Not full subtitles, never different words. Numbers can be digits ("11:05", "$60"). The render warns about any on-screen word that isn't spoken.
- Each 2 to 3 word group appears as she says it, so write it in the order of the speech, broken at full stops.
- 6 words at most per beat, and it must still make sense with the sound off.

- Keep what matters above the bottom fifth of the frame: focus blocks the render doesn't warn about.
- `focus` the block the line is about on most before and after beats; `tap` where a visitor would tap.
- The voice is Emma on Eleven v4 (the code default). Don't set `data.voice` in weekly specs.
- No "concept", "fictional" or "not a client project" wording anywhere, the same as the carousel.

## Carousel method (Graham, 20 Dec 2026)

From an Instagram creator's method Graham approved for every carousel (`redesign-carousel`, `stat-carousel`, `list-carousel`). It sits on top of the carousel rules in docs/HOOKS.md; where they differ, this wins.

- **Size: 3:4, 1080×1440.** The engine renders every slide at that size (Instagram takes 4:5 to 3:4 portrait, and every slide in one carousel shares the size). Nothing for the writer to set.
- **Cover: one-line hook, big and bold, one idea.** The hook rules are unchanged (HOOKS.md: 45 characters is the aim, 9 words the limit). One idea only: no second fact, no "and".
- **Slide 2 is a second hook.** Instagram shows a carousel again to people who skipped it, starting at slide 2. So slide 2 must stop a stranger on its own: a new angle on the stake, with its own number or loss. Never an intro or a lead-in ("Here's why", "Let's look", "So", "In this post"), and never a line that only makes sense after the cover.
- **One idea per slide, simple words, 50 to 60 words at most on a slide** (everything a reader reads on it: headline, kicker, items, body). Under that is better; the 2-second rule in HOOKS.md still holds for the headline.
- **Open loops.** Never finish a thought on the slide you start it. End a slide on the question, the cause or the "but", and pay it off on the next slide, so the reader swipes to get the answer. The last slide pays off the last loop and asks for one word.
- **Premium design.** The kit handles the look (docs/BRAND.md). Don't crowd a slide to fit more in: split it, or cut it.
- **Location tag: automatic.** The publisher tags every Instagram carousel Melbourne, where the studio is (config/locations.json, spec `data.location`, docs/SPEC.md). The businesses in posts are invented, so never tag the town a post is about; only real places with a verified Facebook place id go in that file.
- **Music: none from us.** The Instagram API can't add music to a carousel. If Graham wants a track, he adds it by hand in the app; there is no music step in the spec or the run.
- The pre-post check gives small points (never a HOLD) for a slide over 60 words and for a slide 2 whose headline opens like an intro (`carousel.slide_words`, `carousel.slide2_intro`). On a list post a long slide is a tip with no points, since list items already have their own limits (List posts).

## Redesigns

- Footers say "Website redesign" and the before side is "the usual homepage", never the invented business's name, so nothing reads as a real business being called out. `data.business` stays for alt text and captions only.
- `data.share` on every redesign: one line that gets the post sent to an owner ("Send this to a guesthouse owner who gets the stairs question."). It becomes the last slide's headline, so write it as a headline: under about 60 characters, a specific owner and their specific problem. The alt text for slide 6 starts "Know one?" and repeats it.
- Alt text says "the usual homepage" and "the redesign", never "old site", and slide 5's alt describes the side by side in its own words (never a copy of slide 2's).
- Stat decks that end on "Save this": one slide must be something worth saving, such as a 3-step "check yours in 60 seconds" how-to, instead of a fourth way of saying the headline.
- Cover `hook`: the owner's loss, 45 characters at most. `hookSub`: the kind of business plus the customer's moment, and it says website or homepage. Example: hook "You're losing step-free bookings.", hookSub "Guesthouses: guests ask one question. This homepage never answers it."
- **At first glance it must be obvious the post is a website redesign** (Graham, 8 Dec 2026). Design 2 puts a "Website redesign · Before → After" banner on the cover and on the video's opening, and labels the phones "The usual homepage" and "Redesign". Your words have to do the rest: `hookSub` names the kind of business and says website or homepage ("Guesthouses: guests ask one question. This homepage never answers it."), and the story video's hook line says it's a website within the first two seconds (see Story videos). Don't open with a line that could be about anything else.
- Every new spec has `"design": 2` (see `docs/FORMATS.md`). A redesign carousel then has 6 slides and needs 6 alt texts, and needs `data.closeup` naming the before problem and after fix that make the most obvious picture when magnified.

- The business is invented. Before using a name, web search it with "Australia" and the trade. If a real business uses it, pick another. Never use the name of any real hotel, restaurant, venue or trade business.
- Use only industries the block kit supports (see `docs/BLOCKS.md`): cafes, bakeries, restaurants (the cafe kit), plumbers, electricians, other trades (the trades kit), motels, B&Bs, caravan parks, small hotels (the booking kit). For a new industry, write it in the PR body under "Needs a new kit" instead of forcing it.
- Real suburbs are fine (Brunswick East, Port Melbourne). Real street addresses are not.
- Phone numbers only from the ACMA fiction range (0491 570 006, 0491 570 156 to 159, 0491 570 110, 0491 570 313, 0491 570 737). Licence numbers: "12345".
- The "before" problems must be things real small-business sites actually do: photo sliders, PDF menus, hidden phone numbers, stock photos, long forms, booking engines that drop the dates, slow loading, no prices, pop-ups. Do not invent absurd problems to make the fix look better.
- The "after" fixes must be things Pryce would actually build.
- Four items a side at most. Each item title fits on one line where possible (about 24 characters), the body on two lines.
- Photos: reuse `assets/photos/` where they fit, but not the same photo two weeks running. To add one:
  1. Find it on unsplash.com with web search or web fetch (the shell cannot reach Unsplash). Unsplash License only, no people's faces as the main subject, nothing with a real business name or logo in shot.
  2. Add `"<kit>/<short-name>.jpg": "https://images.unsplash.com/photo-...?fm=jpg&q=82&w=1400"` to `assets/photos/manifest.json`.
  3. Commit, push the branch and open the PR as a draft early. Within about two minutes the Render preview workflow commits a 400 px preview of each new photo to the branch ("Photo previews for new manifest entries [skip ci]"; it starts no new preview run, the earlier run already used the full-size photos).
  4. `git pull`, look at each preview yourself, drop any that do not fit, then render.

## How-to posts (Graham, 18 Dec 2026)

Graham found some redesign posts too hard to follow ("even I got confused reading it"), so each week also tests simpler ideas. Two of the three `stat-carousel` slots are plain how-tos, one is a data post, until the results say otherwise.

- One everyday owner question per post, in the hook: "How to make your website load faster on a phone.", "How to keep people on your site longer." Other good ones: how to get more calls from your website, how to show up on Google Maps, how to write a homepage first line, how to take a booking at 9 pm, how to make your phone number tappable, how to check your site on a phone.
- Cover: `coverKicker` "How to, in plain English", `coverStat.value` the number of steps ("3"), its label one plain sentence (a study number in it is fine, it is fact-checked).
- Slides: one `list` with three fixes (a short title and one sentence each, no jargon), one `list` "Then check it" (three checks the owner can do on their phone tonight), then a call to action (`save`, or Comment SPEED/AUDIT).
- Caption: the three fixes as a numbered list, so it still works without swiping.
- Nothing an owner needs a developer for. If a tip needs a word like "LCP", "cache" or "lazy-load", rewrite it in plain words or drop it.
- Don't repeat a how-to topic within a month.

Redesign posts stay, but keep them simple too: one problem a stranger understands in one read. No times, date ranges or rules to work out in the hook ("New Year's is phone only, 9 to 4" was too much; "New Year's guests can't book online" is the same idea, said once).

## List posts (Graham, 19 Dec 2026)

Graham sent a carousel that did very well ("100 things to install...") and asked for it as a format: "100 of x to do to your website, 10 of x to get da da da." It is `list-carousel` (docs/FORMATS.md). We copy the structure only: a big count on the cover over a dense wall of pictures, then batches of numbered items, then a comment word. Never the words, look or pictures of anyone else's post.

- **When to use it.** When the idea is "everything on one page" for one kind of owner: "25 things to fix on your motel website", "15 things your website needs to win the call" (tradies), "10 things to check before the school holidays". One reader per list, named in `data.audience`. It takes one of the week's how-to carousel slots; one list a week at most until the numbers say more.
- **Every item is true advice the owner can act on.** Written for a 55-year-old owner with their phone in their hand: show a price on the first screen, a Book button that books, a phone number that rings when tapped, your own photos, opening hours, the suburbs you go to. If an item needs a developer or a word like "SEO", "CTA" or "above the fold", rewrite it in plain words or drop it. Nothing that is only an opinion about looks.
- **No made-up numbers.** List items carry no statistics, percentages or dollar figures: nothing fact-checks a list, so numbers stay in the data posts. The only number is the count.
- **The count in the title equals the items shown.** Count them. The render fails if they differ. Pick the count the content fills honestly: 25 good items beat 40 padded ones. 3 to 6 items a slide (5 reads best), 8 item slides at most.
- **Plain words, short.** Name: a clear imperative or a thing, 5 words at most ("Keep their dates"). Line: one full sentence or two short ones, 12 words at most, saying why or how ("Never make a guest type the same dates in twice."). The whole item slide stays under 60 words (WRITER.md "Carousel method"), so with 5 items aim for a name of about 3 words and a line of about 8; with 3 or 4 items the 12-word line fits. Australian spelling, no em dashes.
- **Group them** under titles a stranger understands ("Your first screen", "Booking", "Questions guests ask"), most important first, so the first item slide already pays off the cover.
- **Show the websites.** The cover names at least 4 screens of the reader's kind of business. Give most items a `visual` that shows the thing itself (the price on a booking card, the Call button), and an icon where no screen shows it. At least half the item slides must show a website. Look at every crop: a window that shows the wrong part of the page is worse than an icon; move it with `at`.
- **Caption:** the reader and the title first, then the groups as short lines so it works without swiping, then the ask: "Comment AUDIT, or go to prycedigital.com/audit". Only comment words that are live (config/comment-automations.json). There is no "comment for the full list" download yet, so never promise one.
- Hooks: write the five as different counts and promises ("25 things to fix", "The 10 things guests look for first") and score them as usual.

## Data posts

- Every number comes from `data/lighthouse-2026.json`. The render fails if a number is not in it. Put the source line in `sources`.
- Respect the caveats in `data/README.md`: lab test wording, medians, groups of 80 plus.
- Good angles: one industry against the median, platform comparisons, the lab vs real-visitor gap, how many sites take over 4 or 10 seconds, best and worst industries, a state comparison, page weight.
- One idea per post. With `"design": 2` the cover is `data.hook` with `data.coverStat` as the big number (`data.cover`: layout `number` or `type`, bg per the rotation). The cover needs tension or a surprise aimed at owners ("We tested 12,621 small-business websites. Not one industry averaged a pass on Google's speed test."), never a bare average ("70 out of 100") or a question any blog could ask. Add one alt text for the cover.
- The cover's big number (`data.coverStat.value`) is the RESULT, never the sample size: "0" industries passed, "2 in 3" sites fell short, not "12,621" sites tested. Keep it short and whole so it reads as a thumbnail: no decimals ("63.1%" becomes "2 in 3", with the exact figure in the label). Only round to a fraction when it's honest, and say "nearly" or "over" in the label when it isn't exact. The render warns on decimals or long numbers.
- Every percentage says "of what" ("63.1% of sites fell short of Google's accessibility mark", not "63.1% fell short"). Lead with the failing side when that's the story, and don't lead with a number where most sites passed.
- Rankings people can find themselves in ("Where does yours rank?") get saved and shared: list every industry with 80 or more sites across the bar slides, and don't highlight one without saying why.
- Last slide is `{ "type": "cta", "cta": "save" }`.

## Type (Graham, 8 Dec 2026: "punch, then editorial")

The kit sets the fonts; the writer's job is to write words that suit them.

- **Big Shoulders Display 800, upper case:** what is read in the feed. Cover hooks, stat numbers, list numbers, the link. It is condensed and loud, so a cover hook can run to about 50 characters and still sit in three or four lines. Write it as a spoken sentence; the caps are styling, never type it in caps in the spec.
- **Gloock 400 (serif):** what is read after the swipe. Slide headlines, the closing line, the share line, and the "Website redesign" label. It reads as an editor talking, so these lines should sound calm and specific ("Start again, please."), not shouty.
- **Geist:** everything else (kickers, item titles, body, captions on slides).
- Caps hooks: about 6 words, never more than 9. Upper case gets hard to read past that (outside audit, 8 Dec).
- The serif never goes below 72px, and never on small labels: it is thin, and on black it breaks up.
- No tracked mono caps anywhere (no "PRYCE DIGITAL", "01 / 06", "SWIPE →"). Three type styles only.
- Never mix the two display faces in one line, never set body copy in either, and never add a fourth font.
- The website uses the same pairing. Colours, type settings, texture and motion for posts are in docs/BRAND.md (values in config/brand.json); read it before changing how anything looks.

## Words

- Plain and direct. Short sentences. No jargon on slides (no "LCP", say "time to show the main content"). No hype, no "game-changer", no emojis on slides.
- Australian spelling. No em dashes, use commas or full stops.
- Hooks are blunt statements of what a business owner is losing, in their words, with a number where the repo has one: "13 of 15 motel sites show no price.", "You're losing step-free bookings." The full rules are in `docs/HOOKS.md`.
- **Search-first captions (Graham, 20 Dec 2026; applies to new posts from the week of 11 Jan).** Instagram search reads captions, and Google can show public posts from business accounts, but it matches words, not length. The caption's first line uses the plain words an owner would search ("motel website", "caravan park booking page", "plumber website"), not a teaser. Length: Reels 30 to 90 words, carousels under 60 words, 3 to 5 hashtags that name the business type. Socialinsider (28.6m posts, Jan to Sep 2026) found captions over 90 words did worst on every format, which is why medium is the default.
- **Long caption test.** Graham chose to test long captions too: 5 posts a week (Instagram and Facebook only, spread across formats and funnel levels) get a 150 to 250 word caption: the search line, then a short useful piece the post can't fit (steps, a checklist, why it matters), then the usual ending. Tag every new spec `"experiment": {..., "caption": "long"}` or `"caption": "medium"` so the weekly review can compare reach and saves. Same rules as every caption: plain full sentences, no made-up numbers, no pitch on top-of-funnel posts.
- Captions: the carousel and the video of the same business get different captions. Carousel (Instagram): open with the owner's loss, then 2 or 3 short paragraphs (the typical old site, what we changed), then the call to action, then hashtags. Video (Instagram Reel, TikTok): one or two lines, a question to the owner ("Would your website pass the Saturday-leak test?"), then hashtags. YouTube title under 70 characters, aimed at owners ("Cabin park owners: why dog owners book you on Booking.com"). LinkedIn plain text in Graham's voice when it returns.
- Hashtags: owner-intent only, never the customer's interest (no #dogfriendly, #accessibletravel, #glutenfree, #travel). Instagram 5, TikTok 3. Pick from #smallbusinessowner #webdesign plus the industry: #guesthouseowner #bnbowner #accommodationmarketing #holidayparkowner #caravanparkowner #tourismbusiness #hospitalitymarketing #cafeowner #restaurantowner #tradiebusiness #roofingbusiness #plumbingbusiness #electricalcontractor #australianbusiness.
- No "concept", "fictional business" or "not a client project" disclaimer in captions, slides or videos (Graham, 8 Dec 2026: nobody is confused by it). The businesses are still invented, and the never-real-businesses rules above still apply.
- Call to action: Instagram and TikTok can't open a link in a post, so say "Free homepage review, link in bio." (slides use the `bio` preset, stat posts `save`). If docs/COMMENTS.md says the comment replies are on, use `"cta": "comment"` on about half the posts and say "Comment AUDIT" in the caption. The redesign decks' last slide already leads with the share line. prycedigital.com/book only in YouTube descriptions and LinkedIn. Never promise prices or timelines in captions.

## Never

- No real businesses in a negative light, no screenshots of real sites, no competitor names.
- No testimonials, ratings, review counts or client results.
- No numbers that are not in the data bank.
- Never merge the PR, never edit the publish workflow, never touch `published` fields.
- No one on camera: no face, no talking head, no "some bloke" selfie video (Graham, 8 Dec: Pryce is a premium brand, and premium brands only show people when it's very high quality). The realism comes from the craft: rendered phones, real photos, texture, believable copy.
- No placeholder details on screens: no "Lic. 12345", no lorem, no Nov dates in December. Every licence, date, price and number on a phone screen must read as real at a glance.
- Accommodation and trades only. No cafés, pizza shops or office industries (Graham, 8 Dec).

## Formats wanted (build these next, in a Claude Code session)

Built since this list began (FORMATS.md has each one): the list post (`list-carousel`, "25 things to fix on your motel website"), the number flash (`scene-video`, `data.scene: "flash"`; the playbook's `stat-flash`), the booking walk (`race-video`, `data.mode: "walk"`; the playbook's `booking-walk`), the speed race (`race-video`) and the kinetic, chat, receipt and lock scenes (`scene-video`).

Still to build, ranked by the 19 Dec 2026 research (docs/PLAYBOOK.md):
- `answer-video`: one question an owner would search ("Is Booking.com worth it for a small motel?"), answered in 15 seconds with one sum or one step on screen.
- `spot-the-problem`: a before screen shown for 3 seconds with "what's wrong here?", then the answer.
- `split-frame`: an animated sum or step list in the top half, the phone in the bottom half, a two or three word caption at the seam with one word highlighted, a new labelled step every 2.5 to 3 seconds, and the comment word typed on screen at the end (docs/HOOKS.md, structures 7 and 8).
- `checklist-carousel`: five checks an owner can do on their own phone, written to be sent to whoever runs their website.
- A `story-video` take on the data posts (one number, a guest or owner reacting to it).
