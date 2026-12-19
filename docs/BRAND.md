# Pryce Digital brand guide (posts and video)

The one place the look is defined for this repo. It is taken from the website (`gsissons2/prycedigital`:
`app/globals.css`, `app/motion.css`, `brand.md`) so posts look like a piece of the site. The same values, for code,
are in `config/brand.json`. `tests/test_brand.py` fails if `engine/kit/kit.css` drifts from them.
Full guide with the website sizes: https://claude.ai/artifact/Gn3LZeJiyg5xgsLQfciPs9

When the website's look changes, change `config/brand.json` and this file first, then the kit.

## The rules that never bend

- One name, one domain: Pryce Digital, prycedigital.com. Location is "Melbourne", never a suburb.
- Ink, paper and one blue (Pantone 2905 C). Amber marks a problem, green a pass, red a fail.
- Three typefaces: Big Shoulders Display, Gloock, Geist. Never a fourth. No tracked capital-letter labels.
- Show the website: a realistic phone or screen in frame beats text on colour.
- Nothing is a flat fill: backgrounds carry soft light falloff and quiet film grain.
- No people on camera, no drawn flat phones, no ruled grids, no yellow or gold.
- Prices never animate.

## Colour

| Name | Hex | Role |
|---|---|---|
| Ink | `#0B0B0B` | Dark background; text on paper, blue and amber |
| Paper | `#F4F1EA` | Text on ink; light background |
| Paper 2 | `#D9D5CA` | Secondary text on ink |
| Paper 3 | `#8A867D` | Muted text on ink |
| Ink soft | `#5C594F` | Muted text on paper |
| 2905 blue | `#8DC8E8` | The brand colour: labels, rules, buttons, full slides |
| Blue dim | `#6FB4DB` | Middle of the blue gradient |
| Blue deep | `#2B6A94` | Blue text on paper; dark end of the blue gradient |
| Blue ink | `#2E4A5C` | Muted text on blue |
| Amber | `#F5B841` | A problem; also a cover background |
| Green / Red | `#5BE08A` / `#FF5C5C` | Pass / fail |

Four backgrounds, and what sits on each:

| Background | Text | Muted | Accent |
|---|---|---|---|
| Ink | Paper | Paper 3 | 2905 blue |
| Paper | Ink | Ink soft | Blue deep |
| 2905 blue | Ink | Blue ink | Ink |
| Amber | Ink | `#5A4512` | Ink |

- A week's covers rotate through the four backgrounds (docs/WRITER.md, Grid variety).
- The blue gradient panel (2905 to Blue dim to Blue deep at 165 degrees, paper highlight top right) goes behind
  product pictures only, never behind body copy.
- Problems are ringed in amber (6px line, 18px corners), fixes in blue.
- Retired: yellow `#EAFF00` (the old design 1). No other hues, and no near-miss blacks or off-whites.

## Type

| Face | Setting | Used for |
|---|---|---|
| Big Shoulders Display 800 | Upper case, letter spacing 0.005em, line height about 0.9 | Cover hooks, stat and list numbers, the link |
| Gloock 400 | Upright only, letter spacing -0.015em, never under 72px | Slide headlines, closing line, "Website redesign" label |
| Geist 400 / 500 / 600 | Sentence case, normal spacing | Everything else |

Letter spacing differs from the website on purpose (site: 0 and -0.005em). Posts set type at 76 to 106px, where the
slightly tighter setting reads better, and every queued post is wrapped to it; changing it re-breaks headlines.

Hooks about 6 words, never more than 9. Gloock headlines end on a blue full stop. Never mix the two display faces
in one line, never fake a bold or italic Gloock. Writing rules are in docs/WRITER.md, "Type".

## Texture (Graham, 20 Dec 2026)

Texture is a signature of the brand and adds variety. It is used on every background colour, and it must never be
overwhelming.

- Works with ink, blue, paper, amber and the blue gradient panel.
- Quiet: you notice it when you look for it, not before you read the words. If grain is the first thing seen at
  phone size, it is too strong.
- One grain layer per surface at one scale (`img/grain-soft.png`, 512px tile). Paper may add one paper-fibre layer
  (`img/paper.png`, 768px). Never stack more.
- Vary it between posts by moving the light (`--lx`, `--ly`: which corner the highlight falls from), not by turning
  the grain up.
- Background only. Buttons, pills, cards, rings, type and anything inside a phone screen stay clean.

## Phones and pictures

- Phones are the rendered 3D frame (black on ink, blue and amber; silver on paper), never a drawn box.
- The screen inside looks like the business's own site, in its colours and a system font. No 9:41 clock.
- Vary the business on screen. Invented businesses are "a typical motel homepage", never a named client.
- Real photos from the manifest, natural colour. No faces, no talking heads.
- The wordmark is white or black only, small, and at the end. A cover never leads with the logo.

## Motion

Things arrive fast and settle softly: ease out to a stop, no bounce, no wobble.

| Setting | Value |
|---|---|
| Ease out (house curve) | `1 - (1 - x)^3` in the engine; `cubic-bezier(0.16, 1, 0.3, 1)` on the site |
| Small entrance | 0.5 to 0.6s, rising 8 to 20px |
| Reveal | 0.8 to 0.9s, rising about 24px with a fade |
| Headline out of a mask | 1.0s, rising 60px |
| Phone arriving | 1.1 to 1.3s |
| Camera move between beats | about 0.7s |
| Stagger between neighbours | about 0.15s |
| Marker dot pop | 0.25s, from 40% to 100% |
| Frame rate | 30 |

Signature moves shared with the site: phone fan (9 degree tilts), phone stands up out of a lean, the blue rule that
draws left to right, headline wipe, cards rising one after another, blue section opening out, ink highlight sweeping
in behind a phrase, stats counting up, bars growing from the left, the site scrolling inside its phone, the tap and
its payoff.

- Move position, turn, size and opacity only. No blur transitions, no spins, no elastic bounce.
- Prices never animate. Stats may count up.
- No small zoom jumps between cuts. The full hook is on screen from the first frame.
