"""Send a code PR's test renders to Graham's Telegram as samples to look at.

    python -m publish.samples --pr 11 --summary preview-summary.json

Unlike a weekly batch there is nothing to approve: no buttons, and the bot refuses
Approve on non-week PRs anyway. Reuses the bot and post layout from publish.telegram.
"""
import argparse, json, os, sys
from pathlib import Path

from publish.telegram import Bot, TelegramError, send_post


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
    posts = json.loads(p.read_text()).get("posts", []) if p.is_file() else []
    if not posts:
        print("No samples to send.")
        return 0
    bot = Bot(token)
    try:
        bot.call("sendMessage", {"chat_id": chat_id, "text": (
            f"Sample from PR #{args.pr}, for you to look at. Not a batch, nothing posts from this. "
            "Reply here with what to change.")})
        for post in posts:
            send_post(bot, chat_id, post)
    except TelegramError as e:
        print(f"::warning::{e}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
