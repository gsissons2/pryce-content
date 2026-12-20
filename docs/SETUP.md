# One-time setup

About an hour, mostly logins. Everything lives in one **public** repo, `gsissons2/pryce-content`. It also hosts the images and videos the platforms fetch, on GitHub Pages, so there is no second repo and no GitHub token to make.

- **[Claude does this]** steps need no logins of yours.
- **[Graham]** steps need your accounts. Only you handle passwords, keys and tokens.

Public means anyone can read the repo, including queued posts before they go out. Secrets stay private.

**Where secrets go:** in `pryce-content` on GitHub, Settings, Secrets and variables, Actions. **Secrets** tab for secrets, **Variables** tab for variables. Names must match exactly.

## A. Repo and Pages (done 13 Nov 2026)

- Public repo `gsissons2/pryce-content` created and code pushed.
- `media` branch created (it holds the images and videos, separate from the code).
- Settings, Pages, Source: **GitHub Actions**. Tested with the Redeploy media workflow: media serves at `https://gsissons2.github.io/pryce-content/`.
- Weekly writer set up as a scheduled Claude task, Fridays 14:36 Melbourne.

## B. TikTok and YouTube (Zernio)

TikTok and YouTube keep posts private for apps that have not passed their audit. Zernio's apps have, so we post through it. Free plan: first 2 connected accounts, 60 API calls a minute (we use a handful a day).

1. **[Graham]** Sign up at zernio.com and create an API key (done 14 Nov 2026).
2. **[Graham]** In the Zernio dashboard, connect TikTok (log in as **@prycedigital**) and YouTube (the Google account that owns the **@prycedigital** channel). Allow everything it asks for.
3. **[Graham]** Add the key as secret `ZERNIO_API_KEY` (Settings, Secrets and variables, Actions, New repository secret).
4. **[Graham]** Run Actions, Token check, Run workflow. In the log you want `Zernio: tiktok @prycedigital id=...`, `Zernio: youtube ... id=...`, a line of TikTok privacy levels that includes `PUBLIC_TO_EVERYONE`, and `TikTok preflight (dry run, nothing posted): can publish True` (Zernio checks a sample photo post without creating it). Any problem opens an issue with what to fix.

That is all. The account ids are looked up from the key on every run, so there are no ids to copy. Optional variables: `ZERNIO_TIKTOK_USERNAME` / `ZERNIO_YOUTUBE_USERNAME` only if you ever connect a second TikTok or YouTube account, and `ZERNIO_TIKTOK_PRIVACY` only if Token check says TikTok does not offer `PUBLIC_TO_EVERYONE`.

If a TikTok post is still processing when the run finishes (TikTok can take hours), it is recorded as sent with a note and no link, and is never sent twice. The link shows in the Zernio dashboard.

## C. Instagram (@madebypryce)

1. **[Graham]** In the Instagram app, @madebypryce must be a professional account. Profile, menu, Settings, Account type and tools, Switch to professional account. Creator or Business both work.
2. **[Graham]** Go to developers.facebook.com, log in, My Apps, Create app. Pick the use case for managing messaging and content on Instagram. Name it `Pryce Publisher`. This gives you "Instagram API" with "API setup with Instagram login".
3. **[Graham]** App roles, Roles, Add people, **Instagram Tester**, enter `madebypryce`.
4. **[Graham]** Accept the invite as @madebypryce: open instagram.com in a browser, Settings, Apps and websites, Tester invites, Accept. (Meta moves this page around. If it is not there, search Instagram Help for "tester invite".)
5. **[Graham]** Back in the app: Instagram, API setup with Instagram login. Check the permissions list has `instagram_business_basic`, `instagram_business_content_publish`, `instagram_business_manage_comments` and `instagram_business_manage_messages` (the last two answer "Comment DATES" with a DM, docs/COMMENTS.md). Standard Access is enough because you own the account. No App Review.
6. **[Graham]** Under "Generate access tokens", Add account, log in as @madebypryce, allow. Click Generate token and copy it. It lasts 60 days. Add it as secret `IG_ACCESS_TOKEN`.
7. **[Graham]** The same section shows the account's id. Add it as secret `IG_USER_ID`.
8. **[Graham]** Check it: run Token check. It should print `Instagram: @madebypryce user_id=...`, and that number must equal `IG_USER_ID`. If they differ, use the printed `user_id`.
9. Publishing works in Development mode. For keyword DMs to reach people who are not on the app, switch the app to **Live** (top of the dashboard). Live needs a privacy policy URL (`https://prycedigital.com/privacy`) and a category; Standard Access still needs no App Review. If Meta refuses a DM anyway, the comment gets a public reply with the link instead.

Token check refreshes this token every week, which pushes its expiry out another 60 days. If Instagram ever hands back a different token string, Token check opens an issue and you redo step 6.

## D. LinkedIn (Pryce Digital company page only)

Posts go out only as the company page (linkedin.com/company/prycedigital), never your profile. Posting as a page needs LinkedIn's **Community Management API**, which LinkedIn grants on application (free; needs a registered business, a business email and you as the page's super admin). Until it is granted, every LinkedIn slot is skipped.

1. **[Graham]** In the Pryce Publisher LinkedIn app (steps below if it doesn't exist), Products tab, request **Community Management API**. Fill in the form as Pryce Digital with studio@prycedigital.com. Wait for approval (Development tier first).
2. **[Graham]** Token generator (step 5 below) with scopes `w_organization_social`, `r_organization_social`, `rw_organization_admin`. Add it as secret `LINKEDIN_PAGE_TOKEN` (not `LINKEDIN_ACCESS_TOKEN`, which is the old personal one and is never used).
3. **[Graham]** Add variable `LINKEDIN_ORG_URN` = `urn:li:organization:<id>`. The id is the number in the page admin URL (linkedin.com/company/<id>/admin).
4. **[Graham]** Update `LINKEDIN_TOKEN_EXPIRES` (today plus 60 days). Every 60 days, redo step 2.
5. Writers add a `linkedin` slot and caption to specs again (docs/WRITER.md).

The app setup from before (personal profile) is kept below for reference.

1. **[Graham]** LinkedIn only allows a developer app that is tied to a Company Page. If Pryce Digital has no page yet: linkedin.com, the grid icon (For Business), Create a Company Page. Free.
2. **[Graham]** Go to linkedin.com/developers/apps, Create app. Name `Pryce Publisher`, LinkedIn Page: Pryce Digital, privacy policy URL from your site, a logo. Create.
3. **[Graham]** In the app's Settings tab, verify the app for the page. As the page admin, open the verification link and approve.
4. **[Graham]** Products tab: request **Share on LinkedIn** and **Sign In with LinkedIn using OpenID Connect**. Both are self-serve and normally approved straight away.
5. **[Graham]** Get a token with the token generator: linkedin.com/developers/tools/oauth/token-generator. Pick the app, tick `openid`, `profile`, `w_member_social`, Request access token, log in, Allow, copy the token. If it complains about a redirect URL, add `https://www.linkedin.com/developers/tools/oauth/redirect` in the app's Auth tab under Authorized redirect URLs, then try again.
6. **[Graham]** Add it as secret `LINKEDIN_ACCESS_TOKEN`.
7. **[Graham]** Add **variable** (not secret) `LINKEDIN_TOKEN_EXPIRES`, today plus 60 days as `YYYY-MM-DD`. Example: made on 13 Nov 2026, enter `2027-01-12`.
8. **[Graham]** Run Token check. It prints `LinkedIn: person URN is urn:li:person:...` (the `sub` from LinkedIn's `/v2/userinfo`).
9. Optional: add that whole `urn:li:person:...` as secret `LINKEDIN_PERSON_URN`. Without it the publisher reads it from the token each run.

Every 60 days: redo steps 5, 6 and 7. Self-serve LinkedIn tokens cannot be refreshed. Token check opens an issue 10 days before expiry.

## E. Test it

1. **[Graham]** Actions, Publish, Run workflow. Leave **dry_run** ticked. In **now**, put a time after a queued spec's schedule, for example `2026-11-17T19:05:00+11:00`. Run.
2. Open the run, then the Publish step. It lists every request it would send (Instagram, LinkedIn, Zernio) with tokens hidden. Nothing is posted, pushed or deployed.
3. If it says "Nothing due", no spec in `queue/` has a time before **now**. Pick a later time.
4. **[Graham]** Run Token check. You want four identity lines (Instagram, LinkedIn, TikTok, YouTube) and no warnings.
5. **[Graham]** First real post: merge a spec scheduled 30 minutes ahead for one platform and watch the next Publish runs. The spec file gets a `published` entry with the link.

## F. Telegram approvals (about 5 minutes)

Each weekly batch arrives in Telegram as photo albums with **Approve all** and **Hold** buttons. If you do nothing, the batch is merged automatically 24 hours after its render checks pass, and its posts go out on schedule (Graham's choice, 18 Dec 2026). **Hold** labels the PR `on-hold`, and it then waits until you tap Approve (or remove the label). Approve merges straight away. A batch with failed checks is never merged. Only your chat can approve or hold. To change the wait, set the repository variable `AUTO_APPROVE_HOURS` (for example `12`); `off` switches auto-approve off.

1. **[Graham]** In Telegram, open **@BotFather**, send `/newbot`, give it a name (for example `Pryce Posts`) and a username ending in `bot`. BotFather replies with a token.
2. **[Graham]** In GitHub, Settings, Secrets and variables, Actions, New repository secret: name `TELEGRAM_BOT_TOKEN`, value the token.
3. **[Graham]** In Telegram, open your new bot and send it `/start`.
4. Within 10 minutes the bot replies with your chat id (or run **Telegram approvals** from the Actions tab to make it reply now).
5. **[Graham]** Add a second secret: `TELEGRAM_CHAT_ID`, value that number.
6. Done. The next batch is sent to you as soon as it renders. Send `/pending` to the bot at any time to see batches still waiting.

Taps are picked up every 10 minutes, so an approval can take up to 10 minutes (sometimes 20 when GitHub is busy) to show as merged.

## All secrets and variables

| Name | Type | What |
|---|---|---|
| `ZERNIO_API_KEY` | secret | Zernio API key |
| `ZERNIO_TIKTOK_USERNAME` | variable, optional | only if Zernio has more than one TikTok account |
| `ZERNIO_YOUTUBE_USERNAME` | variable, optional | only if Zernio has more than one YouTube account |
| `IG_ACCESS_TOKEN` | secret | Instagram token (60 days, refreshed weekly) |
| `IG_USER_ID` | secret | Instagram account id (`user_id`) |
| `LINKEDIN_ACCESS_TOKEN` | secret | LinkedIn token (60 days, cannot refresh) |
| `LINKEDIN_PERSON_URN` | secret, optional | `urn:li:person:...` (read from the token if unset) |
| `LINKEDIN_TOKEN_EXPIRES` | variable | LinkedIn token expiry, `YYYY-MM-DD` |
| `ZERNIO_TIKTOK_PRIVACY` | variable, optional | TikTok privacy level, default `PUBLIC_TO_EVERYONE` |
| `IG_REELS_UPLOAD` | variable, optional | `url` to always send Reels by link instead of direct upload |
| `FB_PAGE_ID` | secret | Pryce Digital Facebook Page id (section J) |
| `FB_PAGE_TOKEN` | secret | Page access token, never expires (section J) |
| `FB_MIRROR_INSTAGRAM` | variable, optional | `off` stops Facebook posting at every Instagram time |
| `LINKEDIN_PAGE_TOKEN` | secret | LinkedIn token with `w_organization_social` (section D) |
| `LINKEDIN_ORG_URN` | variable | `urn:li:organization:<id>` of the Pryce Digital page |
| `AUTO_APPROVE_HOURS` | variable, optional | hours before an un-held batch merges itself (default 24, `off`) |
| `TELEGRAM_BOT_TOKEN` | secret | Telegram bot token from @BotFather |
| `TELEGRAM_CHAT_ID` | secret | your Telegram chat id (the bot tells you) |
| `APIFY_TOKEN` | secret | optional: paid fallback for the link reader when Instagram or TikTok declines (docs/LINKS.md) |
| `GMAIL_USER` | secret | mailbox for the inbox report, `studio@prycedigital.com` |
| `GMAIL_APP_PASSWORD` | secret | Google app password for that mailbox (section I) |
| `ANTHROPIC_API_KEY` | secret, optional | lets Claude sort inbox emails no rule knows (section I, step 4) |
| `SWIPE_TOKEN` | secret, optional | Facebook Login token for the weekly swipe file (section K) |
| `SWIPE_IG_USER_ID` | secret, optional | Instagram account id seen through the Facebook Page (section K) |
| `WEEKLY_REVIEW` | variable, optional | `off` stops the Monday review (on by default since 18 Dec 2026) |

The workflows use GitHub's built-in token for everything inside the repo, so there is no GitHub token to create.


## G. Outside timer (keeps posts on time)

GitHub runs scheduled jobs only every few hours on busy days, and Publish drops a slot that is more than 6 hours late. A free cron-job.org job starts the Tick workflow every 10 minutes, which starts the Telegram poll and Publish.

1. Make a GitHub token: github.com/settings/personal-access-tokens/new. Name it "pryce-content tick". Expiration: 1 year. Repository access: Only select repositories, pryce-content. Permissions, Repository: Actions, Read and write. Generate and copy it.
2. Make a free account at cron-job.org and choose Create cronjob.
3. Title: Pryce tick. URL: https://api.github.com/repos/gsissons2/pryce-content/actions/workflows/tick.yml/dispatches
4. Schedule: every 10 minutes.
5. Advanced tab. Request method: POST. Headers: Authorization = Bearer (then a space and the token), Accept = application/vnd.github+json, X-GitHub-Api-Version = 2022-11-28. Request body: {"ref":"main"}
6. Save, then use Test run. A 204 response means it worked, and a Tick run appears under the Actions tab.

Put a reminder in your calendar for 11 months' time to renew the token and paste the new one into the cron-job.org header.


## H. Feedback from Telegram

Any plain message Graham sends the bot (not a /command) is saved as a comment on the open GitHub issue labelled `content-feedback`, titled "Content feedback (from Telegram)". If he replies to a post's preview, the comment names that post. Whoever makes the next batch reads that issue first, applies the notes, and closes it.


## I. Inbox report on Telegram (about 5 minutes)

At 9am, 1pm and 5pm Melbourne time the bot sends a report on the studio@prycedigital.com inbox in three parts: **Needs you** (rare, each with the reason), **Done for you** (what Claude dealt with; any reply is saved in Drafts, never sent) and what was filed, plus anything marked **Action needed**. It reads the mailbox with a Google app password, which only works for mail and can be removed at any time.

1. **[Graham]** Signed in as studio@prycedigital.com, open https://myaccount.google.com/apppasswords (2-Step Verification must be on). Create one called `Inbox report`. Google shows a 16-letter password once.
2. **[Graham]** In GitHub, Settings, Secrets and variables, Actions, add two repository secrets: `GMAIL_USER` = `studio@prycedigital.com` and `GMAIL_APP_PASSWORD` = the 16 letters.
3. **[Graham]** Actions, Inbox report, Run workflow, tick **force**. A report should arrive in Telegram within a minute.
4. **[Graham, optional]** At https://platform.claude.com/settings/keys create an API key called `Inbox triage` and add it as the repository secret `ANTHROPIC_API_KEY`. Claude Opus 5.5 at low effort reads only the emails no rule knows (at most 25 a run), so it costs cents a day.

The folders and which senders go where are in `config/inbox-rules.json`. `"autofile"` is `true`, so each run also files new mail that matches a rule: it adds the folder's label and takes the email out of the inbox. Set it to `false` and the report only reads the mailbox.

Mail no rule knows goes through `publish/inbox_triage.py`. Bounces, no-reply senders and mailing lists are filed straight away. With `ANTHROPIC_API_KEY` set, Claude reads the rest and either files it, handles it (files it and saves a reply draft when one helps) or leaves it in the inbox labelled **Needs Graham** with a one-line reason. Without the key those emails wait in the inbox under "Not sorted yet". It never deletes, sends or clicks anything, and it leaves alone anything labelled **Action needed** or **Needs Graham**. Email text goes to the Claude API only when the key is set.

This repo is public, so the report script never prints senders, subjects or counts to the Actions log.


## J. Facebook Page (about 15 minutes)

**Simplest setup (used since 19 Dec 2026): one secret, `FB_USER_TOKEN`.** The Meta app "Pryce Publisher"
is authorised for the Pryce Digital Page and @madebypryce only. Make a user token in the Graph API Explorer
(app Pryce Publisher, permissions: pages_show_list, pages_read_engagement, pages_manage_posts,
pages_manage_engagement, pages_read_user_content, pages_manage_metadata, business_management,
instagram_basic, instagram_content_publish, instagram_manage_comments, instagram_manage_insights,
instagram_manage_messages), open it in the Access Token Debugger, press **Extend Access Token**, and save
the long-lived token as the `FB_USER_TOKEN` secret. `publish/metaauth.py` then gets the Page token at run time
and fills FB_PAGE_*, IG_* (Instagram through graph.facebook.com) and SWIPE_* for every workflow. It refuses
to fill anything unless the token returns Page 1424105964130333 with @madebypryce (17841416529103196) linked.
The user token lasts about 60 days; the weekly token check warns when it stops working.

Every post that has an Instagram slot also goes to the Pryce Digital Facebook Page at the same time: carousels as a multi-photo post, videos as a Page Reel. Keyword comments there get the same DM as on Instagram.

1. **[Graham]** If there is no Pryce Digital Facebook Page yet: facebook.com, Menu, Page, Create. Name `Pryce Digital`, category Web Designer, then add the logo, prycedigital.com and studio@prycedigital.com. Location just Melbourne.
2. **[Graham]** In the same Meta app (Pryce Publisher), Use cases, Add use case, **Manage everything on your Page**. Add the permissions `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, `pages_manage_engagement` and `pages_messaging`.
3. **[Graham]** Open developers.facebook.com/tools/explorer. Pick the app, User token, tick those permissions, Generate Access Token, allow the Pryce Digital Page.
4. **[Graham]** Click the blue info icon next to the token, Open in Access Token Tool, **Extend Access Token** (makes a 60-day user token). Paste that long token back into the Explorer.
5. **[Graham]** In the Explorer, run `me/accounts`. Copy the Page's `id` into secret `FB_PAGE_ID` and its `access_token` into secret `FB_PAGE_TOKEN`. A Page token made from a long-lived user token does not expire.
6. **[Graham]** Run Token check. It should print `Facebook: page Pryce Digital id=...`.

## K. Swipe file (optional, about 5 minutes once Meta is set up)

The Friday swipe file (`publish/swipe.py`) reads other accounts' public Reel numbers through Instagram's Business Discovery. Meta only offers that through the Instagram API with **Facebook** Login, so it needs a different token from the publisher's.

1. In the same Meta app, add the "Facebook Login for Business" product if it isn't there.
2. In Graph API Explorer, pick the app, add `instagram_basic`, `pages_show_list` and `business_management`, and generate a user token as yourself. Exchange it for a long-lived one (Access Token Debugger, Extend).
3. Ask the Explorer `me/accounts?fields=instagram_business_account` and copy the `instagram_business_account.id` of the Pryce Page.
4. Add the secrets `SWIPE_TOKEN` (the long-lived token) and `SWIPE_IG_USER_ID` (that id).
5. Actions, Swipe file, Run workflow. It opens a "swipe-file" issue and lists any account in `config/swipe.json` it couldn't read.

Until these are set the run skips quietly, and the writer finds reference Reels by web search instead (WRITER.md).

## L. Lane accounts (connect one at a time)

Three lane accounts post beside the main one: `motels` ("Motel Website Fixes"), `parks` ("Park and B&B Website
Fixes") and `trades` ("Tradie Website Fixes"), each "by Pryce Digital". Facebook Pages and YouTube channels come
first, Instagram later, TikTok last. Their posts live in `queue/lanes/<lane>/` and carry `"account": "<lane>"`.

A fourth lane, `sissons` ("Sissons Design", @sissonsdesign, no Pryce byline), posts Graham's own portfolio
carousels to Instagram. It connects exactly like the Instagram step below: make @sissonsdesign a professional
account, create a "Sissons Design" Facebook Page and link the account to it, re-issue `FB_USER_TOKEN` with that
Page and account ticked (keep Pryce Digital and @madebypryce ticked), run Token check, then put the Page id in
`lanes.sissons.targets.facebook` and the Instagram id in `lanes.sissons.targets.instagram`. Each Instagram post
also goes to that Page (set `FB_MIRROR_INSTAGRAM` only if you want that off for every account). To rebuild the
pictures after the website changes: `python engine/portfolio.py --site <grahamsissons-site checkout>`.

Everything about where a lane posts is in **`config/accounts.json`**, under `lanes.<lane>.targets`. The four
values are ids, not secrets, and all start empty:

| Key | What goes in it | Where the id comes from |
|---|---|---|
| `facebook` | The lane's Facebook Page id (digits) | Token check prints it, step 3 below |
| `instagram` | The id of the Instagram account linked to that Page | Token check prints it beside the Page |
| `youtube` | Zernio's account id for the lane's YouTube channel | Token check prints `Zernio: youtube ... id=...` |
| `tiktok` | Zernio's account id for the lane's TikTok account | Token check prints `Zernio: tiktok ... id=...` |

While a value is empty that lane's posts for that platform **wait**: the publisher skips them quietly
("waiting: account not connected"), nothing is rendered or voiced, nothing fails, and they never go to the main
account. A slot more than 6 hours old is not posted late, so connect the account before the dates you want.
The main account's ids cannot be used as a lane's (the config is refused), and a lane post only ever goes to
the id listed here.

**Facebook Page**

1. **[Graham]** Create the Page (facebook.com, Menu, Pages, Create), e.g. `Motel Website Fixes`, category Web Designer. In the intro say "by Pryce Digital".
2. **[Graham]** Make `FB_USER_TOKEN` again exactly as in section J, and when Facebook asks which Pages the app may use, **tick the new Page as well as Pryce Digital**. A token only covers the Pages ticked when it was made, so the old token cannot see a Page created after it. Extend it and save it over the `FB_USER_TOKEN` secret. Keep Pryce Digital and @madebypryce ticked, or the main account stops posting.
3. **[Graham]** Run Actions, Token check. The log prints `Meta login: the token also covers Page 'Motel Website Fixes' (1234567890), ...`.
4. Put that number in `config/accounts.json` at `lanes.motels.targets.facebook` and merge. The next Token check prints `Meta login: lane motels uses Page 'Motel Website Fixes' (1234567890).`

**Instagram (later)**: make the Instagram account a professional account, link it to the lane's Page (Page
settings, Linked accounts), re-issue `FB_USER_TOKEN` once more with the Instagram account ticked, run Token
check, and put the `Instagram account` id printed beside the Page in `targets.instagram`. It is only used if it
is the account linked to that lane's own Page.

**YouTube (and TikTok, last)**

1. **[Graham]** First, before connecting anything new: set the repository variables `ZERNIO_YOUTUBE_USERNAME` (and `ZERNIO_TIKTOK_USERNAME`) to the **main** account's name as Token check prints it. With two channels connected and neither that variable nor a lane id set, the publisher cannot tell which one is main and stops main YouTube posts rather than guess.
2. **[Graham]** Create the channel, then in zernio.com, Accounts, connect it. Zernio's free plan allows 2 connected accounts (already used by the main TikTok and YouTube), so lanes need a paid plan.
3. **[Graham]** Run Token check. It prints `Zernio: youtube @<channel> id=<id>` for every connected account.
4. Put the new channel's `id` in `targets.youtube` for that lane and merge. From then on the main account ignores that id and the lane uses only that id.

**Links.** Writers still write the plain address (`prycedigital.com/audit`). The publisher adds the lane as an
account tag: `https://prycedigital.com/go/fb/<post id>?a=motels` on Facebook, `prycedigital.com/go/yt/motels`
on YouTube. For a lane's profile link use
`python -c "from publish import links; print(links.tracked('facebook', 'motels', 'bio', account='motels'))"`.

**Reports.** The daily socials report and the goal tracker count lane views in the total and add a line per
account once a lane has posted.

