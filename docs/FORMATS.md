# Formats

## Design 2 (December 2026): use it for every new spec

Put `"design": 2` at the top level of every new carousel and story-video spec. Specs without it render in the old yellow look, so posts already approved don't change. Design 2 uses the brand blue (Pantone 2905 C, `#8DC8E8`), amber for problems, and full blue slides for the moments that matter. Never mix design 1 and design 2 posts in the same week.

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

Design 2 story videos get a designed Reel cover (`cover.jpg`, used as the Instagram cover): a solid band (`data.cover.bg`, default ink) with a big "Website redesign" pill and the hook beat's line (or `data.cover.text`), over a dimmed screenshot of the `closeup.before` block, ringed in amber. The logo and header stay hidden under the band.

Stat covers: `data.coverStat.value` is the result, short and whole ("0", "2 in 3"), never the sample size or a decimal; the render warns otherwise.

`redesign-carousel` with design 2 has **6 slides**, so it needs 6 `alt` texts:
1. Cover: a full-width "Website redesign · Before → After" banner, the owner-facing `hook` (45 characters at most, 3 lines at 78 px), `hookSub` (the customer moment, 2 lines; the `pair` and `type` layouts leave it out, so the hook must work alone), and the layout and background from `data.cover` (above).
2. Up close: the before and after blocks from `data.closeup`, magnified, as a pull quote. `data.closeup: { "before": <index of a before item>, "after": <index of the after item that fixes it>, "title": "headline" }` (indexes count from 0, the item must have a `mark`). Pick the pair where the difference is obvious at a glance. Required: without it the render warns.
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

Timing comes from the voice: each beat lasts as long as its spoken line (plus a short pause) and never less than the on-screen line takes to read (0.6 s + 3 words a second). The voiceover is made by ElevenLabs at render time (`engine/voiceover.py`, secret `ELEVENLABS_API_KEY`, optional variable `ELEVENLABS_VOICE_ID`): Emma on Eleven v4, sped up 1.15x. A spec can override with `data.voice` (`id`, `model`, `stability`, `tempo`). Without the key the render fails; `--silent` renders a local preview with estimated timing. Example: `queue/examples/tidewhistle-story.json`.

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
