"""Send a code PR's test renders to Graham's Telegram as samples to look at.

    python -m publish.samples --pr 11 --summary preview-summary.json

Unlike a weekly batch there is nothing to approve: no buttons, and the bot refuses
Approve on non-week PRs anyway. Reuses the bot and post layout from publish.telegram.
"""
import argparse, json, os, sys
from pathlib import Path

from publish.telegram import Bot, TelegramError, send_grid, send_post


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m publish.samples")
    ap.add_argument("--pr", type=int, required=True)
    ap.add_argument("--summary", required=True)
    args = ap.parse_args(argv)
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("Telegram not set up, skipping samples.")
        return 0
    p = Path(args.summary)
    summary = json.loads(p.read_text()) if p.is_file() else {}
    posts = summary.get("posts", [])
    if not posts:
        print("No samples to send.")
        return 0
    bot = Bot(token)
    try:
        bot.call("sendMessage", {"chat_id": chat_id, "text": (
            f"Sample from PR #{args.pr}, for you to look at. Not a batch, nothing posts from this. "
            "Reply here with what to change.")})
        send_grid(bot, chat_id, summary)
        if summary.get("grid") and len(posts) > 4:
            # a grid test: the covers are the point, the full posts are in the PR preview
            covers = [p["images"][0] for p in posts if p.get("images")][:10]
            if len(covers) >= 2:
                bot.call("sendMediaGroup", {"chat_id": chat_id, "media": [{"type": "photo", "media": u} for u in covers]}, timeout=90)
            bot.call("sendMessage", {"chat_id": chat_id, "text": f"Full slides and videos: https://github.com/gsissons2/pryce-content/pull/{args.pr}"})
        else:
            for post in posts:
                send_post(bot, chat_id, post)
    except TelegramError as e:
        print(f"::warning::{e}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
