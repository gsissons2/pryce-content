# Formats

## Design 2 (December 2026): use it for every new spec

Put `"design": 2` at the top level of every new carousel and story-video spec. Since 20 Dec 2026 a spec without it also renders as design 2 with the brand blue: the old yellow look is retired (docs/BRAND.md). Design 2 uses the brand blue (Pantone 2905 C, `#8DC8E8`), amber for problems, and full blue slides for the moments that matter. Never mix design 1 and design 2 posts in the same week.

### Covers: vary them (Graham, 8 Dec 2026)

Every post shouldn't look like the same template, or people think they've seen it and nothing catches the eye on the profile grid. The cover (slide 1, the grid tile) has a layout and a background, set per spec in `data.cover`:

| `layout` (redesign) | What it is |
|---|---|
| `phone` (default) | Hook on top, one big straight phone of the usual homepage, problem ringed |
| `tilt` | Hook on top, a bigger phone angled about 8°, bleeding off the bottom |
| `pair` | Hook on top, the usual homepage and the redesign side by side, both angled, problem and fix ringed |
| `crop` | One huge crop of the problem block up top, hook at the bottom (the grid's text sits low for once) |
| `type` | The hook very big, a small phone peeking in from the bottom right (blue by default) |

Stat covers take `layout` `number` (default: the big number, then the hook) or `type` (the hook very big, the number in a strip at the foot).

`bg`: `ink` (black, the default), `blue` (Pantone 2905 C), `paper` (warm off-white `#F4F1EA`), `amber` (`#F5B841`, the brand's warning colour; ink text, ink rings). All four are brand colours, so a week still reads as Pryce. Stat covers default to `blue`.

`mark`: which block of the usual homepage the cover shows (header, mid-page, booking card...), default the Up close problem. Vary it too.

Rotation rules (checked by `python engine/grid.py <specs> --render`, and shown in every PR preview and Telegram batch as a mock Instagram grid):
- Neighbouring Instagram posts never share a cover layout or a background.
- No layout repeats within any three posts in a row.
- Posts three apart sit on top of each other in the 3-column grid, so they never share a background either.
- Posts 4 apart never share a background; the same business never twice within 6 posts; at most 1 video in any 3 posts; a business's carousel and video at least 2 days apart.
- Video covers count as layout `video`; their background is measured from the rendered cover (each pixel votes for the nearest brand colour, anything dark is ink).
- `"instagramGrid": false` on a story-video keeps its Reel off the profile grid (Reels tab only); the grid check then ignores it.
- `"data": {"trialReel": true}` posts the Reel as an Instagram Trial Reel (shown to non-followers first; Instagram shares it with followers if it performs, `SS_PERFORMANCE`). `"MANUAL"` leaves sharing to us. Trial Reels never appear on the grid.

Design 2 story videos get a designed Reel cover (`cover.jpg`, used as the Instagram cover): a solid band (`data.cover.bg`, default ink) with a big "Website redesign" pill and the hook beat's line (or `data.cover.text`), over a dimmed screenshot of the `closeup.before` block, ringed in amber. The logo and header stay hidden under the band. `data.cover.pill` replaces the words in the pill (default "Website redesign"); the small tag over the opening hook and the top bar are `data.look.hookTag` and `data.look.barText`.

Stat covers: `data.coverStat.value` is the result, short and whole ("0", "2 in 3"), never the sample size or a decimal; the render warns otherwise.

`redesign-carousel` with design 2 has **6 slides**, so it needs 6 `alt` texts:
1. Cover: a full-width "Website redesign · Before → After" banner, the owner-facing `hook` (45 characters at most, 3 lines at 78 px), `hookSub` (the customer moment, 2 lines; the `pair` and `type` layouts leave it out, so the hook must work alone), and the layout and background from `data.cover` (above).
2. Up close: the before and after blocks from `data.closeup`, magnified, as a pull quote. `data.closeup: { "before": <index of a before item>, "after": <index of the after item that fixes it>, "title": "headline" }` (indexes count from 0, the item must have a `mark`). Pick the pair where the difference is obvious at a glance. Required: without it the render warns. `closeup.kicker` replaces the small "Up close" label.
3. Old site: phone with amber numbered markers and the problems.
4. Redesign: phone with blue numbered markers and the fixes.
5. Side by side with the two stats.
6. Call to action on a full blue slide. With `data.share` (every redesign deck), the share line IS the headline under a "Know one?" kicker, the sub becomes "Want yours checked? It’s free, in plain English, no obligation." so "link in bio" appears once, in the box (wording per CTA preset, or the preset's `shareSub`), and the booking box stays. The render warns without `data.share`. Up to 4 lines at 72px: keep it under about 60 characters.

Call-to-action presets (`data.cta`, or a `{ "type": "cta", "cta": ... }` stat slide): `bio` ("Free homepage review", link in bio, the default for redesigns), `save` ("Save this. Check your site tonight.", the default for stat posts), `comment` ("Comment AUDIT.", only once the comment replies are switched on, see docs/COMMENTS.md), `review` (shows prycedigital.com/book, for LinkedIn only), or an object `{kicker, headline, sub, label, url}` for a one-off such as "Send this to a roofer whose number you can't tap." Instagram and TikTok can't open a link in a post, so never end those on a bare URL.

`stat-carousel` with design 2 gets a **cover slide** from `data.hook` (blue unless `data.cover.bg` says otherwise), so it has one more slide (and alt text) than `data.slides`. Optional `data.coverStat: {value, label}` puts a big number above the hook (use it), `data.coverKicker` (default "From our study"), `data.hookSub`. The cover must carry tension or a surprise, never an average on its own ("Not one industry averaged a pass on Google's speed test", not "Whose websites score best?"). A `percent` slide becomes a grid of 100 squares. The first `statement` without `facts` goes on a full blue slide. The call to action is blue unless the slide before it is.

`story-video` with design 2:
- Opens cold: 0 to 0.8 s the redesign, pushing in on the `closeup.after` block; then a hard cut (with a low hit on the sound) to the old site's `closeup.before` block, struck through in red with `data.strikeText` (default "This version loses the booking."). Story videos have no items, so give `closeup` as block ids: `{ "before": "facilities", "after": "dogs" }`. The hook beat lasts at least 2.4 s.
- "Website redesign · Before → After" sits above the hook line from the first frame and "Website redesign" stays in the top bar. Beats are labelled "The usual homepage" and "Our redesign". Every beat pushes in slowly so no frame holds still. `tap` can name its own block (`"tap": "book"`) so the thumb lands on the button, not the middle of the card.
- Captions sit lower (y 280) to clear the app's top bar, and the camera keeps focused blocks above y 1400, out of the bottom fifth where TikTok, Reels and Shorts put their buttons. The render warns if a focused block rests lower; zoom in or pick a higher block. Below about y 1460 the picture fades to black, so nothing readable sits under the app buttons.
- `focus` can be a list of block ids: in design 2 that beat becomes hard cuts, one block per cut (equal share of the beat, zoom 1.3, a small push-in per cut), each ringed in amber (7px) with a short amber tag from `tags` (a list, one per block, e.g. "Booking form: no pet option"). The render warns if a montage on the usual homepage has no tags. Single-focus beats can take `tags` as a string.
- A tapped button (`tap` naming a block) is kept above y 1400 so the app's caption band never covers it; the end beat dims the phone under the CTA pill.
- Design 2 leaves 0.45 s after the last spoken word so the loop never clips it.
- No end card: the last beat stays on the redesign with a call-to-action pill (from `data.cta`, use `bio`) and the end beat's `text` as the line on top ("Is yours losing these?").
- Aim for 15 to 20 seconds; the render warns past 20.5 s.

## redesign-carousel / redesign-video
Same `data` for both (see SPEC.md). Carousel: hook, before (numbered problems), after (numbered fixes), side by side, call to action. Video: about 20 seconds, hook, problems one at a time with markers popping on the phone, a wipe to the redesign, fixes one at a time, end card.

## stat-carousel / stat-video
`data.slides` is a list. The last slide should be `{ "type": "cta" }`. `data.footer` is the default source line at the bottom of each slide; any slide can override it with `foot`. The video version animates the same slides (numbers count up, bars grow, dots fill) at about 3 seconds each.

| type | props |
|---|---|
| `bignum` | `kicker`, `value` (e.g. "11"), `unit` (e.g. "seconds."), `body` |
| `statement` | `kicker`, `title`, optional `facts: [{label, value}]` (two-column), optional `body` |
| `bars` | `kicker`, `title`, `bars: [{label, value, highlight}]`, `unit` (e.g. " s"), `max`, optional `marker: {value, note}` (dashed line, e.g. Google's 2.5 s bar) |
| `percent` | `kicker`, `value` ("47.2%"), `body`, `dots` (default 20) |
| `loading` | `title`, `body`, `button`, `status` (illustration of a page still loading) |
| `list` | `kicker`, `title`, `items: [{title, body}]` (up to 3) |
| `cta` | `cta`: "review" (default), "redesign", or a custom `{kicker, headline, sub, label, url}` |

## list-carousel

"25 things to fix on your motel website" (Graham, 19 Dec 2026: "100 of x to do to your website, 10 of x to get da da da"). A numbered list an owner saves and works through. Design 2 only, 1080×1440 (3:4, like every carousel), published as images wherever `stat-carousel` goes. Examples: `queue/examples/list-motel-website.json`, `queue/examples/list-tradie-website.json`. Code: `engine/kit/list.js`.

Slides: a cover, one slide per group, the last slide. Instagram and Facebook take 10 slides, so at most 8 groups.

- **Cover.** The `data.audience` chip, the count in a big coloured pill with the rest of the title beside it, and under it a wall of twelve small phones showing the websites named in `data.cover.screens` (real screens from `screens/`, never text on colour), progress dots and a "Swipe" pill. `data.cover.bg`: `ink` (default), `blue`, `paper`, `amber`.
- **Item slides.** A progress line ("6 to 10 of 25" with a bar, one segment per slide), the group's title in the serif, then 3 to 6 numbered rows. Numbering runs on across the slides. Each row: the number, a short bold name, one plain line, and a small picture on the right.
- **Last slide.** The blue call-to-action card of the other carousels. Left out, it is "Comment AUDIT." with `prycedigital.com/audit` in the box; `data.cta` takes a preset name (`save`, `comment`, `bio`) or an object (`kicker`, `headline`, `sub`, `label`, `url`). With `"mode": "save"` or `"follow"` (`{mode, kicker, headline, sub}`) the slide is that line alone: no comment word and no link box unless you give a `url`. Defaults: "Worth keeping / Save this." and "More like this / Follow for more."

| Field | What it is |
|---|---|
| `data.audience` | The reader, in the chip: "Motel owners", "Tradies" |
| `data.hook` | The whole title, starting with the count: "25 things to fix on your motel website". The count must equal the number of items on the slides (a layout error and a pre-post fix if not). 9 words at most |
| `data.hookSub` | Optional line under the title |
| `data.cover` | `{ "bg": "ink", "screens": ["wattlecreek-after", "reedmoor-after", ...] }`. Name at least 4 screens (they repeat to fill the wall); pick screens of the reader's kind of business |
| `data.groups` | `[{ "title": "Your first screen", "items": [...] }]`. One slide each, 3 to 6 items. A title that fits one line when the slide has 5 or 6 items (about 22 characters) |
| item | `{ "name": "Show a price", "why": "Put a nightly rate on the first screen, before any scrolling.", "visual": {...} }`. `name` 5 words at most and one line; `why` 12 words at most and two lines (three when the slide has 3 or 4 items) |
| item `visual` | Optional. `{ "screen": "wattlecreek-after", "focus": "booking" }` shows that block of that screen in a small window; `"at": [0.5, 0.8]` aims it at a point in the block (x, y from 0 to 1) and `"zoom"` sets the scale (left out, the block's full width shows). Or `{ "icon": "phone" }`: `phone`, `price`, `calendar`, `clock`, `photo`, `pin`, `star`, `search`, `bolt`, `chat`, `check`, `tap`, `lock`, `list`, `words`, `mail`, `car`, `wrench`, `shield`, `map`, `dog`, `bed` |
| `data.footer` | The small note at the foot of each slide ("Save this. Check yours tonight.") |

Checks: a title that doesn't start with the count, a count that isn't the number of items, more than 10 slides, a slide with fewer than 3 or more than 6 items, a name or line that runs past its lines, a slide that runs into the header or footer, an unknown screen, block or icon are errors. A name over 5 words, a line over 12 words, a cover with fewer than 4 screens and a list where fewer than half the item slides show a website are warnings. `engine/prepost.py` scores the same things and also flags a statistic or dollar figure in an item. `python engine/still.py <spec> --at all` renders every slide in a few seconds.

Write `alt` with one entry per slide. On the grid the cover counts as layout `list`.

## story-video
A 9:16 video led by a spoken script. Uses the same `before` and `after` phone screens as a redesign, but the story is told in `data.beats`, one beat per spoken line:

| field | what |
|---|---|
| `show` | `hook`, `before`, `after` or `end`. The after phone wipes in on the first `after` beat. |
| `text` | The on-screen line: the key words of this beat's `vo`, in the order they're said, filler dropped (numbers may be digits). Six words at most. Must work with the sound off. Each 2 to 3 word group appears as the voice says it (word timings from ElevenLabs, `data.voWords`, filled at render); the render warns about any word that isn't spoken. |
| `vo` | The spoken line, said the way a person talks, short and quick. Write it first; the on-screen `text` is lifted from it. Required on every beat. Delivery is directed with [audio tags] at the start of a phrase ([excited], [curious], [sigh], [frustrated], [dry amusement], [warm]), CAPS on the one word to stress, and ... for a beat of hesitation. Pitch it like the Tidewhistle example: one tag on most lines, a second only where the line turns, CAPS on at most two words in the whole script, and middling tags ([annoyed], [sigh]) over extreme ones ([exasperated], [scoffs]). Graham wants it expressive, not flat, and not over the top. |
| `focus` | Optional block id on that beat's screen. The camera moves to it and a ring marks it. |
| `tap` | Optional `true`: a thumb taps the focused block. |
| `zoom` | Optional camera zoom on the focus, default 1.12. |
| `secs` | Optional fixed length. Normally left out. |

`data.voice.oneTake: true` reads the whole script in one request and cuts it per beat, so the voice carries through (keep it to 6 beats; a cut that fails is read on its own).

Timing comes from the voice: each beat lasts as long as its spoken line (plus a short pause) and never less than the on-screen line takes to read (0.6 s + 3 words a second). The voiceover is made by ElevenLabs at render time (`engine/voiceover.py`, secret `ELEVENLABS_API_KEY`, optional variable `ELEVENLABS_VOICE_ID`): Emma on Eleven v4, sped up 1.15x. A spec can override with `data.voice` (`id`, `model`, `stability`, `tempo`). Every clip is kept on the `voice` branch (env `VO_SHARED`, set by the workflows) and looked up there before ElevenLabs is called, so a line is paid for once across every PR and main; `engine/prevoice.py` files takes made ahead of time into the same store. A line that is not saved needs the key; `--silent` renders a local preview with estimated timing. Example: `queue/examples/tidewhistle-story.json`.

## race-video
"Same guest, two websites." Two phones side by side run the same booking at the same moment: the usual site on the left (amber chip), the redesign on the right (blue chip). A live clock ticks above them, a thumb taps and types on both, and the camera moves between them as the voice tells the story. It uses the same `screens/*.json` as a redesign. Design 2 only. Examples: `queue/examples/race-thistlewick.json`, `queue/examples/walk-thistlewick.json`.

| `data` field | what |
|---|---|
| `before.screen`, `after.screen` | The usual site (left) and the redesign (right). |
| `clock`, `clockSec` | Time of day on the clock and both status bars ("22:40"), and the starting seconds. |
| `labels` `{left, right}` | The chips over the phones. `done` `{left, right}`: the chips once each side has finished ("✕ Gone to Booking.com", "✓ Booked direct"). |
| `beats` | One per spoken line: `{text, vo, focus, left: [action], right: [action]}`. |
| `sheets` `{left, right}` | What slides up on a `sheet` action: `{kind: "web", title, sub, button}` (a website pop-up) or `{kind: "booked", title, sub}` (a confirmation with a green tick). |
| `lost` `{title, sub}` | The red stamp on the left phone for a `lost` action. |
| `cta` `{word, kicker, sub}` | The end card: a "Comment WORD" pill with a small line above and one sentence under. The word must be live in `config/comment-automations.json`. Or a free line instead, with no "Comment": `{"mode": "save", "headline": "Save this.", "sub": "Check your own website tonight."}` (`mode` is `save` or `follow`, `kicker` optional; the same fields in scene videos and list carousels). The card only shows on a beat with `"focus": "end"`. |
| `voice` | As story-video; `{"oneTake": true}` reads the script in one go. |
| `mode` | `"walk"` makes it a booking walk (below). Leave out for the race. |

`focus` per beat: `both` (side by side), `left` or `right` (one a little bigger, the other dimmed), `left-big` or `right-big` (one phone fills the frame), `end` (both small under the end card; use it on the last beat).

Actions, each with `at` (seconds from the start of its beat):
- `{"tap": "<block id>"}`: the thumb taps that block.
- `{"type": ["Sarah Mills", "..."], "into": "<block id>", "cps": 15}`: taps each input box in the block in turn and types into it (the block needs at least as many boxes as strings; `cps` is characters a second).
- `{"sheet": true}`: that side's sheet slides up. On the right it marks the booking as done (green chip and glow).
- `{"lost": true}`: left only. The phone greys out and the red stamp lands.

Rules: every beat needs `vo`; on-screen `text` is lifted from the spoken line, 6 words at most (the end beat's text is not shown); 15 to 20 seconds. Sounds (taps, keys, a ding, a thud, a clock tick) are made by the renderer, nothing to set. The Instagram cover is a frame of the video, so keep these Reels off the grid (`"instagramGrid": false`). Phone numbers typed on screen come from the ACMA fiction range.

**Booking walk** (`"mode": "walk"`): the clock is replaced by two tap counters, one per phone, that climb with every thumb tap (each typed box counts as one tap; a `sheet` or `lost` does not). Run the usual site first on `left-big` beats, then the same booking on the redesign on a `right-big` beat, and say the counts out loud ("Five taps. No booking." then "Two taps. Booked."). Count the taps in your own actions so the spoken numbers match the counters; look at the render to be sure. The rotation check counts it as its own family (`race-video:walk`). `data.counterLabel` changes the word beside each counter (default "taps", for example "presses" or "steps").

## scene-video
Short videos that need no phone screens, so they can be made in volume. One format, several style families, picked by `data.scene`. Design 2 only. Every beat has a spoken line (`vo`) and on-screen words lifted from it (`text`); the last beat (or the one with `"end": true`) is the end card, a "Comment WORD" pill from `data.cta` `{word, kicker, sub}`, and its `text` stays empty. `data.voice` as story-video. Aim for 8 to 15 seconds; the render warns past 21. Keep these Reels off the grid (`"instagramGrid": false`): the cover is a frame of the video. For a free end line with no "Comment" (top of funnel posts), set `"cta": {"mode": "save", "headline": "Save this.", "sub": "Check your own website tonight."}`; `mode` is `save` or `follow`, `kicker` is optional, and a long `headline` wraps to at most 3 lines.

| `data.scene` | What it is | Extra fields |
|---|---|---|
| `kinetic` (default) | Big words land as they are said; the background colour cuts on every beat. The hook is whole on frame 0. | Per beat: `text` (put `*stars*` round one word to highlight it), `big` (a huge figure above the line, "15%"), `tag` (a small label above), `bg` (`ink`, `blue`, `amber`, `paper`; default cycles). `data.endBg` for the end card. |
| `chat` | A text thread plays out between a guest (blue, right) and the owner (grey, left), with typing dots and time stamps. | `data.chat` `{name, sub}` (the header). Per beat `msgs`: a list of `{from: "me"\|"them", text}`, `{time: "Fri 10:41 pm"}` or `{seen: "Delivered"}`. |
| `receipt` | A receipt prints line by line and the amounts count up. For money sums. | `data.receipt` `{title, sub}`. Per beat `lines`: a list of `{l, r, red, big}` (label, amount, red for money lost, big for totals), `{rule: true}` or `{head: "TAX INVOICE"}`. |
| `lock` | Notifications stack on a phone's lock screen while the clock moves on. | `data.lock` `{date}`. Per beat `time` ("11:58") and `notes`: a list of `{app, title, body, ago}`; `app` is one of Bookings, Mail, Phone, Messages, Calendar, Bank, Google, Booking.com. |
| `flash` | A 6 to 8 second number flash (below). No beats. | `data.flash`, `data.vo`, `data.tone`, `data.bg`, `data.secs`. |

Every scene video carries one real thing (a number from `data/`, a commission sum worked out on screen, or one step an owner can do tonight). Dollar sums must add up on screen and be typical, not a claim about a real business. Examples: `queue/examples/scene-kinetic-welcome.json`, `scene-chat-enquiry.json`, `scene-receipt-commission.json`, `scene-lock-overnight.json`.

### Number flash (`"scene": "flash"`)
One number from our own study in 6 to 8 seconds, for Shorts and Reels volume. Frame 0 already shows the whole hook, the big number and the source line: no build-up and no count-up. The supporting line lands at 0.9 s and leaves half a second before the end, so the last frame is the first frame and the video loops without a seam. All text sits inside the centred 900 by 1400 safe box (x 90 to 990, y 260 to 1660); the render fails if any of it leaves the box or overlaps. Example: `queue/examples/flash-four-seconds.json`.

| field | what |
|---|---|
| `data.flash.hook` | The owner-facing line in Big Shoulders caps: 9 words at most, 3 lines at most, with "you/your", a number or a question. Say website or homepage here or in the kicker. Required. |
| `data.flash.value` | The big number, short and whole: "3 in 4", "0", "11 s". Never a decimal or the sample size. Required. |
| `data.flash.qualifier` | Optional small word above the number when the rounding needs it: "Nearly", "Over". |
| `data.flash.line` | One sentence that says what the number is a share of (Gloock serif, 3 lines at most, about 14 words). Required. |
| `data.flash.source` | The source line, on screen the whole time (2 lines at most). Put the exact figure here ("Exact figure: 74.3%."). Required. |
| `data.flash.kicker` | Optional small pill on top, default "From our study". |
| `data.flash.share` | Optional, 0 to 100: a 20-segment bar under the number filled to that share. |
| `data.tone` | `problem` (amber number, the default) or `fix` (blue number). |
| `data.bg` | `ink` (default), `blue`, `paper` or `amber`. |
| `data.vo` | Optional: one short spoken sentence (about 15 words). The video stretches to fit it, and the render fails past 8 seconds. Without it the video has only its three sound effects. |
| `data.secs` | Optional length, 6 to 8, default 7. |

Numbers are fact-checked like stat posts (`engine/factcheck.py`): every number in `data.flash` must be in `data/lighthouse-2026.json` or `assets/proof/*/result.json`, and the spec needs top-level `sources`. Respect the caveats in `data/README.md` ("Google's lab test", groups of 80 or more). There is no end card: the call to action goes in the caption.

## Audience label and phone (Graham, 19 Dec 2026)

`data.audience` (any format, optional): who the post is for, two or three words: `"Motel owners"`, `"Tradies"`, `"Caravan park owners"`, `"B&B owners"`. The kit prints it in caps with a colon ("MOTEL OWNERS:") as a chip at the top of the safe frame. It is on screen from frame 0 to the last frame in every video family (kinetic, chat, receipt, lock, flash, race, walk, story, and on the story video's cover) and on slide 1 of both carousels, above the kicker or banner. A spec without it renders as before.

`data.phone` (kinetic, flash and receipt): an invented website on a phone, in frame for the whole video.

```json
"phone": { "screen": "kelpwater-before", "focus": "rates", "side": "right" }
```

- `screen`: a file in `screens/` without `.json`.
- `focus` (optional): a block id in that screen (the `id` of a block, as the story video's `focus` uses): the page pushes in a little and the block gets an amber ring. Or a number from 0 to 1, how far down the page, for the push-in alone. A block id that is not in the screen fails the render.
- `side`: kinetic takes `"right"` (default), `"left"`, `"center"` (words above a centred phone) and `"below"` (words on top, a larger phone under them, cut off by the bottom of the safe frame). Flash takes `"right"` and `"left"`. Receipt ignores it: the phone always feeds into the printer above the paper.
- The words shrink to fit the room that is left, and the render fails if they still touch the phone, so shorten the line.
- A beat can carry its own `"phone": {"screen": "southgate-after", "focus": "call"}` (kinetic and receipt) to cut to another site, or just `{"focus": "quote-form"}` to look at another part of the same page.
- Chat and lock are already a picture of a phone; `data.phone` there is ignored with a warning.

`python engine/still.py queue/<spec>.json --at 0 mid --out out/stills/` writes single frames (or `--at 1` for a carousel's cover) in a few seconds, without rendering the video.

## Style families and the rotation check
A video's style family is its format plus `data.scene` (scene-video) or `data.mode` (race-video): `story-video`, `race-video`, `race-video:walk`, `scene-video:kinetic`, `scene-video:chat`, `scene-video:receipt`, `scene-video:lock`, `scene-video:flash`. `python engine/mix.py queue/*.json --out out/` warns when a family is used twice in one day, sits in the same slot (morning before 11:00, lunch before 16:00, evening before 20:00, night) two days running, or is used more than 5 times in a Monday to Sunday week, and when two specs put the same script, hook or rendered file on one platform. The PR preview shows the same warnings under "Style mix". They never fail a render.

Trial Reels: `"data": {"trialReel": true}` on any video asks Instagram for a Trial Reel. If Instagram refuses the trial (accounts under about 1,000 followers), the publisher posts it once as a normal Reel off the grid and records `"trial": "refused"` in `published.instagram`.

## Realism (design 2, Dec 2026)

Graham, 8 Dec: the posts looked AI-made. What the kit does about it now:

- **Phones are 3D renders, not drawn boxes.** `engine/phone3d/frame.html` builds a generic modern phone in three.js (metal frame, glass, island, side buttons, studio light) and `engine/phone3d/shot.py black|silver` renders it to `engine/kit/img/frame-*.png` with a see-through screen. `phone()` lays that image over the live screen. Silver on paper slides, black elsewhere. It is our own model, not an Apple or Meta device asset, so there is no licence question.
- **No flat fills.** Every design 2 surface has light falling off from a key light (the light's position changes per post), film grain blended into the background itself, never over the phone screens or the text (stills only: in video it bloated files and blocked up the text), and paper fibre on paper slides. The old ruled grid is gone: it read as a template.
- **Lived-in phone screens.** The status bar clock is seeded per post (never Apple's 9:41) and the battery is part used.
- Real phones catch light: a faint glass sheen crosses every screen.

## Type (design 2, Dec 2026)

Classes in engine/kit/kit.css: `.bs` = Big Shoulders 800 upper case (cover hooks, stat and list numbers, the link card);
`.is` = Gloock 400 serif (slide headlines, closing line, share line);
Geist for everything else. Videos follow the same split: hook beat and cover hook in `.bs`, later captions and titles in `.is`.
Big Shoulders is condensed, so cover hook sizes are `hookPx() * 1.32` (bsPx). Both have letter-spacing fixed by the class,
so don't set letter-spacing inline. Fonts and OFL licences are in assets/fonts. Martian Mono is no longer used in design 2.
