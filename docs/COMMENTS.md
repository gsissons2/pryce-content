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

Until step 3 is done, don't write `"cta": "comment"` in any spec: the posts would ask for comments nobody answers.
