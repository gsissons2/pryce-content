"""Comment keyword replies through Zernio's comment automations (v2: /v2/automations, kind "comment").

What each platform allows (Zernio docs, Dec 2026):
- Instagram (and Facebook): a private DM to the commenter, plus an optional public reply.
- TikTok, YouTube: a public reply only. Neither platform lets an app start a DM from a comment.

One account-wide automation per platform (no platformPostId), triggered by the keyword in
config/comment-automations.json as a whole word. Zernio dedupes, so a person gets one DM.
This only creates automations that don't exist yet (matched by name); it never edits or deletes.

    python -m publish.comments            # dry run: prints what it would create
    python -m publish.comments --apply    # creates the missing automations
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from .common import PermanentError, PublishError, SkipForNow
from .http import Http
from . import zernio

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "comment-automations.json"
PLATFORMS = ("instagram", "tiktok", "youtube")
REPLY_ONLY = {"tiktok", "youtube"}


def sets(cfg: dict) -> list[dict]:
    """Keyword sets: the old one-keyword config, or {"sets": [{"keywords": [...], <platform>: {...}}]}."""
    if "sets" in cfg:
        return cfg["sets"]
    return [{**cfg, "keywords": list(cfg.get("keywords") or [cfg["keyword"]])}]


def body_for(platform: str, cfg: dict, account: dict) -> dict:
    """A v2 "comment to DM" automation that only gives the public reply (TikTok and YouTube).
    Same shape as the ones Zernio moved over from v1 (read back 28 Dec 2026)."""
    p = cfg[platform]
    if platform not in REPLY_ONLY:
        # Instagram and Facebook keyword DMs run through our own publish/replies.py, not Zernio.
        raise PermanentError(f"{platform}: Zernio keyword DMs are not set up from here; "
                             "Instagram and Facebook DMs are sent by publish/replies.py")
    prof = account.get("profileId")
    if isinstance(prof, dict):
        prof = prof.get("_id") or prof.get("id")
    keywords = list(cfg.get("keywords") or [cfg["keyword"]])
    return {
        "name": p["name"],
        "status": "active",
        "trigger": {"type": "comment.keyword", "profileId": prof, "accountId": zernio._id(account),
                    "filter": {"left": {"var": "comment.text"}, "op": "matches_text",
                               "right": {"keywords": keywords, "mode": "word"}},
                    "entry": ["reply"]},
        "graph": {"nodes": [{"id": "reply", "type": "comments.reply",
                             "config": {"text": p["commentReply"], "publicReplyPolicy": "always",
                                        "secondsAfterTrigger": 0}}],
                  "edges": []},
        "limits": {"repeat": {"mode": "once"}},
    }


def plan(cfg: dict, accounts: list[dict], existing: list[dict]) -> tuple[list[dict], list[str]]:
    """The automations to create, and a line per platform and keyword set saying what happens."""
    todo, notes = [], []
    names = {(a.get("platform"), a.get("name")) for a in existing}
    for st in sets(cfg):
        words = "/".join(st["keywords"])
        for platform in PLATFORMS:
            if platform not in st:
                continue
            try:
                acc_id = zernio.pick_account(accounts, platform)
            except SkipForNow as e:
                notes.append(f"{platform}: skipped for {words}, {e}")
                continue
            account = next(a for a in accounts if zernio._id(a) == acc_id)
            if (platform, st[platform]["name"]) in names:
                notes.append(f"{platform}: already set up ({st[platform]['name']})")
                continue
            if platform not in REPLY_ONLY:
                notes.append(f"{platform}: skipped for {words}, its keyword DMs are sent by publish/replies.py")
                continue
            todo.append(body_for(platform, st, account))
            notes.append(f"{platform}: will create '{st[platform]['name']}' (public reply) for comments with {words}")
    return todo, notes


def main(argv: list[str]) -> int:
    apply = "--apply" in argv
    key = zernio.env("ZERNIO_API_KEY") if apply else "dry-run"
    http = Http(dry_run=not apply)
    cfg = json.loads(CONFIG.read_text())
    accounts = zernio.list_accounts(http, key)
    existing = zernio.get_all(http, key, "/automations", "Zernio comment automations", params={"kind": "comment"})
    todo, notes = plan(cfg, accounts, existing)
    for n in notes:
        print(n)
    for body in todo:
        idem = f"pryce-automation-{body['trigger']['accountId']}-{body['name']}"[:255]
        r = http.request("POST", f"{zernio.BASE}/automations",
                         headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                                  "Idempotency-Key": idem},
                         json_body=body, dry={"id": "<new>", "warnings": []})
        res = http.check(r, f"Zernio create comment automation ({body['name']})").json()
        for w in res.get("warnings") or []:
            print(f"  warning: {w}")
        print(f"  created {res.get('id') or (res.get('automation') or {}).get('id')} ({res.get('status', 'active')})")
    if not apply:
        print("\nDry run: nothing created. Run with --apply (workflow input apply=true) to create.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except PublishError as e:
        print(f"error: {e}", file=sys.stderr)
        sys.exit(1)
