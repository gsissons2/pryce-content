"""Approve weekly batches from Telegram instead of GitHub.

Two commands, both run in GitHub Actions:

    python -m publish.telegram notify --pr 12 --summary summary.json
        Sends the PR's rendered posts to Graham's Telegram chat (slides as an album, videos as
        their cover plus a link), then one message with Approve and Hold buttons.

    python -m publish.telegram poll
        Reads button taps and messages sent to the bot since the last run. A message from Graham
        holding an Instagram, TikTok or YouTube link starts the Link reader workflow once per link
        (publish/linkintake.py, docs/LINKS.md) instead of being saved as feedback. Approve merges the PR
        (merge = approval, exactly as before). Hold labels the PR "on-hold" so it waits for Approve.
        "/pending" lists open batches. Then auto-approves: a batch whose render checks passed at
        least AUTO_APPROVE_HOURS ago (default 24, "off" disables) and that isn't on hold is merged,
        so posting never stalls waiting for a tap (Graham's choice, 18 Dec 2026).

Secrets: TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID. Without them both commands do nothing and
exit 0, so the workflows stay green before setup. Only TELEGRAM_CHAT_ID can approve anything.

The bot token sits in the request path, so no URL is ever printed or put in an error.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import requests

from . import linkintake

API = "https://api.telegram.org"
GITHUB = "https://api.github.com"
FEEDBACK_LABEL = "content-feedback"
MEDIA_RAW = "https://raw.githubusercontent.com/gsissons2/pryce-content/media/"
PREVIEW_CHECK = "preview"  # job name in render-preview.yml
HOLD_LABEL = "on-hold"
DEFAULT_AUTO_HOURS = 24


class TelegramError(Exception):
    pass


# ---------------------------------------------------------------- transport

def _default_post(url: str, payload: dict, timeout: float) -> tuple[int, Any]:
    try:
        r = requests.post(url, json=payload, timeout=timeout)
    except requests.RequestException as e:  # never include the URL: it holds the token
        raise TelegramError(f"network error ({type(e).__name__})") from None
    try:
        body = r.json()
    except ValueError:
        body = {}
    return r.status_code, body


class Bot:
    def __init__(self, token: str, post: Callable[[str, dict, float], tuple[int, Any]] = _default_post,
                 sleep: Callable[[float], None] = time.sleep):
        self.token = token
        self._post = post
        self._sleep = sleep

    def call(self, method: str, payload: dict, timeout: float = 30) -> Any:
        # Telegram allows about one message a second per chat. When it says "slow down" (429),
        # wait as long as it asks and try again, so a long batch always arrives whole.
        for _ in range(8):
            status, body = self._post(f"{API}/bot{self.token}/{method}", payload, timeout)
            if status != 429:
                break
            wait = (body.get("parameters") or {}).get("retry_after", 5)
            self._sleep(min(float(wait), 60) + 0.5)
        if status != 200 or not body.get("ok"):
            desc = str(body.get("description", ""))[:300].replace(self.token, "***")
            raise TelegramError(f"Telegram {method}: HTTP {status} {desc}")
        return body.get("result")


class GitHub:
    def __init__(self, repo: str, token: str, session=None):
        self.repo = repo
        self.s = session or requests.Session()
        self.s.headers.update({"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})

    def _get(self, path: str):
        r = self.s.get(f"{GITHUB}/repos/{self.repo}/{path}", timeout=30)
        r.raise_for_status()
        return r.json()

    def pr(self, n: int) -> dict:
        return self._get(f"pulls/{n}")

    def open_prs(self) -> list[dict]:
        return self._get("pulls?state=open&per_page=50")

    def preview_check(self, sha: str) -> tuple[str, datetime | None]:
        """('success'|'failure'|'pending'|'missing', when it completed) for the Render preview job on this commit."""
        runs = self._get(f"commits/{sha}/check-runs?per_page=100").get("check_runs", [])
        mine = [r for r in runs if r.get("name") == PREVIEW_CHECK]
        if not mine:
            return "missing", None
        r = mine[0]
        if r.get("status") != "completed":
            return "pending", None
        done = None
        if r.get("completed_at"):
            done = datetime.fromisoformat(str(r["completed_at"]).replace("Z", "+00:00"))
        return ("success" if r.get("conclusion") == "success" else "failure"), done

    def preview_state(self, sha: str) -> str:
        return self.preview_check(sha)[0]

    def set_hold(self, n: int, on: bool) -> None:
        if on:
            self.s.post(f"{GITHUB}/repos/{self.repo}/issues/{n}/labels", json={"labels": [HOLD_LABEL]}, timeout=30)
        else:
            self.s.delete(f"{GITHUB}/repos/{self.repo}/issues/{n}/labels/{HOLD_LABEL}", timeout=30)

    def preview_summary(self, n: int) -> dict | None:
        """The batch summary the render job saved on the media branch, or None."""
        r = self.s.get(f"{MEDIA_RAW}previews/pr-{n}/summary.json", timeout=30)
        if r.status_code != 200:
            return None
        try:
            return r.json()
        except ValueError:
            return None

    def feedback_issue(self) -> int:
        """The open "Content feedback" issue, created the first time it's needed."""
        for issue in self._get(f"issues?state=open&labels={FEEDBACK_LABEL}&per_page=10"):
            return issue["number"]
        r = self.s.post(f"{GITHUB}/repos/{self.repo}/issues", timeout=30, json={
            "title": "Content feedback (from Telegram)", "labels": [FEEDBACK_LABEL],
            "body": "Graham's notes on posts, sent to the Telegram bot. Read these before making the next batch, "
                    "and close this issue once everything here has been dealt with (a new one opens next time)."})
        r.raise_for_status()
        return r.json()["number"]

    def merge(self, n: int, sha: str) -> None:
        r = self.s.put(f"{GITHUB}/repos/{self.repo}/pulls/{n}/merge",
                       json={"merge_method": "squash", "sha": sha}, timeout=30)
        if r.status_code != 200:
            raise TelegramError(f"GitHub merge of PR #{n}: HTTP {r.status_code} {r.text[:200]}")

    def comment(self, n: int, body: str) -> None:
        self.s.post(f"{GITHUB}/repos/{self.repo}/issues/{n}/comments", json={"body": body}, timeout=30)

    def link_keys(self) -> set[str]:
        """Keys (tg-<message id>-<n>) of Link reader runs already started, read from the run titles."""
        r = self.s.get(f"{GITHUB}/repos/{self.repo}/actions/workflows/{linkintake.WORKFLOW}/runs?per_page=100", timeout=30)
        if r.status_code != 200:
            return set()
        return {w for run in r.json().get("workflow_runs", []) for w in str(run.get("display_title", "")).split()
                if w.startswith("tg-")}

    def dispatch_link(self, url: str, key: str, note: str = "") -> None:
        ref = os.environ.get("LINK_REF") or "main"
        r = self.s.post(f"{GITHUB}/repos/{self.repo}/actions/workflows/{linkintake.WORKFLOW}/dispatches", timeout=30,
                        json={"ref": ref, "inputs": {"url": url, "note": note[:500], "source": key}})
        if r.status_code >= 300:
            raise TelegramError(f"GitHub didn't start the Link reader: HTTP {r.status_code}")


# ---------------------------------------------------------------- notify

PLATFORM_NAMES = {"instagram": "Instagram", "tiktok": "TikTok", "youtube": "YouTube", "linkedin": "LinkedIn",
                  "facebook": "Facebook"}


def _caption(post: dict) -> str:
    """Short caption under the album: which post, when, and whether it passed its checks."""
    sched = post.get("schedule") or {}
    lines = [f"{post['id']} ({post.get('format', '?')})"]
    for platform, when in sorted(sched.items(), key=lambda kv: kv[1]):
        lines.append(f"{PLATFORM_NAMES.get(platform, platform)}: {str(when).replace('T', ' ')[:16]}")
    pp = post.get("prepost") or {}
    if pp:
        lines.append(f"Pre-post check: {pp.get('score')}/100" + (f". Fix first: {pp['top'][0]}" if pp.get("top") else ""))
    if post.get("status") == "HOLD":
        lines.append("HELD: pre-post score too low, this batch won't post until it's fixed.")
    elif post.get("status") != "PASS":
        lines.append("CHECKS FAILED, this batch can't be approved until it's fixed.")
    return "\n".join(lines)[:1000]


def _caption_messages(post: dict) -> list[str]:
    """The text each platform will show, grouped when platforms share the same text."""
    caps = post.get("captions") or ({"instagram": post["caption"]} if post.get("caption") else {})
    groups: dict[str, list[str]] = {}
    for platform, text in caps.items():
        groups.setdefault(text.strip(), []).append(PLATFORM_NAMES.get(platform, platform))
    out = []
    for text, names in groups.items():
        msg = f"{' / '.join(names)} caption:\n\n{text}"
        out += [msg[i:i + 4000] for i in range(0, len(msg), 4000)]
    return out


def send_post(bot: Bot, chat_id: str, post: dict) -> None:
    images = post.get("images") or []
    cap = _caption(post)
    if post.get("video"):
        try:
            payload = {"chat_id": chat_id, "video": post["video"], "caption": cap, "supports_streaming": True}
            bot.call("sendVideo", payload, timeout=120)
        except TelegramError:
            bot.call("sendMessage", {"chat_id": chat_id, "text": f"{cap}\n\nVideo (too big to show here): {post['video']}"})
    elif len(images) >= 2:
        media = [{"type": "photo", "media": u} for u in images[:10]]
        media[0]["caption"] = cap
        bot.call("sendMediaGroup", {"chat_id": chat_id, "media": media}, timeout=90)
    elif images:
        bot.call("sendPhoto", {"chat_id": chat_id, "photo": images[0], "caption": cap}, timeout=60)
    else:
        bot.call("sendMessage", {"chat_id": chat_id, "text": cap})
    for text in _caption_messages(post):
        bot.call("sendMessage", {"chat_id": chat_id, "text": text})


def send_grid(bot: Bot, chat_id: str, summary: dict) -> None:
    """The Instagram grid these posts make, newest top left, with any cover-rotation problems."""
    if not summary.get("grid"):
        return
    notes = summary.get("gridNotes") or []
    cap = "How these posts sit on the Instagram grid (newest top left)."
    cap += ("\n\nRepeats to fix:\n- " + "\n- ".join(notes)) if notes else " No two neighbours share a cover style."
    try:
        bot.call("sendPhoto", {"chat_id": chat_id, "photo": summary["grid"], "caption": cap[:1000]}, timeout=60)
    except TelegramError as e:
        print(f"::warning::grid not sent: {e}")


def notify(bot: Bot, chat_id: str, pr: int, summary: dict, pr_url: str = "") -> int:
    posts = summary.get("posts", [])
    if not posts:
        return 0
    bot.call("sendMessage", {"chat_id": chat_id, "text": f"Batch to approve: {len(posts)} posts (PR #{pr})."})
    send_grid(bot, chat_id, summary)
    for post in posts:
        send_post(bot, chat_id, post)
    failed = any(p.get("status") != "PASS" for p in posts)
    text = (f"Some checks failed, so batch #{pr} can't go out yet." if failed
            else f"That's all {len(posts)} posts in batch #{pr}. Approve to post them on schedule, or hold."
            if auto_hours() is None
            else f"That's all {len(posts)} posts in batch #{pr}. They go out on schedule automatically in "
                 f"{auto_hours():g} hours unless you tap Hold. Approve skips the wait.")
    payload = {"chat_id": chat_id, "text": text}
    if not failed:
        payload["reply_markup"] = {"inline_keyboard": [[{"text": "Approve all", "callback_data": f"approve:{pr}"},
                                                        {"text": "Hold", "callback_data": f"hold:{pr}"}]]}
    bot.call("sendMessage", payload)
    return 0


# ---------------------------------------------------------------- poll

def _reply(bot: Bot, chat_id, text: str, callback_id: str | None = None):
    if callback_id:
        bot.call("answerCallbackQuery", {"callback_query_id": callback_id})
    bot.call("sendMessage", {"chat_id": chat_id, "text": text})


def is_batch(pr: dict) -> bool:
    """Only weekly post batches (branches week/...) can be approved from Telegram, never code changes."""
    return str((pr.get("head") or {}).get("ref", "")).startswith("week/")


def approve(gh: GitHub, n: int) -> str:
    pr = gh.pr(n)
    if not is_batch(pr):
        return f"PR #{n} isn't a batch of posts, so it can't be approved from here."
    if pr.get("merged"):
        return f"PR #{n} is already approved."
    if pr.get("state") != "open":
        return f"PR #{n} is closed, nothing to approve."
    sha = pr["head"]["sha"]
    state = gh.preview_state(sha)
    if state == "pending":
        return f"PR #{n} is still rendering. Try again in a few minutes."
    if state != "success":
        return f"PR #{n} has failed or missing render checks, so it can't be approved. Open it on GitHub to see why."
    gh.merge(n, sha)
    gh.comment(n, "Approved from Telegram.")
    return f"Approved. PR #{n} is merged and its posts go out on schedule."


def auto_hours() -> float | None:
    raw = os.environ.get("AUTO_APPROVE_HOURS", "").strip().lower()
    if raw in ("off", "false", "no", "0"):
        return None
    try:
        return float(raw) if raw else DEFAULT_AUTO_HOURS
    except ValueError:
        return DEFAULT_AUTO_HOURS


def on_hold(pr: dict) -> bool:
    return any((lab or {}).get("name") == HOLD_LABEL for lab in pr.get("labels") or [])


def auto_approve(bot: Bot, gh: GitHub, chat_id: str, now: datetime | None = None) -> list[int]:
    """Merge every batch that passed its render checks long enough ago and isn't on hold."""
    hours = auto_hours()
    if hours is None:
        return []
    now = now or datetime.now(timezone.utc)
    merged = []
    for p in gh.open_prs():
        n = p.get("number")
        if not is_batch(p) or p.get("draft") or on_hold(p):
            continue
        sha = (p.get("head") or {}).get("sha")
        if not sha:
            continue
        try:
            state, done = gh.preview_check(sha)
            if state != "success" or done is None or now - done < timedelta(hours=hours):
                continue
            gh.merge(n, sha)
            gh.comment(n, f"Auto-approved: render checks passed and no Hold within {hours:g} hours.")
        except (TelegramError, requests.RequestException) as e:
            print(f"::warning::auto-approve of PR #{n} failed: {type(e).__name__}")
            continue
        merged.append(n)
        try:
            bot.call("sendMessage", {"chat_id": chat_id, "text": (
                f"Batch #{n} posted automatically (no Hold in {hours:g} hours). Its posts go out on schedule. "
                "Posts whose time passed more than 6 hours ago are skipped.")})
        except TelegramError as e:
            print(f"::warning::{e}")
    return merged


def handle(update: dict, bot: Bot, gh: GitHub, chat_id: str) -> None:
    cb = update.get("callback_query")
    msg = update.get("message")
    if cb:
        from_chat = str((cb.get("message") or {}).get("chat", {}).get("id", ""))
        if from_chat != chat_id:
            bot.call("answerCallbackQuery", {"callback_query_id": cb["id"], "text": "Not allowed."})
            return
        action, _, num = str(cb.get("data", "")).partition(":")
        if not num.isdigit():
            return
        n = int(num)
        if action == "approve":
            try:
                text = approve(gh, n)
            except (TelegramError, requests.RequestException) as e:
                text = f"Couldn't approve PR #{n}: {type(e).__name__}. Nothing was posted."
            _reply(bot, chat_id, text, cb["id"])
        elif action == "hold":
            try:
                gh.set_hold(n, True)
                text = f"Held. PR #{n} stays open and nothing posts until you tap Approve."
            except requests.RequestException as e:
                text = f"Couldn't hold PR #{n} ({type(e).__name__}). Tap Hold again."
            _reply(bot, chat_id, text, cb["id"])
        return
    if msg:
        from_chat = str(msg.get("chat", {}).get("id", ""))
        raw = (msg.get("text") or "").strip()
        text = raw.lower()
        if from_chat != chat_id:
            return
        links = linkintake.find_links(raw or msg.get("caption") or "")
        if links:
            read_links(bot, gh, chat_id, msg, links)
            return
        if raw and not raw.startswith("/"):
            save_feedback(bot, gh, chat_id, msg, raw)
            return
        if text.startswith("/pending"):
            prs = [p for p in gh.open_prs() if is_batch(p)]
            if not prs:
                bot.call("sendMessage", {"chat_id": chat_id, "text": "Nothing waiting for approval."})
            for p in prs:
                summary = gh.preview_summary(p["number"])
                if summary and summary.get("posts"):
                    notify(bot, chat_id, p["number"], summary)
                else:
                    bot.call("sendMessage", {"chat_id": chat_id, "text": (
                        f"Batch #{p['number']} ({p['title']}) has no previews yet. They're probably still "
                        "rendering, so try /pending again in a few minutes.")})


def read_links(bot: Bot, gh: GitHub, chat_id: str, msg: dict, links: list[str]) -> None:
    """Start the Link reader once for each link in Graham's message. The key (Telegram message id plus
    the link's position) is in each run's title, so a message read twice never starts a second run."""
    text = msg.get("text") or msg.get("caption") or ""
    note = text
    for url in links:
        note = note.replace(url, " ")
    note = " ".join(note.split())
    try:
        seen = gh.link_keys()
    except requests.RequestException:
        seen = set()
    started, failed = 0, ""
    for k, url in enumerate(links):
        key = f"tg-{msg.get('message_id', 0)}-{k}"
        if key in seen:
            continue
        try:
            gh.dispatch_link(url, key, note)
            started += 1
        except (TelegramError, requests.RequestException) as e:
            failed = str(e) if isinstance(e, TelegramError) else type(e).__name__
    if failed:
        bot.call("sendMessage", {"chat_id": chat_id, "text": f"Couldn't start reading that link ({failed}). Send it again later."})
    elif started:
        bot.call("sendMessage", {"chat_id": chat_id, "text": (
            "Reading it now. I'll say when it's saved (a few minutes)." if started == 1
            else f"Reading {started} links now. I'll say when each is saved (a few minutes).")})


def _post_id(msg: dict) -> str:
    """The post a reply is about: the first word of the bot message it replies to, if it's a post id."""
    replied = msg.get("reply_to_message") or {}
    first = ((replied.get("caption") or replied.get("text") or "").split() or [""])[0]
    return first if first[:4].isdigit() and "-" in first else ""


def save_feedback(bot: Bot, gh: GitHub, chat_id: str, msg: dict, text: str) -> None:
    post = _post_id(msg)
    about = f"On `{post}`" if post else "General"
    try:
        n = gh.feedback_issue()
        gh.comment(n, f"{about}:\n\n> " + text.replace("\n", "\n> "))
        reply = (f"Saved your note on {post}." if post else "Saved your note.") + \
            " It'll be used when the next batch is made."
    except (requests.RequestException, KeyError) as e:
        print(f"::warning::feedback not saved: {type(e).__name__} {getattr(getattr(e, 'response', None), 'status_code', '')}")
        reply = f"Couldn't save that note ({type(e).__name__}). Please send it again later."
    bot.call("sendMessage", {"chat_id": chat_id, "text": reply})


def poll(bot: Bot, gh: GitHub | None, chat_id: str | None, now: datetime | None = None) -> int:
    read_updates(bot, gh, chat_id)
    if gh and chat_id:
        try:
            auto_approve(bot, gh, chat_id, now)
        except requests.RequestException as e:
            print(f"::warning::auto-approve skipped: {type(e).__name__}")
    return 0


def read_updates(bot: Bot, gh: GitHub | None, chat_id: str | None) -> None:
    updates = bot.call("getUpdates", {"timeout": 0, "allowed_updates": ["message", "callback_query"]})
    if not updates:
        return
    print(f"{len(updates)} update(s): " + ", ".join(sorted({k for u in updates for k in u if k != "update_id"})))
    for u in updates:
        if not chat_id:
            # Setup mode: tell whoever messaged the bot their chat id, approve nothing.
            m = u.get("message")
            if m:
                cid = m.get("chat", {}).get("id")
                bot.call("sendMessage", {"chat_id": cid, "text": (
                    f"Your chat id is {cid}. Add it in GitHub as the secret TELEGRAM_CHAT_ID, "
                    "and batches will start arriving here.")})
            continue
        try:
            handle(u, bot, gh, chat_id)
        except TelegramError as e:
            print(f"update {u.get('update_id')}: {e}")
    # Confirm everything read, so the next run doesn't see it again.
    bot.call("getUpdates", {"offset": max(u["update_id"] for u in updates) + 1, "timeout": 0})


# ---------------------------------------------------------------- cli

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m publish.telegram")
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("notify")
    n.add_argument("--pr", type=int, required=True)
    n.add_argument("--summary", required=True)
    sub.add_parser("poll")
    args = ap.parse_args(argv)

    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if not token:
        print("TELEGRAM_BOT_TOKEN not set, skipping.")
        return 0
    bot = Bot(token)
    try:
        if args.cmd == "notify":
            if not chat_id:
                print("TELEGRAM_CHAT_ID not set, skipping.")
                return 0
            path = Path(args.summary)
            if not path.is_file():
                print("No preview summary, nothing to send.")
                return 0
            summary = json.loads(path.read_text(encoding="utf-8"))
            return notify(bot, chat_id, args.pr, summary, f"https://github.com/{repo}/pull/{args.pr}")
        gh = GitHub(repo, os.environ.get("GH_TOKEN", "")) if chat_id else None
        return poll(bot, gh, chat_id or None)
    except TelegramError as e:
        print(f"::warning::{e}")
        return 0


if __name__ == "__main__":
    sys.exit(main())
