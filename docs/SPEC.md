# Post spec format

Every post is one JSON file in `queue/`. File name: `YYYY-MM-DD-<slug>.json` (the date is the first publish day).

Merging a spec into `main` is the approval. The publisher only ever posts specs that are on `main`.

```json
{
  "id": "2026-11-17-fernleaf-cafe",
  "format": "redesign-carousel",
  "schedule": {
    "instagram": "2026-11-17T19:00:00+11:00",
    "tiktok": "2026-11-17T19:30:00+11:00",
    "linkedin": "2026-11-18T08:15:00+11:00"
  },
  "captions": {
    "instagram": "Caption text. Hashtags at the end.",
    "tiktok": "Caption text.",
    "youtube": { "title": "Max 100 chars", "description": "Text" },
    "linkedin": "Post text."
  },
  "design": 2,
  "alt": ["Alt text for slide 1", "..."],
  "sources": ["Only for stat posts: where every number comes from"],
  "data": { "...": "format-specific, see below" },
  "published": {}
}
```

- `design`: set to 2 on every new spec (see `docs/FORMATS.md`, Design 2). One alt text per slide.
- `schedule`: one ISO time per platform. A platform that is missing is skipped. YouTube only takes video formats.
- `remixOf`: optional, the id of the winning post this one remixes (WRITER.md "Remix and swipe").
- `variantOf`: optional, the id of the post this one is a hook variant of: the same idea posted again at least 3 days later with a different opening line, a different first picture and a different style family. Always the id of the FIRST edit, also on a second variant. The weekly review (`publish/review.py`) lists each idea's edits together under "Hook variants" and names the winning hook; `engine/mix.py` warns if a variant repeats the script. A new caption on the same video is not a variant.
- `hooks`: optional, the candidate hooks written for this post with their rubric scores out of 10 (docs/HOOKS.md, "Write five, ship the best two"): `[{"text": "Why $60 of your $400 weekend never reaches you.", "score": 9, "picked": true}, {"text": "...", "score": 8, "runnerUp": true}, ...]`. Exactly one has `"picked": true` and its text is the hook the post opens on; `"runnerUp": true` marks the one that ships later as the `variantOf` edit (without it, the next highest score is shown as the runner-up). Nothing is rendered or posted from this list. The PR preview shows it as a table, and the pre-post check notes when there are fewer than five, none or several picked, or a higher score left unpicked.
- `idea`: the id of the idea in `data/ideas.json` this post comes from (WRITER.md "Funnel levels and the idea bank"). `engine/ideas.py sync` marks the idea scheduled, then posted.
- `funnel`: required from 22 Dec 2026 (`engine/mix.py` warns without it), `"top"` for a top of funnel post (WRITER.md "Top of funnel posts"): a broad website topic for any business owner, no pitch, ending on save or follow. The pre-post check then does not take points for a missing "Comment WORD" ask. Left out, the post is treated as before.
- `account`: optional, `"motels"`, `"parks"` or `"trades"` for a lane account's post (WRITER.md "Lane accounts"). Absent means the main account. A lane spec lives in `queue/lanes/<lane>/` and the folder and `account` must agree, or it is not posted anywhere. It only ever goes to the ids `config/accounts.json` lists for that lane, and waits while they are empty.
- `experiment`: optional, what this post is testing: `{"breadth": "niche", "topic": "<slug>", "hookShape": "question"}`.
- `movedFrom`: optional, on a lane post that was moved from the main queue: the id it had there. It is not posted while a spec with that id is still in `queue/`.
- `data.location`: optional, carousels only. A key into `config/locations.json` (`"melbourne"`, the default when it is left out) whose Facebook place id the publisher sends as the Instagram carousel's `location_id`. `false` posts without a location. An unknown key falls back to Melbourne with a warning, and if Instagram refuses the location the carousel posts once more without it (a warning in the run, never a failed post). The businesses are invented, so leave it out: posts are tagged Melbourne, where the studio is. Only real places with a verified id go in that file.
- `instagramGrid`: optional, `false` keeps a video's Reel off the profile grid (Reels tab only). Set it on every short video.
- `prepostOverride`: optional, a reason to post even though the pre-post check scored under its hold line (`engine/prepost.py`). Use it rarely and say why.
- `published`: written by the publisher, never by hand. Shape: `{ "instagram": { "id": "...", "url": "...", "at": "ISO time" } }`. A platform listed here is never posted again. When the spec asked for a Trial Reel (`data.trialReel`), the Instagram entry also has `"trial": "on"` (posted as a Trial Reel) or `"trial": "refused"` (Instagram refused the trial, so it went out once as a normal Reel off the grid); the daily report shows which.
- `failed`: written by the publisher on error, never by hand except to delete it for a retry. Shape: `{ "linkedin": { "at": "...", "error": "...", "history": [ { "at": "...", "error": "..." } ], "gave_up": true } }`. `at` and `error` are the latest failure, `history` has one entry per failure, and `gave_up` appears when it stops. It retries on the next run up to 3 failures, then stops and opens an issue. Errors that retrying cannot fix, or where it cannot tell whether the post went live, give up at once.

## Formats

| format | outputs | platforms |
|---|---|---|
| `redesign-carousel` | `slide-01.jpg` to `slide-05.jpg`, or to `slide-06.jpg` with `"design": 2` (1080×1440, 3:4), `carousel.pdf` | instagram, tiktok (photo post), linkedin (PDF) |
| `stat-carousel` | `slide-NN.jpg` (1080×1440, 3:4), `carousel.pdf` | instagram, tiktok, linkedin |
| `list-carousel` | `slide-NN.jpg` (1080×1440, 3:4, a cover, one slide per group, a last slide: 10 at most), `carousel.pdf` | instagram, facebook, tiktok, linkedin |
| `redesign-video` | `video.mp4` (1080×1920, H.264, AAC silent track), `cover.jpg` | instagram (Reel), tiktok, youtube (Short), linkedin |
| `stat-video` | `video.mp4`, `cover.jpg` | instagram, tiktok, youtube, linkedin |
| `story-video` | `video.mp4` (with voice), `cover.jpg` | instagram (Reel), facebook, tiktok, youtube (Short) |
| `race-video` | `video.mp4` (with voice and sound effects), `cover.jpg` | instagram (Reel), facebook, tiktok, youtube (Short) |
| `scene-video` | `video.mp4` (with voice and sound effects), `cover.jpg` | instagram (Reel), facebook, tiktok, youtube (Short) |

Render: `python engine/render.py queue/<file>.json --out out/` writes `out/<id>/...` and `out/<id>/checks.json`. Exit code is non-zero when a layout check fails (text overflow, missing image, missing label).

## `redesign-carousel` and `redesign-video` data

```json
{
  "business": "Fernleaf Café",
  "post": "06",
  "hook": "Is this café open right now?",
  "hookSub": "Its homepage won't tell you. Here's how we'd fix it.",
  "before": {
    "screen": "screens/fernleaf-before.json",
    "title": "Pretty. No answers.",
    "stat": "Hours: bottom of the page",
    "items": [
      { "title": "Photos fill the screen", "body": "Five slides to swipe before anything useful.", "mark": "slider" }
    ]
  },
  "after": { "screen": "screens/fernleaf-after.json", "title": "...", "stat": "...", "items": [] },
  "cta": "review"
}
```

`mark` names a block id in the phone screen. The renderer measures that block and pins the numbered marker to it, so markers never need coordinates. Leave `mark` out for a problem that is an absence (for example "no licence number").

Phone screens live in `screens/*.json` and are built from the block kit in `engine/kit/blocks.js`. See `docs/BLOCKS.md`.

## `stat-carousel` and `stat-video` data

See `docs/FORMATS.md`. Every number on a stat post must appear in `sources`.

## `list-carousel` data

A numbered list: "25 things to fix on your motel website". Full field list in `docs/FORMATS.md` ("list-carousel"), rules for the words in `docs/WRITER.md` ("List posts"). Examples: `queue/examples/list-motel-website.json`, `queue/examples/list-tradie-website.json`.

```json
"data": {
  "audience": "Motel owners",
  "hook": "25 things to fix on your motel website",
  "footer": "Save this. Check yours tonight.",
  "cover": { "bg": "ink", "screens": ["wattlecreek-after", "reedmoor-after", "kelpwater-after", "pennycress-after"] },
  "groups": [
    { "title": "Your first screen", "items": [
      { "name": "Show a price", "why": "Put a nightly rate on the first screen, before any scrolling.",
        "visual": { "screen": "wattlecreek-after", "focus": "booking", "at": [0.5, 0.62] } },
      { "name": "A number you can tap", "why": "On a phone, tapping it should start the call.", "visual": { "icon": "phone" } }
    ] }
  ],
  "cta": { "headline": "Comment AUDIT.", "url": "prycedigital.com/audit" }
}
```

`hook` starts with the count and the count equals the items shown. 3 to 6 items a group, 8 groups at most. Screens are named without folder or `.json`; `focus` is a block id in that screen. `cta` can be left out. To end on a free line with no comment word and no link box: `"cta": {"mode": "save", "headline": "Save this. Check your own website tonight.", "sub": "Follow for more plain website tips."}`.

## `race-video` data

Two phones side by side run the same booking: the usual site on the left, the redesign on the right. Full field list in `docs/FORMATS.md` ("race-video"). Examples: `queue/examples/race-thistlewick.json` (the race, with a clock) and `queue/examples/walk-thistlewick.json` (`"mode": "walk"`, with tap counters).

```json
{
  "mode": "walk",
  "business": "Thistlewick Homestead",
  "before": { "screen": "screens/thistlewick-before.json" },
  "after": { "screen": "screens/thistlewick-after.json" },
  "clock": "22:40", "clockSec": 3,
  "labels": { "left": "Enquiry form", "right": "Book now" },
  "done": { "left": "✕ Gone to Booking.com", "right": "✓ Booked direct" },
  "voice": { "oneTake": true },
  "beats": [
    { "focus": "both", "text": "Same guest. Two websites.", "vo": "[urgent] Ten forty at night. Same guest. Two websites.",
      "left": [ { "tap": "form", "at": 0.6 } ], "right": [ { "tap": "dates", "at": 0.9 } ] }
  ],
  "sheets": { "left": { "kind": "web", "title": "...", "sub": "...", "button": "OK" }, "right": { "kind": "booked", "title": "...", "sub": "..." } },
  "lost": { "title": "Booked on Booking.com", "sub": "$400 stay · $60 commission" },
  "cta": { "word": "DATES", "kicker": "Which one is yours?", "sub": "One line under the pill." }
}
```

## `scene-video` data

One format, several style families picked by `data.scene`: `kinetic`, `chat`, `receipt`, `lock`, `flash`. No phone screens needed. Full field list in `docs/FORMATS.md` ("scene-video"). Examples: `queue/examples/scene-*.json` and `queue/examples/flash-four-seconds.json`.

```json
{
  "scene": "receipt",
  "voice": { "oneTake": true },
  "receipt": { "title": "Booking statement", "sub": "Verandah Room · Fri 15 to Sun 17 Jan" },
  "beats": [
    { "text": "Your $400 weekend. Itemised.", "vo": "[dry] Here's your four hundred dollar weekend. Itemised.",
      "lines": [ { "l": "2 nights x $200", "r": "$400.00" } ] },
    { "text": "", "vo": "[warm] Want to keep more of it? Comment AUDIT." }
  ],
  "cta": { "word": "AUDIT", "kicker": "Want to keep more of it?", "sub": "One line under the pill." }
}
```

The number flash has no beats (and needs top-level `sources`, like a stat post):

```json
{
  "scene": "flash", "tone": "problem", "bg": "ink", "secs": 7,
  "flash": {
    "kicker": "We tested 12,621 websites",
    "hook": "Your website is probably this slow.",
    "qualifier": "Nearly", "value": "3 in 4", "share": 74.3,
    "line": "small-business sites took over 4 seconds to load on a phone.",
    "source": "Pryce Digital study, 12,621 Australian sites, Google's lab test, 2026. Exact figure: 74.3%."
  },
  "vo": "[dry] Nearly three in four small-business websites took over four seconds to load on a phone."
}
```

## `data.audience` and `data.phone`

Every post sets `data.audience` ("Motel owners", "Tradies"): the reader, shown as a label before anything else. Kinetic, flash and receipt videos set `data.phone` (`{"screen": "<screens/ name>", "focus": "<block id or 0..1>", "side": "right"}`) so a website is on screen. Details in docs/FORMATS.md, "Audience label and phone".

## Rules every spec must follow

- Businesses in redesign posts are fictional. No real business names, logos, phone numbers or addresses. Phone numbers use the ACMA fiction range (0491 570 006, 0491 570 156 to 0491 570 159, 0491 570 110, 0491 570 313, 0491 570 737).
- No "concept / not a client project" label on slides, videos or captions (removed 8 Dec 2026 at Graham's request).
- No made-up statistics. Stat posts only use numbers from Pryce's own dataset or a cited source.
- No reviews, testimonials or client results that did not happen.
