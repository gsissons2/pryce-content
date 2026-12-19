# Link reader: send a link, Claude reads the post

Graham sends a link to a public Reel, Instagram post, YouTube Short or TikTok. The **Link reader** workflow fetches what any logged-out visitor can see, and opens a GitHub issue that a Claude session can read: caption, public counts, a timestamped transcript, the pace, and contact sheets with the time drawn on every frame. It runs on GitHub, so it works with the Mac off.

Code: `publish/linkintake.py`. Workflow: `.github/workflows/link.yml`. Tests: `tests/test_linkintake.py`.

## The rules (this repo is public)

- **Public posts only, read anonymously.** The reader never logs in, never uses cookies or an account, and never retries a declined request another way. If a platform asks for a login or says slow down, the reader stops and reports the exact reason.
- **The video is never saved.** It is downloaded to the runner's temporary folder, measured, and thrown away with the runner.
- **The sheets are low-resolution** (1,500 px wide for a whole sheet, about 300 px a frame) and are stored on the `media` branch under `links/`. They are **for internal analysis only and must never be re-posted** or used in a post.
- **Only structure is borrowed:** hook shape, pace, format, how it ends. Never another creator's words, footage, music or look. (The same rule as the swipe file in docs/WRITER.md.)

## How Graham uses it

| Where | What to do | What comes back |
|---|---|---|
| Telegram | Send the bot a message with the link in it. Anything else in the message is kept as a note ("look at the hook"). Several links in one message are read one by one. | "Reading it now" within about 10 minutes (the bot checks its messages every 10 minutes), then, a few minutes later, "Got it: @handle, 66 s. Transcript and frames saved for Claude." or the exact reason it failed. |
| A Claude chat | Paste the link and ask Claude to read it. | Claude starts the workflow itself (below), waits for it, and reads the issue. |

What worked when this was built (real runs on GitHub, 19 Dec 2026):

| Link | Result |
|---|---|
| `instagram.com/reel/...` or `/reels/...` (in the app: three dots, **Copy link**) | Read in full, twice: caption, likes, comments, transcript, sheets. Instagram showed no view count. |
| `tiktok.com/@name/video/...` | Read in full, twice, including views, shares and saves. |
| `instagram.com/share/...` (the app's **Share** button) | **Not read.** Instagram answers a logged-out request for a share link with a blank app page that doesn't say which post it is. Use Copy link instead, or switch on the paid fallback below. |
| `youtube.com/shorts/...`, `youtu.be/...` | **Not read**, twice: YouTube answered GitHub's servers with "Sign in to confirm you're not a bot". It may let some runs through; there is no paid fallback for YouTube. |
| `vm.tiktok.com/...`, `instagram.com/p/...` | Handled in code and tests, not tried for real yet. |
 
Only Graham's own chat can start it; every other chat is ignored. A message with a link is not saved as content feedback.

## How a Claude session uses it

Claude's cloud sessions can't open instagram.com or tiktok.com, but they can use GitHub.

1. Start the run:

   ```
   gh api -X POST repos/gsissons2/pryce-content/actions/workflows/link.yml/dispatches \
     -f ref=main -f 'inputs[url]=https://www.instagram.com/reel/XXXXXXXXXXX/' -f 'inputs[note]=why Graham sent it'
   ```

2. Wait for it (about 3 to 6 minutes; the first run in a week downloads the speech model):

   ```
   gh api "repos/gsissons2/pryce-content/actions/workflows/link.yml/runs?per_page=5" \
     --jq '.workflow_runs[] | [.id, .status, .conclusion, .display_title] | @tsv'
   ```

3. Read the issue. A success is titled `Link: @handle, <first 60 characters of the caption>`; a failure is titled `Link not read: <url>` and gives the reason. Both carry the label `swipe-link`:

   ```
   gh api "repos/gsissons2/pryce-content/issues?labels=swipe-link&state=open&per_page=10" \
     --jq '.[] | [.number, .title] | @tsv'
   gh api repos/gsissons2/pryce-content/issues/NUMBER --jq .body
   ```

4. Look at the frames. The issue embeds each sheet by its `raw.githubusercontent.com/gsissons2/pryce-content/media/links/...` address. Download and open them as images:

   ```
   curl -sL -o /tmp/hook.jpg "ADDRESS FROM THE ISSUE"     # then read /tmp/hook.jpg as an image
   ```

   | Sheet | What it shows |
   |---|---|
   | `first.jpg` | The frame at 0 s, 540 px wide: what a scroller sees first. |
   | `hook.jpg` | The first 5 seconds, one frame every 0.5 s. |
   | `sheet-1.jpg`, `sheet-2.jpg`, ... | The whole video, one frame every 2.5 s, 15 frames a sheet (12 for landscape). Videos over 5 minutes use a wider gap, said in the sheet's heading. |
   | `slides-1.jpg` | Image posts: the slides, numbered. |

5. The same facts are in `data/links/<date>-<platform>-<id>.json` on `main` (author, date, caption, counts, pace with every cut time, transcript segments, sheet addresses).
6. Write down what is worth borrowing: what is said and shown in the first 3 seconds and the hook's structure (a number, a time, a quote, an opinion, a question), how fast it gets to the point, how often the picture changes, how it ends, what it asks the viewer to do. Structure only. Close the issue once it has been used.

## What is collected

| Item | From | Notes |
|---|---|---|
| Author handle, post date, caption | The platform's public page (yt-dlp) | YouTube's "caption" is the title plus the description. |
| Likes, comments, views, shares, saves | The same | "not shown" when the platform doesn't show that number to logged-out visitors (Instagram often hides views). Counts are as of the minute the link was read. |
| Length, cuts, cuts in the first 3 s, average shot, longest hold | Measured from the video with `engine/reference.py` | A cut is a scene change above ffmpeg's 0.3 threshold; fast zooms and flashes can count as cuts. |
| Transcript with timestamps | faster-whisper `small` on the runner's CPU | It is machine-made: names and brand words can be wrong. Music-only videos say "No speech was heard". On-screen text is not transcribed; read it from the sheets. |
| Contact sheets | ffmpeg and Pillow | Low-res, see the rules above. |

## When it can't read a link

The run goes red, a `Link not read` issue gives the reason, and Telegram gets the same sentence.

| Reason given | What it means | What to do |
|---|---|---|
| "asked for a login from GitHub's servers" | The platform shows this post to people at home but not to a logged-out request from a data centre. YouTube did this on both test runs; Instagram is known to do it at times. | Try again later once. If it keeps happening for Instagram or TikTok, switch on the paid fallback below. Or save the video and give the file to a Claude session directly. |
| "didn't say which post this share link points to without a login" | An `instagram.com/share/...` link. Instagram only resolves these inside its app or for a logged-in browser. | In the app: three dots, Copy link, send that link (`instagram.com/reel/...`). With the paid fallback on, share links are handed to it instead. |
| "said too many requests" | Rate limit. | Wait an hour. |
| "private, removed or unavailable" | The post isn't public (or is region-locked or age-restricted). | Nothing: private posts are never read. |
| "live stream or longer than 20 minutes" | Not a short-form post. | Send a shorter clip. |
| "gave no video for this link (an image post?)" | Photo posts and carousels can't be fetched anonymously on Instagram or TikTok. Instagram's embed page gives the first image at most. | Use the paid fallback, or send screenshots to a Claude session. |

Other limits: a carousel that mixes videos and images is read as its first video only. Stories, private accounts and anything behind a login are out of scope on purpose.

## The paid fallback (optional): Apify

If Instagram or TikTok declines the anonymous request, and a repository secret named `APIFY_TOKEN` exists, the reader asks Apify (a paid third-party scraping service) for the same public post instead: actor `apify/instagram-scraper` for Instagram, `clockworks/tiktok-scraper` for TikTok. Without the secret this step is skipped and the failure message says so. YouTube never uses it.

To switch it on: **[Graham]** create an Apify account, copy the API token (Settings, API & Integrations), and add it in GitHub under Settings, Secrets and variables, Actions as `APIFY_TOKEN`. Nothing else changes.

Cost (apify.com/pricing and the actor's pricing page, read 19 Dec 2026): the Free plan gives $5 of usage a month, renewing monthly, no card needed. `apify/instagram-scraper` charges $2.70 per 1,000 results on the Free plan, and each link read is one result, so about a quarter of a cent a link: the free $5 covers far more links than Graham will send. The TikTok actor has its own price, shown on its Apify page.

This path was written from Apify's documentation and has not been run with a real token yet. The first real use should be watched.
