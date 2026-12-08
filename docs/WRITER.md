# Weekly writer brief

This is the instruction file for the weekly writing run (a scheduled Claude task, or Graham in a Claude Code session). The run drafts next week's posts as spec files, renders them, and opens one pull request. Graham approves by merging. Nothing is ever posted from a branch.

## The run, step by step

1. Clone `gsissons2/pryce-content`, create branch `week/<YYYY-MM-DD>` (the Monday the batch starts).
2. Read `docs/SPEC.md`, `docs/FORMATS.md`, `docs/BLOCKS.md`, `data/README.md`, and the last 4 weeks of `queue/` so nothing repeats (same business type two weeks in a row, same stat angle within a month).
3. If `data/performance.json` exists, weight next week's mix toward the formats and topics with the best saves, shares and watch time. Never drop a format entirely on one bad week.
4. Write the specs for the week (mix below) into `queue/`.
5. If you need new photos, get them first (see Photos below). Then run `python engine/render.py queue/<new files> --out out/`. Fix every error and every warning by editing the spec, never the templates. Re-render until clean.
6. Look at every rendered slide and the video cover frames yourself. If anything looks wrong (marker on top of text, awkward line break, photo that does not fit the business), fix it.
7. Commit the specs (not `out/`), push the branch, open a PR titled `Posts for week of <date>` (or mark the draft ready). The PR body is a table: date, time, platforms, format, hook. The render-preview workflow adds the images.
8. Stop. Do not merge.

## Weekly mix (start here, adjust with data)

| Per week | What | Becomes |
|---|---|---|
| 4 | Redesigns (invented business) | 4 `redesign-carousel` + 4 `story-video` |
| 3 | Data posts from the study | 3 `stat-carousel` (no video) |

That is 7 carousels and 4 videos a week. Videos are `story-video` only (Graham, 7 Dec 2026): do not write `redesign-video` or `stat-video` any more, they are too fast to read and have no voice. Put the 4 videos on Mon, Tue, Thu, Sat. Daily slots (Melbourne time):

| Platform | Carousels | Videos |
|---|---|---|
| Instagram | 1 a day, 19:00 | 12:30 on video days (Reel) |
| TikTok | 1 a day, 19:30 (photo post) | 12:45 on video days |
| YouTube | none | 18:00 on video days (Short) |
| LinkedIn | paused, schedule nothing | paused, schedule nothing |

LinkedIn is paused (Graham, 7 Dec 2026) until posting moves to the Pryce Digital company page: no `linkedin` key in any schedule or captions. When it returns, it caps at 5 posts a week (more cuts reach). Raise video volume only when a new video format is added (see "Formats wanted" below), not by repeating the same video.

## Story videos

The video for each redesign is a `story-video` (spec in `docs/FORMATS.md`), using the same before and after screens as its carousel. Example: `queue/examples/tidewhistle-story.json`.

- Write it as a guest on their phone, in first person, at a real moment ("Two kids, one kelpie, and I NEED a cabin"). Not a presenter explaining a redesign.
- The hook beat must make it plain we're looking at a website, in the guest's own voice: "Two kids, one kelpie... and this cabin's website won't say if dogs are okay." The banner says "Website redesign" from the first frame; the voice backs it up in the first two seconds.
- 6 to 8 beats: hook, 3 or 4 before beats, 2 after beats, end. Aim for 18 to 25 seconds. Graham found anything slower made him want to scroll.
- On-screen `text`: 6 words at most, must make sense with the sound off.
- Spoken `vo`: short, quick, its own words, never the screen read out. Australian, casual ("Yeah... nah."). Direct it with audio tags as FORMATS.md describes, at the level of the example: expressive, not over the top.
- `focus` the block the line is about on most before and after beats; `tap` where the guest would tap.
- The voice is Emma on Eleven v4 (the code default). Don't set `data.voice` in weekly specs.
- No "concept", "fictional" or "not a client project" wording anywhere, the same as the carousel.

## Redesigns

- **At first glance it must be obvious the post is a website redesign** (Graham, 8 Dec 2026). Design 2 puts a "Website redesign · Before → After" banner on the cover and on the video's opening, and labels the phones "Old site" and "Redesign". Your words have to do the rest: `hookSub` names the kind of business and says website or homepage ("This guesthouse's website never says. Here's our redesign."), and the story video's hook line says it's a website within the first two seconds (see Story videos). Don't open with a line that could be about anything else.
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

## Data posts

- Every number comes from `data/lighthouse-2026.json`. The render fails if a number is not in it. Put the source line in `sources`.
- Respect the caveats in `data/README.md`: lab test wording, medians, groups of 80 plus.
- Good angles: one industry against the median, platform comparisons, the lab vs real-visitor gap, how many sites take over 4 or 10 seconds, best and worst industries, a state comparison, page weight.
- One idea per post. With `"design": 2` the cover is `data.hook` on a full blue slide, so write the hook as a question or tension the number answers, and add one alt text for the cover. The first slide in `data.slides` carries the hook number. Last slide is the call to action.

## Words

- Plain and direct. Short sentences. No jargon on slides (no "LCP", say "time to show the main content"). No hype, no "game-changer", no emojis on slides.
- Australian spelling. No em dashes, use commas or full stops.
- Hooks are questions or blunt statements a business owner would stop for: "Is this café open right now?", "11 seconds."
- Captions: Instagram 2 to 4 short paragraphs, then 4 or 5 hashtags. TikTok one or two lines, 3 hashtags. LinkedIn plain text in Graham's voice, first person is fine, no hashtags needed. YouTube title under 70 characters.
- No "concept", "fictional business" or "not a client project" disclaimer in captions, slides or videos (Graham, 8 Dec 2026: nobody is confused by it). The businesses are still invented, and the never-real-businesses rules above still apply.
- The call to action is the free review at prycedigital.com/book. Never promise prices or timelines in captions.

## Never

- No real businesses in a negative light, no screenshots of real sites, no competitor names.
- No testimonials, ratings, review counts or client results.
- No numbers that are not in the data bank.
- Never merge the PR, never edit the publish workflow, never touch `published` fields.

## Formats wanted (build these next, in a Claude Code session)

- `stat-flash`: a 6 to 8 second single-number video for TikTok and Shorts volume.
- `spot-the-problem`: a before screen shown for 3 seconds with "what's wrong here?", then the answer.
- A `story-video` take on the data posts (one number, a guest or owner reacting to it).
