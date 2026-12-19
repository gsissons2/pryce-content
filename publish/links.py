"""Tagged links: every prycedigital.com address we put out says where it was put.

The site logs each tap and carries the tag through the visit (prycedigital repo, lib/funnel.ts),
and the daily socials report reads the totals back (publish/funnel.py).

Two shapes, both made here so nobody writes them by hand:

  clickable places (Facebook, LinkedIn, DMs, emails, QR codes)
      https://prycedigital.com/go/<where>/<post id>?p=<placement>&to=/book
  places where people must type it (Instagram, TikTok and YouTube Shorts captions, profile links)
      prycedigital.com/ig        -> /audit
      prycedigital.com/ig/book   -> /book

<where>: ig, fb, tt, yt, li, letter, email, press. Placement: post, caption, dm, comment, bio, qr.
A plain prycedigital.com address still works and shows in the report as "direct".
"""
from __future__ import annotations

import re
from urllib.parse import quote, urlencode

SITE = "prycedigital.com"
CODES = {"instagram": "ig", "facebook": "fb", "tiktok": "tt", "youtube": "yt", "linkedin": "li",
         "letter": "letter", "email": "email", "press": "press"}
# YouTube Shorts descriptions and Instagram/TikTok captions do not make links clickable.
CLICKABLE = {"facebook", "linkedin", "letter", "email", "press"}
SHORT = {"instagram": "ig", "tiktok": "tt", "youtube": "yt", "facebook": "fb", "linkedin": "in"}
DEFAULT_PAGE = "/audit"

# prycedigital.com with an optional scheme, www and path. Not email addresses, not our short forms.
URL = re.compile(r"(?<![\w@./-])(?:https?://)?(?:www\.)?prycedigital\.com(/[\w\-./]*)?(?![\w-])", re.IGNORECASE)
ALREADY = re.compile(r"^/(go|ig|tt|yt|fb|in)(/|$)")


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9._-]+", "-", (value or "").lower()).strip("-")[:80]


def tracked(platform: str, campaign: str, placement: str = "post", to: str = DEFAULT_PAGE) -> str:
    """The clickable tagged link for one place."""
    code = CODES.get(platform, slug(platform) or "other")
    query = {}
    if placement and placement != "post":
        query["p"] = slug(placement)
    if to and to != DEFAULT_PAGE:
        query["to"] = to
    tail = f"?{urlencode(query, quote_via=quote, safe='/')}" if query else ""
    return f"https://{SITE}/go/{code}/{slug(campaign) or 'untagged'}{tail}"


def short(platform: str, to: str = DEFAULT_PAGE) -> str:
    """The address to type or put in a profile: prycedigital.com/ig, prycedigital.com/ig/book."""
    code = SHORT.get(platform)
    if not code:
        return SITE + ("" if to in ("", "/", DEFAULT_PAGE) else to)
    return f"{SITE}/{code}" + ("" if to in ("", "/", DEFAULT_PAGE) else to)


def tag_text(text: str, platform: str, campaign: str, placement: str = "post", clickable: bool | None = None) -> str:
    """Swap every plain prycedigital.com address in `text` for this place's tagged one."""
    if not text:
        return text
    click = platform in CLICKABLE if clickable is None else clickable

    def swap(m: re.Match) -> str:
        path = (m.group(1) or "").rstrip(".,")
        trail = (m.group(1) or "")[len(path):]
        if ALREADY.match(path) or "." in path.rsplit("/", 1)[-1]:   # tagged already, or a file
            return m.group(0)
        to = path.rstrip("/") or DEFAULT_PAGE
        return (tracked(platform, campaign, placement, to) if click else short(platform, to)) + trail

    return URL.sub(swap, text)
