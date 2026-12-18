# Comment keyword replies ("Comment AUDIT")

Posts can end with "Comment AUDIT" instead of "link in bio" (`data.cta: "comment"`). Anyone who comments the word AUDIT gets an automatic answer, set up once in Zernio:

| Platform | What happens | Why |
|---|---|---|
| Instagram | A private DM with the set's link, and a public "Sent you a DM" reply | Our own Meta app (publish/replies.py, workflow Comment DMs, every 10 min). Free, no Zernio. |
| Facebook | The same as Instagram | Same script, with the Page token. |
| TikTok | A public reply pointing to the link in bio | TikTok doesn't let apps DM someone from a comment (Dec 2026). |
| YouTube | A public reply with prycedigital.com/book | YouTube has no DMs. |

Each person is answered once. The keyword is matched as a whole word, so "great audit tips" triggers it too, but "auditor" doesn't.

Text, keyword and button live in `config/comment-automations.json`.

## Instagram and Facebook (our own app, 18 Dec 2026)

Graham chose (18 Dec) to answer Instagram and Facebook comments with our own Meta app instead of paying Zernio for a third account. `publish/replies.py` runs every Tick: it reads comments from the last 7 days, and each comment holding a keyword (whole word, any case) gets a private reply with the set's `dmMessage` plus its button link, then the public `commentReply`. A comment we already replied to publicly is skipped, so nobody is answered twice. If Meta refuses the private reply, the public reply carries the link instead. A set can hold its own `facebook` texts; without them Facebook uses the `instagram` ones. New keywords work as soon as they are in the config, with nothing to recreate. It does nothing until the Instagram secrets (SETUP.md section C, with the comment and message permissions) or Facebook secrets (section J) are set.

## TikTok and YouTube (Zernio)

1. Actions, **Comment replies**, Run workflow with `apply` unticked: the log says what it would create for each connected platform.
2. Run it again with `apply` ticked. It creates only what's missing and never edits or deletes. To change one later, delete it in the Zernio dashboard (Automations) and run again.

## Post keywords (9 Dec 2026)

Graham chose (9 Dec) to end every post on "Comment WORD" instead of "DM us WORD": a comment is a smaller step than a DM with a web address, and it is the one ask that works on Instagram, TikTok and YouTube Shorts. The words are a second keyword set in `config/comment-automations.json` (DATES, SPEED, DOGS, ROOF, STEPS, PIPE). Add a new post's word to that list, then delete and recreate the "Post keywords" automations in Zernio (run the workflow with `apply`).

## Status

- TikTok and YouTube: **on** since 8 Dec 2026 (public replies created in Zernio).
- Instagram and Facebook: **on** as soon as their secrets are set (publish/replies.py).

- Post keywords (DATES, SPEED, DOGS, ROOF, STEPS, PIPE): TikTok and YouTube created 9 Dec. Instagram gets its DM automation when Instagram is connected in Zernio (Instagram slots skip until then, so no Instagram post asks for a comment before it can be answered).
