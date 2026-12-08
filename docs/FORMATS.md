# Formats

## Design 2 (December 2026): use it for every new spec

Put `"design": 2` at the top level of every new carousel and story-video spec. Specs without it render in the old yellow look, so posts already approved don't change. Design 2 uses the brand blue (Pantone 2905 C, `#8DC8E8`) instead of hazard yellow, amber for problems, and full blue slides for the moments that matter.

`redesign-carousel` with design 2 has **6 slides**, so it needs 6 `alt` texts:
1. Cover: a full-width "Website redesign · Before → After" banner, the hook (2 lines at most), `hookSub`, and two tilted phones chipped "Old site" (amber) and "Redesign" (blue).
2. Before: phone with amber numbered markers and the problems.
3. After: phone with blue numbered markers and the fixes.
4. Up close: the single biggest change, magnified. Set `data.closeup: { "before": <index of a before item>, "after": <index of the after item that fixes it>, "title": "optional headline" }` (indexes count from 0, the item must have a `mark`). Pick the pair where the difference is obvious at a glance. Without `closeup` it uses the first item of each side and warns.
5. Side by side with the two stats.
6. Call to action on a full blue slide.

`stat-carousel` with design 2 gets a **cover slide** made from `data.hook` (plus optional `data.coverKicker`, default "From our study", and `data.hookSub`), on a full blue slide, so it has one more slide (and alt text) than `data.slides`. Write the hook as a question or a tension that the number then answers; don't put the number on the cover. A `percent` slide becomes a grid of 100 squares. The first `statement` without `facts` goes on a full blue slide. The call to action is blue unless the slide before it is.

`story-video` with design 2 swaps the yellow for the brand blue, shows "Website redesign · Before → After" above the hook line from the first frame and "Website redesign" in the top bar throughout, and labels the beats "Their website now" and "Our redesign". The first `vo` line must say it's a website (see WRITER.md).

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
| `text` | The on-screen line. Six words at most. Must work with the sound off. |
| `vo` | The spoken line, in its own words, said the way a person talks, short and quick. Never the on-screen line read out (the render warns if it is). Required on every beat. Delivery is directed with [audio tags] at the start of a phrase ([excited], [curious], [sigh], [frustrated], [dry amusement], [warm]), CAPS on the one word to stress, and ... for a beat of hesitation. Pitch it like the Tidewhistle example: one tag on most lines, a second only where the line turns, CAPS on at most two words in the whole script, and middling tags ([annoyed], [sigh]) over extreme ones ([exasperated], [scoffs]). Graham wants it expressive, not flat, and not over the top. |
| `focus` | Optional block id on that beat's screen. The camera moves to it and a ring marks it. |
| `tap` | Optional `true`: a thumb taps the focused block. |
| `zoom` | Optional camera zoom on the focus, default 1.12. |
| `secs` | Optional fixed length. Normally left out. |

Timing comes from the voice: each beat lasts as long as its spoken line (plus a short pause) and never less than the on-screen line takes to read (0.6 s + 3 words a second). The voiceover is made by ElevenLabs at render time (`engine/voiceover.py`, secret `ELEVENLABS_API_KEY`, optional variable `ELEVENLABS_VOICE_ID`): Emma on Eleven v4, sped up 1.15x. A spec can override with `data.voice` (`id`, `model`, `stability`, `tempo`). Without the key the render fails; `--silent` renders a local preview with estimated timing. Example: `queue/examples/tidewhistle-story.json`.
