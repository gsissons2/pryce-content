"""Answer keyword comments on Instagram and Facebook ourselves, free, with our own Meta app.

Every Tick (10 min) this reads comments on our posts from the last 7 days. A comment holding one
of the keywords in config/comment-automations.json (as a whole word, any case) gets:
  1. a private reply (a DM to the commenter) with the set's dmMessage and button link, and
  2. a public reply under the comment ("Sent you a DM 👋").
A comment we already replied to publicly is skipped, so nobody is answered twice and there is no
state file. Meta allows one private reply per comment, within 7 days of the comment.

Instagram: graph.instagram.com with IG_ACCESS_TOKEN + IG_USER_ID. The token needs
instagram_business_basic, instagram_business_manage_comments and instagram_business_manage_messages.
Facebook: graph.facebook.com with FB_PAGE_TOKEN + FB_PAGE_ID. Needs pages_read_engagement,
pages_manage_engagement and pages_messaging. If the private reply is refused, the public reply
carries the link instead.

    python -m publish.replies            # dry run: prints what it would send
    python -m publish.replies --apply    # sends the replies
TikTok and YouTube keyword replies stay in Zernio (publish/comments.py).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import facebook, instagram, links, metaauth
from .common import PublishError, parse_time
from .comments import CONFIG, sets
from .http import Http

WINDOW = timedelta(days=7)
QUEUE = Path(__file__).resolve().parent.parent / "queue"


def keyword_set(text: str, cfg: dict, platform: str) -> dict | None:
    """The first keyword set whose word appears in the comment as a whole word, with this platform's replies."""
    for st in sets(cfg):
        reply = st.get(platform) or st.get("instagram")
        if not reply:
            continue
        for word in st["keywords"]:
            if re.search(rf"(?<![\w]){re.escape(word)}(?![\w])", text or "", re.IGNORECASE):
                return reply
    return None


def campaigns(queue: Path) -> dict[str, str]:
    """Platform post id -> our post id (the queue file's id), so a reply's link names the post it answers."""
    out: dict[str, str] = {}
    for path in sorted(queue.glob("*.json")):
        try:
            spec = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        for entry in (spec.get("published") or {}).values():
            if isinstance(entry, dict):
                for key in ("id", "platform_id"):
                    if entry.get(key):
                        out[str(entry[key])] = spec.get("id", "")
    return out


def tagged(reply: dict, platform: str, campaign: str, placement: str) -> dict:
    """The reply with every prycedigital.com link tagged: which platform, which post, DM or comment."""
    def tag(text):
        return links.tag_text(text, platform, campaign, placement, clickable=True)
    out = dict(reply)
    if out.get("dmMessage"):
        out["dmMessage"] = tag(out["dmMessage"])
    out["buttons"] = [dict(b, url=tag(b["url"])) if b.get("url") else b for b in reply.get("buttons") or []]
    return out


def dm_text(reply: dict) -> str:
    text = reply["dmMessage"].rstrip()
    for b in reply.get("buttons") or []:
        if b.get("url") and b["url"] not in text:
            text += f"\n\n{b.get('title') or 'Link'}: {b['url']}"
    return text


def public_with_link(reply: dict) -> str:
    urls = [b["url"] for b in reply.get("buttons") or [] if b.get("url")]
    return "Thanks! " + (f"Here it is: {urls[0]}" if urls else "We'll be in touch.")


def _ts(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return parse_time(value.replace("+0000", "+00:00"))
    except ValueError:
        return None


class Platform:
    name = ""

    def __init__(self, http: Http):
        self.http = http

    def _req(self, method: str, url: str, what: str, *, params=None, body=None, dry=None) -> dict:
        r = self.http.request(method, url, headers={"Authorization": f"Bearer {self.token}"},
                              params=params, json_body=body, dry=dry if dry is not None else {})
        return self.http.check(r, what).json()


class Instagram(Platform):
    name = "instagram"

    def __init__(self, http: Http):
        super().__init__(http)
        self.token = os.environ["IG_ACCESS_TOKEN"]
        self.user_id = os.environ["IG_USER_ID"]
        self.base = f"{instagram.host_for(self.token)}/{instagram.API_VERSION}"
        self.via_page = self.base.startswith(instagram.FB_HOST)
        me = self._req("GET", f"{self.base}/{self.user_id}", "Instagram account", params={"fields": "username"},
                       dry={"username": "madebypryce"})
        self.username = me.get("username") or ""

    def posts(self, since: datetime) -> list[str]:
        data = self._req("GET", f"{self.base}/{self.user_id}/media", "Instagram media list",
                         params={"fields": "id,timestamp", "limit": 25}, dry={"data": []}).get("data", [])
        return [m["id"] for m in data if (_ts(m.get("timestamp")) or since) >= since]

    def comments(self, post_id: str) -> list[dict]:
        rows = self._req("GET", f"{self.base}/{post_id}/comments", "Instagram comments",
                         params={"fields": "id,text,timestamp,username", "limit": 50}, dry={"data": []}).get("data", [])
        return [{"id": c["id"], "text": c.get("text", ""), "at": _ts(c.get("timestamp")),
                 "mine": c.get("username") == self.username} for c in rows]

    def already_answered(self, comment_id: str) -> bool:
        rows = self._req("GET", f"{self.base}/{comment_id}/replies", "Instagram comment replies",
                         params={"fields": "username"}, dry={"data": []}).get("data", [])
        return any(r.get("username") == self.username for r in rows)

    def private_reply(self, comment_id: str, text: str) -> None:
        # Facebook Login: Instagram messages go through the linked Page (/{page-id}/messages).
        sender = os.environ.get("FB_PAGE_ID") if self.via_page else self.user_id
        self._req("POST", f"{self.base}/{sender}/messages", "Instagram private reply",
                  body={"recipient": {"comment_id": comment_id}, "message": {"text": text}})

    def public_reply(self, comment_id: str, text: str) -> None:
        self._req("POST", f"{self.base}/{comment_id}/replies", "Instagram public reply", body={"message": text})


class Facebook(Platform):
    name = "facebook"

    def __init__(self, http: Http):
        super().__init__(http)
        self.token = os.environ["FB_PAGE_TOKEN"]
        self.page_id = os.environ["FB_PAGE_ID"]
        self.base = f"{facebook.HOST}/{facebook.API_VERSION}"

    def posts(self, since: datetime) -> list[str]:
        data = self._req("GET", f"{self.base}/{self.page_id}/published_posts", "Facebook posts",
                         params={"fields": "id,created_time", "since": int(since.timestamp()), "limit": 25},
                         dry={"data": []}).get("data", [])
        return [p["id"] for p in data]

    def comments(self, post_id: str) -> list[dict]:
        rows = self._req("GET", f"{self.base}/{post_id}/comments", "Facebook comments",
                         params={"fields": "id,message,created_time,from", "limit": 50}, dry={"data": []}).get("data", [])
        return [{"id": c["id"], "text": c.get("message", ""), "at": _ts(c.get("created_time")),
                 "mine": str((c.get("from") or {}).get("id")) == self.page_id} for c in rows]

    def already_answered(self, comment_id: str) -> bool:
        rows = self._req("GET", f"{self.base}/{comment_id}/comments", "Facebook comment replies",
                         params={"fields": "from"}, dry={"data": []}).get("data", [])
        return any(str((r.get("from") or {}).get("id")) == self.page_id for r in rows)

    def private_reply(self, comment_id: str, text: str) -> None:
        self._req("POST", f"{self.base}/{self.page_id}/messages", "Facebook private reply",
                  body={"recipient": {"comment_id": comment_id}, "message": {"text": text},
                        "messaging_type": "RESPONSE"})

    def public_reply(self, comment_id: str, text: str) -> None:
        self._req("POST", f"{self.base}/{comment_id}/comments", "Facebook public reply", body={"message": text})


def answer(platform: Platform, cfg: dict, now: datetime, out=print, posts: dict[str, str] | None = None) -> int:
    """Reply to every unanswered keyword comment on this platform. Returns how many were answered."""
    since = now - WINDOW
    done = 0
    posts = campaigns(QUEUE) if posts is None else posts
    for post_id in platform.posts(since):
        campaign = posts.get(str(post_id)) or "keyword-reply"
        for c in platform.comments(post_id):
            if c["mine"] or (c["at"] and c["at"] < since):
                continue
            reply = keyword_set(c["text"], cfg, platform.name)
            if not reply or platform.already_answered(c["id"]):
                continue
            public = reply.get("commentReply") or "Sent you a DM 👋"
            try:
                platform.private_reply(c["id"], dm_text(tagged(reply, platform.name, campaign, "dm")))
            except PublishError as e:
                out(f"{platform.name}: private reply to comment {c['id']} refused ({str(e)[:160]}); "
                    "putting the link in the public reply instead")
                public = public_with_link(tagged(reply, platform.name, campaign, "comment"))
            platform.public_reply(c["id"], public)
            out(f"{platform.name}: answered comment {c['id']} on post {post_id}")
            done += 1
    return done


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m publish.replies")
    ap.add_argument("--apply", action="store_true", help="send the replies (default: dry run)")
    args = ap.parse_args(argv)
    cfg = json.loads(Path(CONFIG).read_text(encoding="utf-8"))
    http = Http(dry_run=not args.apply)
    now = datetime.now(timezone.utc)
    metaauth.setup()
    makers = []
    if os.environ.get("IG_ACCESS_TOKEN") and os.environ.get("IG_USER_ID"):
        makers.append(Instagram)
    else:
        print("Instagram not set up (IG_ACCESS_TOKEN / IG_USER_ID), skipped.")
    if os.environ.get("FB_PAGE_TOKEN") and os.environ.get("FB_PAGE_ID"):
        makers.append(Facebook)
    else:
        print("Facebook not set up (FB_PAGE_TOKEN / FB_PAGE_ID), skipped.")
    for make in makers:
        try:
            n = answer(make(http), cfg, now)
            print(f"{make.name}: {n} comment(s) answered.")
        except PublishError as e:
            print(f"::warning::{make.name} keyword replies: {str(e)[:300]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
