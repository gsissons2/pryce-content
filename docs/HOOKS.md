# Hooks: the rulebook

Graham, 19 Dec 2026: "I think in particular our hooks need improvement. Both on carousels and on video formats." The goal is 1,000,000 views by 1 February (config/goal.json), and the hook decides whether a post gets its first second.

This file is for the weekly writer. Read it before writing any spec. WRITER.md step 4a is the procedure at the end of this file.

A hook is everything a stranger gets before they decide: for a video, the first frame and the first spoken sentence; for a carousel, the cover and slide 2.

## Where the rules come from

| Source | What it gave us |
|---|---|
| Four Instagram Reels Graham sent on 19 Dec as models (chase.h.ai, nick_saraev, jahanzaib.ai, chenbuildsai) | The seven structures below. The stronger ones had 1,700 to 2,000 likes and 2,500 to 4,500 comments. Comments beat likes on three of the four. |
| docs/PLAYBOOK.md, "Hooks", "Formats, ranked for us", "The test loop" | Dollar figure, "if yours looks like this", named reader, timed test, flat opinion. Three hooks per idea, shipped as separate edits. |
| docs/WRITER.md, "Who we're talking to" and "What works on short-form" | Speak to the owner. Money first. The first frame is the hook. |
| Mosseri, Jan 2025 and Nov 2026 (PLAYBOOK.md) | Watch time, likes and sends rank a post. A carousel can be shown again from slide 2. |

We copy structure only. Never their words, footage, music or look.

## What the four Reels share

| # | What they do | What it means for us |
|---|---|---|
| 1 | Frame 0 already shows the whole promise and a number that proves it (a title card with the list and counts, a rank number, "600K+") | The first frame carries the hook and its number. No build-up, no logo. |
| 2 | Something visibly moves toward the payoff inside 3 seconds (a Google rank counting 47, 19, 1; a list filling in) | A counter, a clock or a tile grid is already moving by second 1. |
| 3 | A dollar figure to beat ("what a $2,000 SEO agency does" against "$0") | Two dollar figures side by side: what Booking.com keeps against what a direct booking costs. |
| 4 | Command hooks: "Don't hire a marketer. Build this." | Tell the owner what to stop and what to do instead. |
| 5 | Capability hooks: "X can now run your entire Y" | Say what their own website can do that they think needs a person. |
| 6 | Outcome hooks: "This pushes your website onto Google's first page" | Point at one change and say what it does on the screen. |
| 7 | Split frame: an animated explainer in the top half, the subject in the bottom half, two or three word captions at the seam with one highlighted word, a new labelled step every 2.5 to 3 seconds | Sum or step list on top, the phone underneath, one label per step. |
| 8 | The ask is one word to comment for one concrete thing, and the word is shown being typed on screen at the end | One live keyword, one thing they get, typed on the last beat. |

## The facts a hook may use

Every number in a hook comes from this table, and its sum or source is in the post.

| Fact | Figure | Where it lives |
|---|---|---|
| Booking.com commission | About 15% (12 to 15%, up to 30% with add-on programs) | ABC News, 30 May 2026, as in the queued specs' `sources` |
| The sum on a stay | $400 weekend: $60. $160 room: $24, you keep $136. $520 stay: $78 | 15% of the stay, worked out on screen |
| Homepages with no price | 39 of 48 independent Gippsland accommodation homepages; 13 of 15 motels; 26 of 33 parks | assets/proof/scan-gippsland/result.json, 9 Dec 2026 |
| Parks that never mention dogs | 16 of 33 | Same scan |
| Sites over 4 seconds to show the main content | 74.3% of 12,621 (say "nearly 3 in 4"); 32.2% over 10 seconds | data/lighthouse-2026.json, Google's lab test |
| The typical site | 6.9 seconds to show the main content; plumbers 6.5 (147 sites); electricians 5.6 (137 sites) | data/lighthouse-2026.json, medians |
| Two real plumber homepages, names hidden | Scores 48 and 26 out of 100; main content at 4.2 and 13.0 seconds | assets/proof/plumber-a and plumber-b |
| Taps to book | Counted on screen in the video itself | The booking walk (`race-video`, `data.mode: "walk"`) |

- Trades have no dollar fact in the repo yet. Trade hooks use seconds, taps and counts. Do not invent a job value.
- Lab numbers say "Google's test", never "real visitors" (data/README.md).
- No client results, no ranking promises, no "more bookings guaranteed". An outcome hook says what the change does on the screen.

## The structures, rewritten for owners

Video rows give beat 1's on-screen `text` (6 words at most) and the first spoken line. Cover rows give `data.hook` (45 characters is the aim, 9 words the limit) and the line under it (`hookSub`, or the `coverStat` label). tests/test_hooks.py runs every row through the pre-post check, so a row that breaks a measurable rule fails the build.

### 1. The promise and its proof on frame 0

Video examples:

| On screen, beat 1 | First spoken line | Proof on frame 0 | Moves by 3 s | Family |
|---|---|---|---|---|
| 13 of 15 motels. No price. | Thirteen of fifteen motel websites. No price anywhere. | 15 homepage tiles, 13 in amber | Tiles turn amber one by one | `scene-video:flash` |
| Your $400 weekend. $60 gone. | Motel owners: your website cost you sixty dollars. | The receipt with the $60 line already printed | The total drops from $400 to $340 | `scene-video:receipt` |
| Plumbers: 6.5 seconds. Your website. | Plumbers: your website takes six and a half seconds. | A stopwatch stopped on 6.5 beside a blank phone | The stopwatch runs again from 0 | `scene-video:flash` |

Cover examples:

| Cover hook | Big number | Under it | Slide 2 |
|---|---|---|---|
| 13 of 15 motel sites show no price. | 13 of 15 | Motel owners: we opened 15 Gippsland homepages on 9 Dec. Count yours. | The 15 tiles, 13 marked |
| $60 of your $400 weekend is gone. | $60 | Motels: what one booking costs when your website sends the guest to Booking.com. | The sum: $400, 15%, $60 |
| Plumbers: your site takes over 6 seconds. | 6 s | The typical plumber's website in Google's test: 6.5 seconds to show its main content. | The stopwatch against a 2.5 second pass line |

### 2. Motion toward the payoff inside 3 seconds

Video examples:

| On screen, beat 1 | First spoken line | Proof on frame 0 | Moves by 3 s | Family |
|---|---|---|---|---|
| Every tap on your B&B site. | B&B owners: we counted the taps on your website. One, two, three. | The tap counter at 0 over the phone | The counter climbs to 3 | `race-video:walk` |
| 39 of 48 sites. No price. | Accommodation owners: thirty-nine of forty-eight websites show no price. | A 48 tile grid and a counter | The counter runs 0 to 39 as tiles flip | `scene-video:kinetic` |
| Two plumber sites. 48 against 26. | Plumbers: two real websites, same phone. Watch the clock. | Both scores over two phones | The clock runs; one phone fills at 4.2 s | `race-video` |

Cover examples (a carousel moves when the reader swipes, so the cover starts a count that the swipe finishes):

| Cover hook | Big number | Under it | Slide 2 |
|---|---|---|---|
| Tap 1 of your B&B booking. Keep count. | 1 | B&B owners: a typical website booking, one tap a slide. | Tap 2, with the counter |
| 48 homepages. Swipe to count the prices. | 48 | Accommodation owners: 48 Gippsland websites, opened once each on 9 Dec. | The first 12 tiles, 2 with a price |
| Two plumber sites start loading. Swipe. | 2 | Plumbers: two real websites on the same phone, one second a slide. | Second 1: both phones blank |

### 3. A dollar figure to beat

Video examples:

| On screen, beat 1 | First spoken line | Proof on frame 0 | Moves by 3 s | Family |
|---|---|---|---|---|
| $60 to Booking.com. $0 direct. | Motel owners: sixty dollars, or nothing. Your website decides. | Two receipts side by side | The $60 line prints on the left one | `scene-video:receipt` |
| $24 of every $160 room. | Caravan parks: twenty-four dollars a night. Gone. Your website sent it to Booking.com. | $160 with $24 cut out of it | $136 is left standing | `scene-video:kinetic` |
| $78 on a $520 stay. | Cottage owners: seventy-eight dollars. Your website let it go. | The booking total with the $78 struck out | The strike draws across | `scene-video:receipt` |

Cover examples:

| Cover hook | Big number | Under it | Slide 2 |
|---|---|---|---|
| $60 to Booking.com, or $0 on your own site. | $60 | Motel owners: the same $400 weekend, booked two ways. Your website decides. | Both receipts |
| Why $24 of every $160 room never reaches you. | $24 | Caravan parks: where it goes when your website sends the guest elsewhere. | $160, 15%, $136 |
| $78 left your $520 booking. Here's where. | $78 | Cottage owners: about 15% commission, and the homepage line that stops it. | The booking with $78 struck out |

### 4. Command: stop this, do this

Video examples:

| On screen, beat 1 | First spoken line | Proof on frame 0 | Moves by 3 s | Family |
|---|---|---|---|---|
| Stop paying 15%. Fix your homepage. | Motel owners: stop paying fifteen percent. Fix your homepage. | "15%" huge, the homepage under it | The 15% is struck through | `scene-video:kinetic` |
| Stop replying in 24 hours. | B&B owners: your website replies in twenty-four hours. Stop. | The enquiry form with "24 to 48 hours" ringed | The ring draws, the form greys out | `story-video` |
| Electricians: move your number up. | Electricians: one change to your website. Move your phone number. | The footer number ringed, an arrow to the top | The number slides to the top | `story-video` |

Cover examples:

| Cover hook | Big number | Under it | Slide 2 |
|---|---|---|---|
| Motels: stop paying 15% for your own guest. | 15% | Fix the one page of your website that sends them to Booking.com. | The booking button that opens Booking.com |
| B&Bs: delete the 24-hour enquiry form. | 24 h | Your website should say yes tonight. Here's the page that does. | The form, ringed |
| Electricians: move your number. 1 change. | 1 | Your homepage hides it in the footer. Put it under their thumb. | The footer, ringed |

### 5. Capability: what your own website can do

Video examples:

| On screen, beat 1 | First spoken line | Proof on frame 0 | Moves by 3 s | Family |
|---|---|---|---|---|
| Your website. Booked at 11 pm. | Motel owners: your website can work nights. Eleven pm, booked, no phone call. | A lock screen at 11:04 pm with a booking alert | A second alert lands | `scene-video:lock` |
| Your homepage can say 'dogs OK'. | Caravan parks: your homepage can say dogs welcome. Sixteen of thirty-three never do. | "Dogs welcome in six cabins" on the first photo | The line types on | `story-video` |
| One tap. Your website rings you. | Plumbers: your website can ring you in one tap. Here's the button. | The call button under a thumb | The thumb taps, the phone dials | `story-video` |

Cover examples:

| Cover hook | Big number | Under it | Slide 2 |
|---|---|---|---|
| Your motel's website can work at 11 pm. | 11 pm | Motel owners: a homepage that takes the booking while the office is shut. | The 11 pm booking, start to end |
| Your homepage can say 'dogs OK' in 1 line. | 1 | Caravan parks: 16 of 33 websites we checked never mention dogs. | The one line, on the first photo |
| Plumbers: your site can ring you in 1 tap. | 1 | A homepage built for someone with water on the floor. | The call button, full width |

### 6. Outcome: this change does that

Video examples:

| On screen, beat 1 | First spoken line | Proof on frame 0 | Moves by 3 s | Family |
|---|---|---|---|---|
| This shows your price. 1 tap. | Motel owners: this puts a price on your website. One tap. | The price card, a tap counter at 1 | The thumb taps, the price opens | `race-video:walk` |
| 1 line answers the dog question. | Cabin parks: one line on your homepage. It answers the dog question. | The line ringed in blue | The inbox count drops | `story-video` |
| Your number. 1 tap away. | Roofers: this change to your website. Your number, one tap away. | The number in the header, ringed | The thumb taps it | `story-video` |

Cover examples:

| Cover hook | Big number | Under it | Slide 2 |
|---|---|---|---|
| This puts your price 1 tap from the guest. | 1 | Motel owners: the usual homepage asks for the dates twice. This one doesn't. | The price card |
| 1 line that answers the dog question. | 1 | Cabin parks: put it on your homepage's first photo. | The line, magnified |
| Roofers: your number, 1 tap away. This does it. | 1 | The homepage change a roofer can check on their own phone tonight. | The header before and after |

### 7. Split frame

The top half explains, the bottom half shows. The seam carries a two or three word caption with one word highlighted, and a new labelled step lands every 2.5 to 3 seconds. No split-frame scene is built yet (WRITER.md "Formats wanted"). Until it is, the nearest families are named in the table.

Video examples:

| Top half | Bottom half | Seam captions, one every 2.5 to 3 s | Use now |
|---|---|---|---|
| The sum: $400, 15%, $60 | The motel booking on a phone | "Guest *searches*", "Site hides *price*", "Books *elsewhere*", "You pay *$60*" | `scene-video:kinetic` with `tag` and `big` |
| A tap counter | The B&B booking walk | "Tap *1*", "Dates *again*", "Still no *price*" | `race-video:walk` |
| Two clocks | Two plumber homepages loading | "*4.2* seconds", "Still *blank*", "*13* seconds" | `race-video` |

Carousel version (the cover is split the same way, and every slide is one labelled step):

| Cover hook | Cover layout | Steps, one a slide |
|---|---|---|
| How $60 leaks from a $400 weekend. 4 steps. | `pair`: the sum above, the phone below | Search, no price, Booking.com, $60 |
| Tap 1 of your B&B booking. Keep count. | `tilt`: counter above, phone below | One tap a slide |
| Two plumber sites start loading. Swipe. | `pair`: two phones, two clocks | One second a slide |

### 8. The ask: one word, one thing, typed on screen

Comments beat likes on three of the four model Reels because the ask was one word for one concrete thing. Use only live words (config/comment-automations.json: AUDIT, DATES, SPEED, DOGS, ROOF, STEPS, PIPE). The pre-post check fails a word with no reply set up.

Video examples (the last beat, `data.cta.word`):

| Word typed on screen | What they get, said in one line | Fits |
|---|---|---|
| DATES | "Comment DATES. I'll send a 2-minute recording of your homepage on a phone, with the taps counted." | Booking walks, price hooks |
| SPEED | "Comment SPEED. I'll send your homepage's time on Google's test." | Speed races, number flashes |
| AUDIT | "Comment AUDIT. I'll send the link for a free homepage review." | Everything else |

Carousel examples (the last slide, `data.cta` with `headline`):

| Headline | Kicker above it | What they get |
|---|---|---|
| Comment DATES. | How many taps is yours? | The recording, taps counted |
| Comment DOGS. | Does yours say dogs OK? | The recording, and the first line to add |
| Comment AUDIT. | What does your first line say? | The free review link |

## Build the hook in four steps (from a Reel Graham sent, 19 Dec 2026)

A short-form studio that says it has studied thousands of winning hooks builds each one in four steps (link reader issue 96). Use it to write the five candidates, then score them with the rubric below.

| Step | What it does | Too weak | Right |
|---|---|---|---|
| 1. Calibration | Meet the owner at the problem they already know they have. Not a topic (too wide), not a technical detail (too narrow). | "Tips for a better motel website" (wide). "Raise your booking-engine conversion rate" (narrow). | "Guests keep ringing to ask your price." |
| 2. Paradox | Take away the fix they would reach for, so the answer sounds impossible. | | "Even with your rates page up." |
| 3. Breadcrumb | Hint where the real answer is, without giving it. | | "Don't look at your rates page. Look at your Book button." |
| 4. Immersion | Swap plain words for a picture they can see. | "Guests can't find the price." | "It's 9 pm and the phone rings again: 'How much for Saturday?'" |

All four together: "If the phone still rings at 9 pm asking 'how much?', even with a rates page, don't look at your rates. Look at your Book button."

On a cover or frame 0 there is room for steps 1 and 4 only (9 words). Steps 2 and 3 are the hookSub, the second caption or the first spoken line. The post must then pay off the breadcrumb.

## Layer the hook (from a Reel Graham sent, 19 Dec 2026)

A 20 second Reel with 91,000 likes (link reader issue 98) rewrites one hook five times, adding a layer each time. Run every candidate up this ladder and stop at the rung that still reads in one go.

| Layer | Adds | Ours |
|---|---|---|
| Plain | the topic | "How to get direct bookings." |
| Outcome | what the owner gets or stops losing | "How to stop paying 15% on your own guests." |
| Number | how many | "3 lines on your homepage that stop the 15%." |
| Proof | why believe it | "We checked 48 homepages. 39 hide the price." |
| Time | how soon | "One change you can make tonight." |

Proof layers may only use numbers the fact check accepts.

## After the hook: the story loop check (videos)

The hook opens a question; the rest of the script must keep one open until the last line. Every new video script from the week of 11 January 2027 goes through docs/WRITER.md, "Story loop check (videos)", before the clarity audit.

## Score every hook out of 10

| Point | Marks | Full marks when |
|---|---|---|
| Reader named or obvious | 1 | "Motel owners", "Plumbers", or a picture only that owner has |
| A loss or a gain in dollars or bookings | 2 | 2 for a dollar figure or a counted booking, 1 for a loss in other words, 0 for none |
| A number | 1 | Any figure: dollars, taps, seconds, 13 of 15 |
| Proof visible on frame 0 | 1 | The number, receipt, counter or ringed block is in the first frame or on the cover |
| Motion in 3 seconds | 1 | Something moves toward the answer. For a cover: slide 2 continues it |
| Reads in one go | 1 | 9 words or fewer in caps, 6 on a video's first beat, no rule or date range to work out |
| Opens a question the post answers | 2 | 2 when the reader must stay to get it and the post delivers, 1 when it is only stated, 0 for a closed statement |
| Not usable by any other business type | 1 | Swap in "dentist" or "gym". If it still works, 0 |

Scored examples:

| Hook | Reader | $ or bookings | Number | Proof | Motion | One go | Question | Only us | Score |
|---|---|---|---|---|---|---|---|---|---|
| "Why $24 of every $160 room never reaches you." (caravan park cover, sum on slide 2) | 1 | 2 | 1 | 1 | 1 | 1 | 2 | 1 | 10 |
| "13 of 15 motels. No price." (flash) | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 8 |
| "Your website is probably this slow." | 0 | 0 | 0 | 1 | 0 | 1 | 1 | 0 | 3 |
| "Welcome to our tips for a better website." | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 1 |

- The picked hook scores 8 or more. The runner-up scores 7 or more.
- If nothing reaches 8, write five more. Do not ship a 6 because it is Friday.

## Banned openers

| Banned | Example | Write instead |
|---|---|---|
| Welcome and intro lines | "Welcome back", "Hi, I'm", "In this video", "Today we" | The loss, in the first three words |
| "Did you know" | "Did you know most websites are slow?" | "Nearly 3 in 4 sites took over 4 seconds." |
| Questions any blog could ask | "Is your website costing you customers?", "Want more bookings?", "Ever wondered" | A question only this owner gets asked: "Is there a toilet?" |
| Bare averages | "70 out of 100", "The average site scores 62" | The failing side, aimed at the owner: "Not one industry averaged a pass." |
| Tips lists with no stake | "Here are 5 tips for your website" | "5 checks. Do them on your phone tonight." |
| Our name or our news | "We're Pryce Digital", "New on the blog" | Nothing about us before second 5 |
| A rule to work out | "New Year's is phone only, 9 to 4" | "New Year's guests can't book online." |

The pre-post check reads the list from config/prepost.json `bannedOpeners`. Add to it there.

## Carousel rules

| Rule | Why |
|---|---|
| The cover works alone | It is the grid thumbnail and the first feed impression |
| Slide 2 is a second hook | Instagram shows a skipped carousel again starting on slide 2 (PLAYBOOK.md). Slide 2 restates the stake from a new angle with its own number, never an intro or "Here's why" (WRITER.md "Carousel method") |
| The cover's big number is the result, never the sample size | "13 of 15", not "15 checked" |
| The best point sits on a late slide (5 of 6, or 7 of 8) | Swipes are watch time. Say "don't miss slide 5" in the caption |
| One step or one fact a slide, 60 words at most | The reader should get the headline in 2 seconds. Each slide ends on an open loop that the next slide pays off (WRITER.md "Carousel method") |
| The last slide asks for one word | See structure 8 |
| The cover names the reader in the hook or the line under it | A motel owner should know it is for them before reading the second line |

## Write five, ship the best two

1. Pick the idea and its one fact from the table above.
2. Write five hooks for it, each from a different structure (1 to 6).
3. Score each out of 10 with the rubric. Be hard on "opens a question" and "only us".
4. The best is the post. It needs 8 or more.
5. The second best ships as a `variantOf` edit at least 3 days later: a different opening line, a different first picture, a different style family, off the grid (SPEC.md `variantOf`). WRITER.md "Daily mix" allows 5 variants a week, so the week's five highest-scoring runner-ups ship and the rest wait in the table.
6. Put all five in the spec's `hooks` list with their scores, `"picked": true` on the best and `"runnerUp": true` on the second (SPEC.md `hooks`). The PR preview shows the table.
7. Put the same table in the PR body, one block a post: hook, structure, score, picked or runner-up.
8. The weekly review names the winning hook of each pair. The winner goes on the grid the week after.

PR body table, per post:

| Hook | Structure | Score | |
|---|---|---|---|
| Why $24 of every $160 room never reaches you. | 3 dollar figure | 10 | picked |
| 13 of 15 motel sites show no price. | 1 promise and proof | 8 | runner-up, variant on 2 Jan |
| Motels: stop paying 15% for your own guest. | 4 command | 8 | |
| Your motel's website can work at 11 pm. | 5 capability | 7 | |
| This puts your price 1 tap from the guest. | 6 outcome | 7 | |

## What the pre-post check measures

`python engine/prepost.py queue/<spec>.json` checks what a spec can show. The rest of the rubric needs the writer's eyes.

| Rubric point | Checked by | Rule ids |
|---|---|---|
| A number | Carousels and videos | `cover.no_number`, `hook.no_number` |
| Reader named | Hook, or `hookSub`, or the first spoken line | `cover.no_reader`, `hook.no_reader` |
| Reads in one go | Word counts | `cover.hook_long`, `hook.long`, `idea.screen_line`, `hook.first_sentence_long` |
| Banned openers | First words of the hook and of the first spoken line | `cover.banned_opener`, `hook.banned_opener` |
| Hook on frame 0 | The first beat has on-screen text | `hook.no_frame0_text` |
| The ask | The comment word is live, in captions or `data.cta` | `cta.dead_keyword`, `cta.no_ask` |
| Reader named first | `data.audience`, or the hook's first words | bonus `hook.reader_first` (+3 with `data.audience`, +2 without) |
| A website on screen | `data.phone` on kinetic, flash and receipt videos | `visual.text_only` |
| Proof on frame 0, motion in 3 s, opens a question, only us | Not measurable from a spec | The writer's score |

The weekly calibration (engine/calibrate.py) tunes each rule's weight from real results, so a rule that does not predict views loses weight by itself.

## Name the reader first, then check it reads (Graham, 19 Dec 2026)

Graham's best-liked hooks "literally go 'motel owners' or 'tradies' as the first word". So every post sets `data.audience` and the kit shows it as a label before anything else, on frame 0 and on the cover. The hook under it is a full plain sentence with a verb: no shorthand, no number without what it counts. The pre-post check gives a small bonus for it (`hook.reader_first`) and takes 3 points from a kinetic, flash or receipt video with no website on screen (`visual.text_only`). Before a batch is queued it goes through the clarity audit (docs/WRITER.md): a fresh reader sees only what is on screen, what is said and the caption, and anything that is not CLEAR is rewritten.

## Always

- No one on camera.
- No disclaimers ("concept", "fictional", "not a client").
- Australian spelling.
- No em dashes.
- Write the hook as a spoken sentence. The caps are styling.
