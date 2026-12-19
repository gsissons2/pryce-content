"""Link reader: Graham sends a link to a public Reel, post, Short or TikTok and a Claude session can read it.

For one link this collects what any logged-out visitor can see (the video or images, caption, public
counts), writes a timestamped transcript, draws contact sheets with the time on every frame, measures
the pace (engine/reference.py), and opens a GitHub issue labelled "swipe-link" holding all of it.
Claude's cloud sessions can't open instagram.com or tiktok.com, but they can read that issue.

    python -m publish.linkintake URL [--note TEXT] [--media-dir _media] [--issue] [--source tg-123-0]

Runs in the "Link reader" workflow (.github/workflows/link.yml). Two ways in: Graham sends the link to
the Telegram bot (publish/telegram.py starts the workflow), or a Claude session starts it with gh api.

Rules this module keeps (the repo is public):
- Only public posts, fetched anonymously with yt-dlp. If the platform asks for a login or says slow
  down, it stops and reports the exact reason. It never logs in, never uses cookies, never retries
  through another address. One optional extra: with the secret APIFY_TOKEN set, a declined Instagram
  or TikTok link is fetched through Apify (a paid third-party service) instead.
- The video is never committed. Only low-resolution contact sheets go to the `media` branch. They are
  for internal analysis, never to be re-posted.
- We borrow structure (hook shape, pace, format). Never other people's words, footage, music or look.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable
from urllib.parse import parse_qs, unquote, urljoin, urlsplit

import requests

from . import media

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "links"
LABEL = "swipe-link"
WORKFLOW = "link.yml"
EVERY = 2.5            # seconds between contact-sheet frames
MAX_FRAMES = 120       # longer videos get a wider gap instead of more frames
MAX_SECONDS = 20 * 60  # longer than this is not a short-form post; refuse rather than transcribe an hour
MAX_VIDEO_BYTES = 300 * 1024 * 1024
SHEET_WIDTH = 1500
ISSUE_LIMIT = 60000    # GitHub allows 65,536 characters in an issue body
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
RULES = ("Internal analysis only. The sheets are low-resolution and must never be re-posted. Borrow structure "
         "(hook shape, pace, format), never this creator's words, footage, music or look.")

LINK = re.compile(r"https?://(?:[\w-]+\.)*(?:instagram\.com|tiktok\.com|youtube\.com|youtu\.be)(?:/[^\s<>\"]*)?", re.I)
PLATFORM_NAMES = {"instagram": "Instagram", "tiktok": "TikTok", "youtube": "YouTube"}


class Declined(Exception):
    """The link could not be read. The message is the exact, plain reason, safe to show Graham."""


# ---------------------------------------------------------------- links

def find_links(text: str) -> list[str]:
    """Every Instagram, TikTok or YouTube link in a message, in order, without repeats."""
    out = []
    for m in LINK.finditer(text or ""):
        url = m.group(0).rstrip(".,;:!?)]}'")
        if url not in out:
            out.append(url)
    return out


def platform_of(url: str) -> str:
    host = (urlsplit(url).hostname or "").lower()
    for name, ends in (("instagram", ("instagram.com",)), ("tiktok", ("tiktok.com",)),
                       ("youtube", ("youtube.com", "youtu.be"))):
        if any(host == e or host.endswith("." + e) for e in ends):
            return name
    return ""


def parse(url: str) -> dict | None:
    """{'platform', 'id', 'url' (canonical), 'kind'} when the link names a post, else None (a share link)."""
    parts = urlsplit(url)
    host, path = (parts.hostname or "").lower(), parts.path
    platform = platform_of(url)
    if platform == "instagram":
        m = re.search(r"^/(?:[A-Za-z0-9_.]+/)?(p|reels?|tv)/([A-Za-z0-9_-]{5,})", path)
        if not m or path.startswith("/share/"):
            return None
        kind = "p" if m.group(1) == "p" else "tv" if m.group(1) == "tv" else "reel"
        return {"platform": platform, "id": m.group(2), "kind": kind,
                "url": f"https://www.instagram.com/{kind}/{m.group(2)}/"}
    if platform == "tiktok":
        m = re.search(r"^/@([^/]+)/(video|photo)/(\d+)", path)
        if not m:
            return None
        return {"platform": platform, "id": m.group(3), "kind": m.group(2),
                "url": f"https://www.tiktok.com/@{m.group(1)}/{m.group(2)}/{m.group(3)}"}
    if platform == "youtube":
        vid, kind = "", "video"
        if host.endswith("youtu.be"):
            vid = path.strip("/").split("/")[0]
        elif path.startswith("/watch"):
            vid = (parse_qs(parts.query).get("v") or [""])[0]
        else:
            m = re.search(r"^/(shorts|live|embed|v)/([A-Za-z0-9_-]+)", path)
            if m:
                vid, kind = m.group(2), "short" if m.group(1) == "shorts" else "video"
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid or ""):
            return None
        canon = f"https://www.youtube.com/shorts/{vid}" if kind == "short" else f"https://www.youtube.com/watch?v={vid}"
        return {"platform": platform, "id": vid, "kind": kind, "url": canon}
    return None


CANONICAL = re.compile(r'''<(?:link[^>]+rel="canonical"[^>]+href|meta[^>]+property="og:url"[^>]+content)="([^"]+)"''', re.I)


POST_PATH = re.compile(r"instagram\.com\\*/(reels?|p)\\*/([A-Za-z0-9_-]{5,})")


def page_target(body: str, base: str) -> str:
    """Where a share page says it lives: its canonical or og:url address, or the one post it names."""
    for m in CANONICAL.finditer(body or ""):
        target = urljoin(base, html.unescape(m.group(1)))
        if parse(target):
            return target
    named = {(("p" if m.group(1) == "p" else "reel"), m.group(2)) for m in POST_PATH.finditer(body or "")}
    if len(named) == 1:  # only when the page names exactly one post; two would be a guess
        kind, code = named.pop()
        return f"https://www.instagram.com/{kind}/{code}/"
    return ""


def _location(url: str) -> tuple[int, str]:
    """One anonymous request, redirects not followed: (status, where it points)."""
    try:
        r = requests.get(url, headers={"User-Agent": UA, "Accept-Language": "en"}, timeout=30,
                         allow_redirects=False, stream=True)
        loc = r.headers.get("Location", "")
        if r.status_code == 200 and "html" in r.headers.get("Content-Type", ""):
            body = b""
            for chunk in r.iter_content(65536):
                body += chunk
                if len(body) > 1_500_000:
                    break
            loc = page_target(body.decode("utf-8", "replace"), url)
        r.close()
    except requests.RequestException as e:
        raise Declined(f"couldn't open the link ({type(e).__name__})") from None
    print(f"share link: HTTP {r.status_code}, {'points to ' + urlsplit(loc).path if loc else 'no address given'}")
    return r.status_code, loc


def resolve(url: str, location: Callable[[str], tuple[int, str]] = _location) -> dict:
    """Canonical post for any supported link. Share links (instagram.com/share/..., vm.tiktok.com,
    tiktok.com/t/...) are opened once per hop to see where they point."""
    name = PLATFORM_NAMES.get(platform_of(url))
    if not name:
        raise Declined("that isn't an Instagram, TikTok or YouTube link")
    current = url
    for _ in range(6):
        found = parse(current)
        if found:
            return {**found, "source": url}
        status, loc = location(current)
        if status in (200, 301, 302, 303, 307, 308) and loc:
            nxt = urljoin(current, loc)
            if "/accounts/login" in urlsplit(nxt).path or "/login" == urlsplit(nxt).path.rstrip("/"):
                # A login page that names the post it would return to still tells us which post it is.
                back = (parse_qs(urlsplit(nxt).query).get("next") or [""])[0]
                found = parse(urljoin(nxt, unquote(back))) if back else None
                if found:
                    return {**found, "source": url}
                raise Declined(f"{name} asked for a login before showing where this share link goes. "
                               "Open it in the app, tap the three dots, Copy link, and send that link instead")
            current = nxt
            continue
        if status == 429:
            raise Declined(f"{name} said too many requests (HTTP 429) when opening the share link. Try again later")
        if status >= 400:
            raise Declined(f"{name} answered HTTP {status} for this link. It may be deleted, private or mistyped")
        break
    if "/share/" in urlsplit(url).path:
        raise Declined(f"{name} didn't say which post this share link points to without a login. "
                       "Open it in the app, tap the three dots, Copy link, and send that link instead")
    raise Declined("this link doesn't point to a single post (a profile, search or audio page?). "
                   "Send the link to one Reel, post, Short or TikTok")


# ---------------------------------------------------------------- fetch

def explain(stderr: str, name: str) -> str:
    """yt-dlp's last error, in plain words."""
    errors = [ln.split("ERROR:", 1)[1].strip() for ln in (stderr or "").splitlines() if "ERROR:" in ln]
    raw = re.sub(r"\s*(Use --cookies|See\s+https?://|please report this issue).*$", "", errors[-1] if errors else "",
                 flags=re.I | re.S).strip()
    raw = re.sub(r"^\[[^\]]+\]\s*[\w-]+:\s*", "", raw)
    low = raw.lower()
    if any(k in low for k in ("login", "log in", "sign in", "cookies", "empty media response", "authentication")):
        return f"{name} asked for a login from GitHub's servers, so it wasn't read ({raw[:200]})"
    if "rate" in low or "429" in low or "too many" in low:
        return f"{name} said too many requests, so it wasn't read ({raw[:200]})"
    if any(k in low for k in ("private", "unavailable", "not available", "removed", "404")):
        return f"{name} says this post is private, removed or unavailable ({raw[:200]})"
    return f"{name} couldn't be read: {raw[:300] or 'yt-dlp gave no reason'}"


def fetch_ytdlp(link: dict, tmp: Path, run=subprocess.run) -> tuple[dict, Path | None]:
    """Download the public video and its metadata anonymously. Returns (yt-dlp info, video file or None)."""
    name = PLATFORM_NAMES[link["platform"]]
    cmd = [sys.executable, "-m", "yt_dlp", "--no-warnings", "--no-progress", "--playlist-items", "1",
           "--match-filter", f"!is_live & duration<=?{MAX_SECONDS}",
           "-f", "b[height<=720]/bv*[height<=720]+ba/b/bv*+ba", "--merge-output-format", "mp4",
           "--write-info-json", "-o", str(tmp / "media.%(ext)s"), link["url"]]
    try:
        r = run(cmd, capture_output=True, text=True, timeout=600)
    except subprocess.TimeoutExpired:
        raise Declined(f"{name} took longer than 10 minutes to download, so it was stopped") from None
    if r.returncode != 0:
        raise Declined(explain(r.stderr, name))
    infos = sorted(tmp.glob("*.info.json"))
    if not infos:
        raise Declined(f"{name} link skipped: it's a live stream or longer than {MAX_SECONDS // 60} minutes")
    info = json.loads(infos[0].read_text(encoding="utf-8"))
    if info.get("entries"):
        info = {**info, **(info["entries"][0] or {})}
    videos = [p for p in tmp.iterdir() if p.suffix.lower() in (".mp4", ".webm", ".mkv", ".mov", ".m4a", ".mp3")]
    return info, (videos[0] if videos else None)


def meta_from_ytdlp(info: dict, platform: str) -> dict:
    if platform == "instagram":
        handle, name = info.get("channel") or info.get("uploader_id"), info.get("uploader")
    elif platform == "tiktok":
        handle, name = info.get("uploader") or info.get("uploader_id"), info.get("channel") or info.get("creator")
    else:
        handle, name = info.get("uploader_id") or info.get("channel"), info.get("channel") or info.get("uploader")
    when = None
    if info.get("timestamp"):
        when = datetime.fromtimestamp(int(info["timestamp"]), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    elif re.fullmatch(r"\d{8}", str(info.get("upload_date") or "")):
        d = str(info["upload_date"])
        when = f"{d[:4]}-{d[4:6]}-{d[6:]}"
    caption = (info.get("description") or "").strip()
    title = (info.get("title") or "").strip()
    if platform == "youtube" and title:
        caption = f"{title}\n\n{caption}".strip()
    return {"author": str(handle or "").lstrip("@"), "authorName": name or "", "postedAt": when,
            "caption": caption or title,
            "counts": {"likes": info.get("like_count"), "comments": info.get("comment_count"),
                       "views": info.get("view_count"), "shares": info.get("repost_count"),
                       "saves": info.get("save_count")},
            "durationSecs": round(float(info["duration"]), 1) if info.get("duration") else None}


def _text(fragment: str) -> str:
    fragment = re.sub(r"<br\s*/?>", "\n", fragment, flags=re.I)
    return html.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def _number(s: str) -> int | None:
    m = re.search(r"([\d][\d,.]*)\s*([kKmM]?)", s or "")
    if not m:
        return None
    try:
        n = float(m.group(1).replace(",", ""))
    except ValueError:
        return None
    return int(n * {"k": 1_000, "m": 1_000_000}.get(m.group(2).lower(), 1))


def parse_embed(page: str) -> dict:
    """What Instagram's own public embed page shows: handle, caption, likes, and the media address."""
    out: dict = {"counts": {}}
    m = re.search(r'class="UsernameText"[^>]*>([^<]+)<', page)
    if m:
        out["author"] = m.group(1).strip()
    m = re.search(r'<div class="Caption"[^>]*>(.*?)<div class="CaptionComments"', page, re.S) or \
        re.search(r'<div class="Caption"[^>]*>(.*?)</div>', page, re.S)
    if m:
        body = re.sub(r'^\s*<a class="CaptionUsername".*?</a>', "", m.group(1), count=1, flags=re.S)
        out["caption"] = _text(body)
    m = re.search(r'class="SocialProof"[^>]*>(.*?)</div>', page, re.S)
    if m and "like" in m.group(1):
        out["counts"]["likes"] = _number(_text(m.group(1)))
    m = re.search(r'video_url\\*"\s*:\s*\\*"(https:[^"]+?)\\*"', page)
    if m:
        url = m.group(1)
        for _ in range(4):  # the address sits inside JSON inside JSON; undo each layer of escaping
            if "\\" not in url:
                break
            try:
                url = json.loads('"' + url.rstrip("\\") + '"')
            except ValueError:
                url = url.replace("\\/", "/").replace("\\u0026", "&").replace("\\", "")
        out["video"] = url
    m = re.search(r'<img[^>]+class="EmbeddedMediaImage"[^>]*?\ssrc="([^"]+)"', page) or \
        re.search(r'<img[^>]+\ssrc="([^"]+)"[^>]*class="EmbeddedMediaImage"', page)
    if m:
        out["image"] = html.unescape(m.group(1))
    return out


def _download(url: str, dest: Path, what: str) -> Path:
    try:
        with requests.get(url, headers={"User-Agent": UA}, timeout=120, stream=True) as r:
            if r.status_code != 200:
                raise Declined(f"{what}: HTTP {r.status_code}")
            size = 0
            with open(dest, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    size += len(chunk)
                    if size > MAX_VIDEO_BYTES:
                        raise Declined(f"{what} is bigger than {MAX_VIDEO_BYTES >> 20} MB")
                    f.write(chunk)
    except requests.RequestException as e:
        raise Declined(f"{what}: {type(e).__name__}") from None
    return dest


def fetch_embed(link: dict, tmp: Path) -> tuple[dict, Path | None, list[Path]]:
    """Instagram's public embed page (the one any website uses to show a post, no login)."""
    kind = "reel" if link["kind"] == "reel" else "p"
    url = f"https://www.instagram.com/{kind}/{link['id']}/embed/captioned/"
    try:
        r = requests.get(url, headers={"User-Agent": UA, "Accept-Language": "en"}, timeout=30)
    except requests.RequestException as e:
        raise Declined(f"Instagram's embed page couldn't be opened ({type(e).__name__})") from None
    if r.status_code != 200 or "/accounts/login" in r.url:
        raise Declined(f"Instagram's embed page answered HTTP {r.status_code}"
                       + (" and asked for a login" if "/accounts/login" in r.url else ""))
    got = parse_embed(r.text)
    print(f"embed page: {len(r.text)} bytes, found " + (", ".join(k for k in ("author", "caption", "video", "image")
                                                                   if got.get(k)) or "nothing"))
    if not (got.get("video") or got.get("image")):
        raise Declined("Instagram's embed page showed no video or image for this post without a login")
    meta = {"author": got.get("author", ""), "authorName": "", "postedAt": None, "caption": got.get("caption", ""),
            "counts": {"likes": got["counts"].get("likes"), "comments": None, "views": None, "shares": None,
                       "saves": None}, "durationSecs": None}
    if got.get("video"):
        return meta, _download(got["video"], tmp / "media.mp4", "Instagram's embed video"), []
    return meta, None, [_download(got["image"], tmp / "image-01.jpg", "Instagram's embed image")]


APIFY = "https://api.apify.com/v2/acts/{actor}/run-sync-get-dataset-items"
APIFY_ACTORS = {"instagram": "apify~instagram-scraper", "tiktok": "clockworks~tiktok-scraper"}


def apify_input(link: dict) -> dict:
    if link["platform"] == "instagram":
        return {"directUrls": [link["url"]], "resultsType": "posts", "resultsLimit": 1, "addParentData": False}
    return {"postURLs": [link["url"]], "resultsPerPage": 1, "shouldDownloadVideos": True,
            "shouldDownloadCovers": False, "shouldDownloadSubtitles": False}


def meta_from_apify(item: dict, platform: str) -> tuple[dict, str, list[str]]:
    """(metadata, video address, image addresses) from one Apify dataset item."""
    if platform == "instagram":
        images = [u for u in (item.get("images") or []) if u] or ([item["displayUrl"]] if item.get("displayUrl") else [])
        meta = {"author": item.get("ownerUsername") or "", "authorName": item.get("ownerFullName") or "",
                "postedAt": item.get("timestamp"), "caption": item.get("caption") or "",
                "counts": {"likes": item.get("likesCount"), "comments": item.get("commentsCount"),
                           "views": item.get("videoPlayCount") or item.get("videoViewCount"), "shares": None,
                           "saves": None},
                "durationSecs": round(float(item["videoDuration"]), 1) if item.get("videoDuration") else None}
        return meta, item.get("videoUrl") or "", images
    author, video = item.get("authorMeta") or {}, item.get("videoMeta") or {}
    meta = {"author": author.get("name") or "", "authorName": author.get("nickName") or "",
            "postedAt": item.get("createTimeISO"), "caption": item.get("text") or "",
            "counts": {"likes": item.get("diggCount"), "comments": item.get("commentCount"),
                       "views": item.get("playCount"), "shares": item.get("shareCount"),
                       "saves": item.get("collectCount")},
            "durationSecs": round(float(video["duration"]), 1) if video.get("duration") else None}
    urls = item.get("mediaUrls") or []
    return meta, (urls[0] if urls else video.get("downloadAddr") or ""), [
        u for u in (item.get("slideshowImageLinks") or []) if isinstance(u, str)] or [
        s.get("downloadLink") for s in (item.get("slideshowImageLinks") or []) if isinstance(s, dict) and s.get("downloadLink")]


def fetch_apify(link: dict, tmp: Path, token: str) -> tuple[dict, Path | None, list[Path]]:
    """The optional paid provider. Only used when APIFY_TOKEN is set and the anonymous fetch was declined."""
    actor = APIFY_ACTORS[link["platform"]]
    try:
        r = requests.post(APIFY.format(actor=actor), headers={"Authorization": f"Bearer {token}"},
                          json=apify_input(link), timeout=300)
    except requests.RequestException as e:
        raise Declined(f"Apify couldn't be reached ({type(e).__name__})") from None
    if r.status_code >= 400:
        raise Declined(f"Apify answered HTTP {r.status_code} (check the APIFY_TOKEN secret and the account's credit)")
    try:
        items = [i for i in r.json() if isinstance(i, dict) and not i.get("error")]
    except ValueError:
        items = []
    if not items:
        raise Declined("Apify returned nothing for this link (private or removed post?)")
    meta, video, images = meta_from_apify(items[0], link["platform"])
    if link.get("shareOnly") and items[0].get("shortCode"):  # now we know which post the share link meant
        link.update(id=items[0]["shortCode"], url=f"https://www.instagram.com/reel/{items[0]['shortCode']}/")
    if video:
        return meta, _download(video, tmp / "media.mp4", "the video from Apify"), []
    files = [_download(u, tmp / f"image-{k + 1:02d}.jpg", "an image from Apify") for k, u in enumerate(images[:20])]
    if not files:
        raise Declined("Apify returned the post's details but no video or images")
    return meta, None, files


def fetch(link: dict, tmp: Path) -> dict:
    """Try the anonymous route, then Instagram's public embed page, then Apify if Graham has added it."""
    reasons = []
    try:
        if link.get("shareOnly"):
            raise Declined(link["shareOnly"])
        info, video = fetch_ytdlp(link, tmp)
        if video is None:
            raise Declined(f"{PLATFORM_NAMES[link['platform']]} gave no video for this link (an image post?)")
        return {"provider": "yt-dlp", "meta": meta_from_ytdlp(info, link["platform"]), "video": video, "images": []}
    except Declined as e:
        reasons.append(str(e))
    if link["platform"] == "instagram" and not link.get("shareOnly"):
        try:
            meta, video, images = fetch_embed(link, tmp)
            return {"provider": "instagram-embed", "meta": meta, "video": video, "images": images}
        except Declined as e:
            reasons.append(str(e))
    token = os.environ.get("APIFY_TOKEN", "").strip()
    if token and link["platform"] in APIFY_ACTORS:
        try:
            meta, video, images = fetch_apify(link, tmp, token)
            return {"provider": "apify", "meta": meta, "video": video, "images": images}
        except Declined as e:
            reasons.append(str(e))
    elif link["platform"] in APIFY_ACTORS:
        reasons.append("the paid fallback isn't switched on (no APIFY_TOKEN secret, see docs/LINKS.md)")
    raise Declined(". Then ".join(reasons))


# ---------------------------------------------------------------- watch

def stamp(t: float) -> str:
    """12.5 -> '0:12.5', 75 -> '1:15'."""
    m, s = divmod(round(float(t), 1), 60)
    return f"{int(m)}:{int(s):02d}" if abs(s - int(s)) < 0.05 else f"{int(m)}:{s:04.1f}"


def frame_times(dur: float, every: float = EVERY, limit: int = MAX_FRAMES) -> tuple[list[float], float]:
    """Times to grab: 0 s, then one per `every` seconds; a long video gets a wider gap, never more frames."""
    if dur <= 0:
        return [0.0], every
    while dur / every > limit:
        every *= 2
    n = int(max(dur - 0.05, 0) // every) + 1
    return [round(k * every, 2) for k in range(n)], every


def has_stream(path: Path, kind: str) -> bool:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", kind, "-show_entries", "stream=codec_type",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    return bool(r.stdout.strip())


def grab(path: Path, t: float, dest: Path, width: int) -> bool:
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(path), "-frames:v", "1",
                        "-vf", f"scale={width}:-2", "-q:v", "5", str(dest)], capture_output=True, text=True)
    return r.returncode == 0 and dest.is_file() and dest.stat().st_size > 0


def _font(size: int):
    from PIL import ImageFont
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow before 10.1
        return ImageFont.load_default()


def sheet(tiles: list[tuple[str, Path]], dest: Path, cols: int, tile_w: int) -> Path:
    """One contact sheet: tiles left to right, each with its label drawn top left."""
    from PIL import Image, ImageDraw
    ims = [(label, Image.open(p).convert("RGB")) for label, p in tiles]
    tile_h = max(im.height * tile_w // im.width for _, im in ims)
    rows = (len(ims) + cols - 1) // cols
    out = Image.new("RGB", (cols * tile_w, rows * tile_h), "white")
    draw, font = ImageDraw.Draw(out), _font(max(18, tile_w // 12))
    for k, (label, im) in enumerate(ims):
        x, y = (k % cols) * tile_w, (k // cols) * tile_h
        out.paste(im.resize((tile_w, max(1, im.height * tile_w // im.width))), (x, y))
        box = draw.textbbox((x + 8, y + 6), label, font=font)
        draw.rectangle((x, y, box[2] + 8, box[3] + 8), fill="black")
        draw.text((x + 8, y + 6), label, fill="white", font=font)
    out.save(dest, quality=72, optimize=True)
    return dest


def video_sheets(path: Path, dur: float, out: Path) -> tuple[list[Path], float]:
    """first.jpg (0 s), hook.jpg (first 5 s, every 0.5 s) and sheet-N.jpg (every ~2.5 s), all low-res."""
    out.mkdir(parents=True, exist_ok=True)
    work = out / "_frames"
    work.mkdir(exist_ok=True)
    made: list[Path] = []
    if grab(path, 0, out / "first.jpg", 540):
        made.append(out / "first.jpg")
    probe = work / "probe.jpg"
    landscape = False
    if grab(path, 0, probe, 320):
        from PIL import Image
        with Image.open(probe) as im:
            landscape = im.width > im.height
    cols, per_sheet = (3, 12) if landscape else (5, 15)
    tile_w = SHEET_WIDTH // cols

    def tiles(times: list[float], tag: str) -> list[tuple[str, Path]]:
        got = []
        for t in times:
            f = work / f"{tag}-{int(t * 100):07d}.jpg"
            if grab(path, t, f, tile_w):
                got.append((stamp(t), f))
        return got

    hook = tiles([t / 2 for t in range(10) if t / 2 < max(dur - 0.05, 0.1)], "h")
    if hook:
        made.append(sheet(hook, out / "hook.jpg", cols, tile_w))
    times, every = frame_times(dur)
    frames = tiles(times, "f")
    for n, i in enumerate(range(0, len(frames), per_sheet), 1):
        made.append(sheet(frames[i:i + per_sheet], out / f"sheet-{n}.jpg", cols, tile_w))
    shutil.rmtree(work, ignore_errors=True)
    return made, every


def image_sheets(images: list[Path], out: Path) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    made = []
    for n, i in enumerate(range(0, len(images), 10), 1):
        tiles = [(f"slide {i + k + 1}", p) for k, p in enumerate(images[i:i + 10])]
        made.append(sheet(tiles, out / f"slides-{n}.jpg", 5, SHEET_WIDTH // 5))
    return made


def pace(path: Path, name: str) -> dict:
    sys.path.insert(0, str(ROOT / "engine"))
    import reference
    dur = reference.duration(path)
    c = reference.card(name, dur, reference.cuts(path, 0.3), [])
    return {k: c[k] for k in ("seconds", "cuts", "cutsInFirst3s", "avgShotSecs", "longestShotSecs", "cutTimes")}


def transcribe(path: Path) -> dict:
    """Timestamped transcript with faster-whisper on CPU. Empty with a note if it can't run."""
    if not has_stream(path, "a"):
        return {"model": None, "language": None, "segments": [], "note": "The video has no sound track."}
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return {"model": None, "language": None, "segments": [], "note": "faster-whisper isn't installed here."}
    name = os.environ.get("WHISPER_MODEL", "small")
    try:
        model = WhisperModel(name, device="cpu", compute_type="int8",
                             download_root=os.environ.get("WHISPER_CACHE") or None)
        segments, info = model.transcribe(str(path), vad_filter=True, beam_size=5)
        rows = [{"start": round(s.start, 1), "end": round(s.end, 1), "text": s.text.strip()} for s in segments]
    except Exception as e:  # a transcript is one part of the result; the frames and counts still matter
        return {"model": name, "language": None, "segments": [], "note": f"Transcript failed: {type(e).__name__}"}
    rows = [r for r in rows if r["text"]]
    return {"model": f"faster-whisper {name}", "language": info.language, "segments": rows,
            "note": "" if rows else "No speech was heard (music or silence only)."}


# ---------------------------------------------------------------- write up

def slug(link: dict, today: str) -> str:
    return f"{today}-{link['platform']}-{re.sub(r'[^A-Za-z0-9_-]', '', link['id'])}"


def _n(v) -> str:
    return f"{int(v):,}" if isinstance(v, (int, float)) and not isinstance(v, bool) else "not shown"


def posted(when) -> str:
    when = str(when or "")
    if not when:
        return "date not shown"
    return when[:10] + (f" {when[11:16]} UTC" if len(when) >= 16 and when[10] == "T" else "")


def issue_title(rec: dict) -> str:
    cap = " ".join((rec.get("caption") or "").split())
    head = cap[:60].rstrip() + ("…" if len(cap) > 60 else "")
    return f"Link: @{rec.get('author') or 'unknown'}, {head or '(no caption)'}"


def issue_body(rec: dict) -> str:
    c, p, t = rec.get("counts") or {}, rec.get("pace") or {}, rec.get("transcript") or {}
    name = PLATFORM_NAMES.get(rec["platform"], rec["platform"])
    dur = rec.get("durationSecs")
    out = [f"**{name}** {rec['kind']} by **@{rec.get('author') or 'unknown'}**"
           + (f" ({rec['authorName']})" if rec.get("authorName") else "")
           + f", posted {posted(rec.get('postedAt'))}"
           + (f", {dur:g} s" if dur else "") + f". [Open the post]({rec['url']})", ""]
    if rec.get("note"):
        out += [f"Graham's note: {rec['note']}", ""]
    out += [f"> {RULES}", "",
            "| likes | comments | views | shares | saves |", "|---|---|---|---|---|",
            f"| {_n(c.get('likes'))} | {_n(c.get('comments'))} | {_n(c.get('views'))} | {_n(c.get('shares'))} | "
            f"{_n(c.get('saves'))} |", "",
            f"Read {rec['fetchedAt'][:16].replace('T', ' ')} UTC through {rec['provider']}. "
            f"Everything is also in `data/links/{rec['slug']}.json`.", ""]
    if p:
        out += ["### Pace", "", "| length | cuts | cuts in first 3 s | average shot | longest hold |", "|---|---|---|---|---|",
                f"| {p['seconds']} s | {p['cuts']} | {p['cutsInFirst3s']} | {p['avgShotSecs']} s | {p['longestShotSecs']} s |", ""]
        if p.get("cutTimes"):
            out += ["Cuts at: " + ", ".join(stamp(x) for x in p["cutTimes"][:80])
                    + (" …" if len(p["cutTimes"]) > 80 else ""), ""]
    out += ["### Caption", "", "> " + (rec.get("caption") or "(none)").replace("\n", "\n> "), ""]
    sheets = rec.get("sheets") or []
    if sheets:
        out += ["### Frames", ""]
        for s in sheets:
            out += [f"**{s['label']}**", "", f'<img src="{s["url"]}" width="900">', ""]
    out += ["### Transcript" + (f" ({t['model']}, {t.get('language') or '?'})" if t.get("model") else ""), ""]
    lines = [f"`{stamp(s['start'])}` {s['text']}  " for s in t.get("segments") or []]
    head, tail = "\n".join(out), ["", "### For Claude", "",
                                  "Note the hook (what is said and shown in the first 3 seconds, and its structure: a "
                                  "number, a time, a quote, an opinion, a question), how fast it gets to the point, how "
                                  "often the picture changes, how it ends and what it asks the viewer to do. "
                                  "Copy structure only. Close this issue when it has been used."]
    room = ISSUE_LIMIT - len(head) - len("\n".join(tail)) - 200
    kept, used = [], 0
    for ln in lines:
        if used + len(ln) + 1 > room:
            kept.append(f"_Transcript cut here to fit. The rest is in `data/links/{rec['slug']}.json`._")
            break
        kept.append(ln)
        used += len(ln) + 1
    if not lines:
        kept = [t.get("note") or "No transcript."]
    return "\n".join([head] + kept + tail)


def failure_body(url: str, reason: str, note: str = "") -> str:
    return "\n".join([f"The link reader could not read {url}", "", f"**Why:** {reason}.", ""]
                     + ([f"Graham's note: {note}", ""] if note else [])
                     + ["Nothing was saved. The reader only fetches what a logged-out visitor can see and never logs "
                        "in, so when a platform asks for a login the answer is this message. See docs/LINKS.md, "
                        "\"When it can't read a link\"."])


def telegram_line(rec: dict | None, reason: str = "") -> str:
    if rec is None:
        return f"Couldn't read that link: {reason}."[:900]
    dur = rec.get("durationSecs")
    what = f"{dur:.0f} s" if dur else f"{rec.get('imageCount') or 'no'} image(s)"
    saved = "Transcript and frames" if (rec.get("transcript") or {}).get("segments") else "Frames"
    return f"Got it: @{rec.get('author') or 'unknown'}, {what}. {saved} saved for Claude."


def open_issue(title: str, body: str, session=requests) -> tuple[int, str]:
    repo, token = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"]
    r = session.post(f"https://api.github.com/repos/{repo}/issues", timeout=30,
                     headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
                     json={"title": title[:250], "body": body, "labels": [LABEL]})
    r.raise_for_status()
    return r.json()["number"], r.json().get("html_url", "")


def tell_graham(text: str) -> None:
    """One line to Graham's Telegram chat, if the bot is set up. Never fails the run."""
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip(), os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not (token and chat):
        return
    from . import telegram
    try:
        telegram.Bot(token).call("sendMessage", {"chat_id": chat, "text": text})
    except telegram.TelegramError as e:
        print(f"::warning::{e}")


# ---------------------------------------------------------------- run

def intake(url: str, note: str, out: Path, media_dir: Path | None, today: str) -> dict:
    try:
        link = resolve(url)
    except Declined as e:
        # An Instagram share link that won't say where it goes can still be handed to Apify, if Graham added it.
        if not (os.environ.get("APIFY_TOKEN", "").strip() and platform_of(url) == "instagram"
                and urlsplit(url).path.startswith("/share/")):
            raise
        link = {"platform": "instagram", "id": urlsplit(url).path.rstrip("/").split("/")[-1], "kind": "reel",
                "url": url, "source": url, "shareOnly": str(e)}
    print(f"{PLATFORM_NAMES[link['platform']]} {link['kind']} {link['id']}")
    with tempfile.TemporaryDirectory() as td:
        got = fetch(link, Path(td))
        name = slug(link, today)
        rec = {"slug": name, "url": link["url"], "sourceUrl": link["source"], "platform": link["platform"],
               "id": link["id"], "kind": link["kind"], "provider": got["provider"], "note": note,
               "fetchedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), **got["meta"]}
        sheets_dir = out / name
        labels: dict[str, str] = {}
        if got["video"] is not None and has_stream(got["video"], "v"):
            rec["pace"] = pace(got["video"], name)
            rec["durationSecs"] = rec["pace"]["seconds"]
            files, every = video_sheets(got["video"], rec["pace"]["seconds"], sheets_dir)
            n = sum(1 for f in files if f.name.startswith("sheet-"))
            for f in files:
                labels[f.name] = ("The frame at 0 s" if f.name == "first.jpg"
                                  else "The hook: first 5 s, one frame every 0.5 s" if f.name == "hook.jpg"
                                  else f"Whole video, one frame every {every:g} s (sheet {f.stem.split('-')[1]} of {n})")
            rec["transcript"] = transcribe(got["video"])
        elif got["video"] is not None:
            files = []
            rec["transcript"] = transcribe(got["video"])
        else:
            rec["kind"], rec["imageCount"] = "images", len(got["images"])
            files = image_sheets(got["images"], sheets_dir)
            labels = {f.name: "Slides" for f in files}
            rec["transcript"] = {"model": None, "language": None, "segments": [], "note": "Image post, nothing spoken."}
        rec["sheets"] = []
        for f in files:
            entry = {"file": f.name, "label": labels.get(f.name, f.name), "url": ""}
            if media_dir is not None:
                dest = media_dir / "links" / name
                dest.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, dest / f.name)
                entry["url"] = media.url_for(f"links/{name}/{f.name}", f.read_bytes(), media.RAW_BASE)
            rec["sheets"].append(entry)
    return rec


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m publish.linkintake")
    ap.add_argument("url")
    ap.add_argument("--note", default="")
    ap.add_argument("--source", default="", help="who asked (tg-<message id>-<n> from Telegram), for the log only")
    ap.add_argument("--media-dir", help="checkout of the media branch; sheets are copied to links/<slug>/ in it")
    ap.add_argument("--out", default=str(ROOT / "out" / "links"))
    ap.add_argument("--issue", action="store_true", help="open the swipe-link issue (needs GITHUB_TOKEN)")
    ap.add_argument("--quiet", action="store_true", help="don't message Telegram")
    args = ap.parse_args(argv)
    urls = find_links(args.url)
    url = urls[0] if urls else args.url.strip()
    note = " ".join(args.note.split())[:500]
    say = (lambda text: None) if args.quiet else tell_graham
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    try:
        rec = intake(url, note, Path(args.out), Path(args.media_dir) if args.media_dir else None, today)
    except Declined as e:
        reason = str(e).rstrip(".")
        print(f"::error::Link not read: {reason}")
        if args.issue:
            try:
                n, _ = open_issue(f"Link not read: {url}"[:120], failure_body(url, reason, note))
                print(f"opened issue #{n}")
            except (requests.RequestException, KeyError) as err:
                print(f"::warning::failure issue not opened: {type(err).__name__}")
        say(telegram_line(None, reason))
        return 1
    if args.issue:
        if args.media_dir and rec["sheets"]:
            media.push(Path(args.media_dir), f"Link reader sheets: {rec['slug']}")
        rec["issue"], rec["issueUrl"] = open_issue(issue_title(rec), issue_body(rec))
        print(f"opened issue #{rec['issue']}")
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / f"{rec['slug']}.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote data/links/{rec['slug']}.json")
    print(telegram_line(rec))
    say(telegram_line(rec))
    return 0


if __name__ == "__main__":
    sys.exit(main())
