# Comment keyword replies ("Comment AUDIT")

Posts can end with "Comment AUDIT" instead of "link in bio" (`data.cta: "comment"`). Anyone who comments the word AUDIT gets an automatic answer, set up once in Zernio:

| Platform | What happens | Why |
|---|---|---|
| Instagram | A private DM with a "Book a free review" button, and a public "Sent you a DM" reply | Meta's API allows a private reply to a commenter. Needs Instagram connected in Zernio. |
| TikTok | A public reply pointing to the link in bio | TikTok doesn't let apps DM someone from a comment (Dec 2026). |
| YouTube | A public reply with prycedigital.com/book | YouTube has no DMs. |

Each person is answered once. The keyword is matched as a whole word, so "great audit tips" triggers it too, but "auditor" doesn't.

Text, keyword and button live in `config/comment-automations.json`.

## Turn it on

1. **[Graham]** Instagram only: in the Zernio dashboard, connect Instagram (@madebypryce, a Business or Creator account linked to a Facebook Page). It's the third Zernio account, so about US$6 a month.
2. Actions, **Comment replies**, Run workflow with `apply` unticked: the log says what it would create for each connected platform.
3. Run it again with `apply` ticked. It creates only what's missing and never edits or deletes. To change one later, delete it in the Zernio dashboard (Automations) and run again.

## Post keywords (9 Dec 2026)

Graham chose (9 Dec) to end every post on "Comment WORD" instead of "DM us WORD": a comment is a smaller step than a DM with a web address, and it is the one ask that works on Instagram, TikTok and YouTube Shorts. The words are a second keyword set in `config/comment-automations.json` (DATES, SPEED, DOGS, ROOF, STEPS, PIPE). Add a new post's word to that list, then delete and recreate the "Post keywords" automations in Zernio (run the workflow with `apply`).

## Status

- TikTok and YouTube: **on** since 8 Dec 2026 (public replies created in Zernio).
- Instagram: **off** until Instagram is connected in Zernio (step 1), then run step 3 again.

- Post keywords (DATES, SPEED, DOGS, ROOF, STEPS, PIPE): TikTok and YouTube created 9 Dec. Instagram gets its DM automation when Instagram is connected in Zernio (Instagram slots skip until then, so no Instagram post asks for a comment before it can be answered).
