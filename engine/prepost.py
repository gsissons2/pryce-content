#!/usr/bin/env python3
"""Pre-post check: score a post out of 100 before it goes out, with each fix pinned to a second.

Rules, not a trained model. They come from WRITER.md ("What works on short-form", the strict
audits of Dec 2026) and the Ripping-style checks Graham asked for on 18 Dec 2026: the hook lands
in the first 3 seconds, one idea per line, no dead air, a live comment keyword, nothing under the
app buttons. The retention curve is a rough guide built from the same rules, never a measurement.

Hooks first (Graham, 19 Dec 2026; docs/HOOKS.md): on carousels and videos alike the opening is also
checked for what the hook rubric can measure from a spec: a number or dollar figure, the reader named,
no banned opener, and for videos the hook on screen in the first beat and a comment word that is live.
The rubric's other points (proof on frame 0, motion in 3 s, an open question, only-us) need eyes: the
writer scores them in the PR body.

Name the reader first, show the website (Graham, 19 Dec 2026: "the ones that literally go 'motel owners' or
'tradies' as the first word" are best, and "90% are text on colour"): a small bonus when the post names its
reader first (data.audience, or the hook's first words are the reader: "Motel owners:", "Tradies:"), and a
small penalty, "text only: no website on screen", for a video that could show a site on a phone and doesn't
(kinetic, flash, receipt without data.phone). Both are advisory sizes: neither moves a post across holdBelow.

render.py calls run() after each render and writes out/<id>/prepost.json. publish/preview.py
shows the score in the PR comment and fails the check (so the batch can't auto-post) when a post
scores under config/prepost.json "holdBelow". It never blocks the publisher itself.

    python engine/prepost.py queue/<spec>.json [...]   # quick check without rendering (estimates timing)
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "prepost.json"
KEYWORDS_FILE = ROOT / "config" / "comment-automations.json"
CAROUSELS = {"redesign-carousel", "stat-carousel", "list-carousel"}
WORDS_PER_SEC = 2.9      # Emma on Eleven v4 at tempo 1.15, measured on Dec 2026 renders; only for estimates
HOOK_SECS = 3.0
WEBSITE = re.compile(r"\b(websites?|homepages?|home pages?|sites?|web sites?)\b", re.I)
HOOKY = re.compile(r"(\?|\$|\d|\byou\b|\byour\b|\byou're\b|\bstop\b|\bnever\b|\bevery\b)", re.I)
TAG = re.compile(r"\[[^\]]*\]")
COMMENT_WORD = re.compile(r"\bComment\s+([A-Z]{3,})\b")
NUMBER = re.compile(r"(\$|\d|\b(zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|(thir|four|fif|six|seven|eigh|nine)teen|twenty|thirty|forty|fifty|"
                    r"sixty|seventy|eighty|ninety|hundred|thousand|million|half|twice|double)\b)", re.I)
# Starting lists; config/prepost.json "readers" and "bannedOpeners" replace them.
READERS = ["motel", "motor inn", "caravan park", "holiday park", "cabin", "cottage", "b&b", "bnb", "bed and breakfast",
           "guesthouse", "guest house", "glamping", "apartment", "accommodation", "homestead", "inn", "lodge", "retreat",
           "plumber", "electrician", "sparky", "roofer", "builder", "tradie", "trades", "owner"]
BANNED_OPENERS = ["welcome", "hi ", "hi,", "hey", "hello", "g'day", "gday", "did you know", "have you ever", "ever wondered",
                  "in this video", "in this post", "today we", "today i", "let's talk about", "lets talk about",
                  "we're pryce", "we are pryce", "i'm ", "my name is", "here are", "tips for", "are you a", "are you an",
                  "looking for"]


def config() -> dict:
    base = {"enabled": True, "holdBelow": 60}
    if CONFIG.is_file():
        base.update(json.loads(CONFIG.read_text()))
    return base


def live_keywords() -> set[str]:
    if not KEYWORDS_FILE.is_file():
        return set()
    sets = json.loads(KEYWORDS_FILE.read_text()).get("sets", [])
    return {k.upper() for s in sets for k in s.get("keywords", [])}


def _plain(text: str) -> str:
    """Voice tags, kinetic *marks* and curly quotes out, so "[dry] ‘Welcome to..." starts with "welcome"."""
    text = TAG.sub(" ", str(text or "")).replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return " ".join(text.replace("*", "").split())


def names_reader(text: str, readers: list[str]) -> bool:
    low = _plain(text).lower()
    return any(re.search(r"(?<![a-z])" + re.escape(r.lower()) + r"(s|es|'s)?(?![a-z])", low) for r in readers)


def opens_with_reader(text: str, readers: list[str]) -> bool:
    """True when the first words ARE the reader: "Motel owners: ...", "Tradies, ...", "Plumbers: tap your own number."
    The reader has to lead: "Your motel loses $24" and "Why motels hide the price" don't count."""
    low = _plain(text).lower().lstrip("\"' ")
    if not low:
        return False
    m = re.match(r"([^:,.?!;]{2,40})[:,]", low)  # "caravan park owners:" - the part before the first colon or comma
    lead = m.group(1) if m and len(m.group(1).split()) <= 4 else " ".join(low.split()[:2])
    if re.match(r"(your?|you're|why|how|what|when|if|is|are|do|does|most|some|every|no|this|that|the|a|an|my|our)\b", lead):
        return False
    return names_reader(lead, readers)


def shows_website(spec: dict) -> bool:
    """Is one of the invented websites on screen at some point? Story, race and redesign videos are built on
    two screens; a scene shows one only through data.phone (top level, or on a beat)."""
    d = spec.get("data", {})
    if spec.get("format") in ("story-video", "race-video", "redesign-video"):
        return True
    phones = [d.get("phone")] + [b.get("phone") for b in d.get("beats") or [] if isinstance(b, dict)]
    return any(isinstance(p, dict) and p.get("screen") for p in phones)


PHONE_SCENES = {"kinetic", "flash", "receipt"}  # the scenes that can take data.phone (engine/kit/scenes.js, flash.js)


def check_reader_and_picture(spec: dict, rep: "Report") -> None:
    d = spec.get("data", {})
    readers = rep.cfg.get("readers") or READERS
    fmt = spec.get("format")
    if fmt in CAROUSELS:
        hook = d.get("hook") or ""
        firsts = [hook.get("text", "") if isinstance(hook, dict) else hook]
    elif fmt == "scene-video" and d.get("scene") == "flash":
        firsts = [(d.get("flash") or {}).get("hook", "")]
    else:
        first = (d.get("beats") or [{}])[0]
        firsts = [first.get("text", ""), first.get("vo", "")]
    aud = str(d.get("audience") or "").strip()
    if aud:
        rep.bonus("hook.reader_first", 3, f"Names the reader first: \"{aud.rstrip(':')}:\" is on screen from the first frame.")
    elif any(opens_with_reader(t, readers) for t in firsts):
        rep.bonus("hook.reader_first", 2, "The hook's first words name the reader. Set data.audience too, so it is a label on the first frame.")
    else:
        rep.tip("hook.reader_not_first", "Name the reader first: set data.audience (\"Motel owners\", \"Tradies\") so the first words on screen say who it is for.")
    if fmt in CAROUSELS or fmt == "stat-video" or shows_website(spec):
        return
    scene = d.get("scene") or "kinetic"
    if fmt == "scene-video" and scene in PHONE_SCENES:
        rep.fix("visual.text_only", 3, "Text only: no website on screen. Add data.phone ({\"screen\": \"<a screens/ name>\", "
                "\"side\": \"right\"}) so an invented website is in frame.", 0.0, "visual")
    else:
        rep.tip("visual.no_website_scene", f"Text only: no website on screen. The {scene} scene can't show one, so keep these to a small share of the week.")


def banned_opener(text: str, banned: list[str]) -> str | None:
    low = _plain(text).lower().lstrip("\"' ")
    for b in banned:
        if low.startswith(b.lower()) and (b.endswith((" ", ",")) or not low[len(b):len(b) + 1].isalpha()):
            return b.strip(" ,")
    return None


def check_hook_rubric(rep: "Report", cfg: dict, prefix: str, hook: str, support: str, number_in: str,
                      where: str, support_name: str) -> None:
    """What docs/HOOKS.md's rubric asks that a spec can show. prefix is "cover" (carousels) or "hook" (videos)."""
    if not _plain(hook):
        return
    opener = banned_opener(hook, cfg.get("bannedOpeners") or BANNED_OPENERS)
    if opener:
        rep.fix(f"{prefix}.banned_opener", 8, f"{where} opens with \"{opener}\", a banned opener (docs/HOOKS.md). "
                "Open on what the owner loses or gains.", 0.0, "hook")
    if not NUMBER.search(_plain(hook) + " " + _plain(number_in)):
        rep.fix(f"{prefix}.no_number", 4, f"{where} has no number or dollar figure. Put one in: a dollar loss, "
                "a count of taps, a share of sites.", 0.0, "hook")
    if not names_reader(hook + " " + support + " " + getattr(rep, "audience", ""), cfg.get("readers") or READERS):
        rep.fix(f"{prefix}.no_reader", 4, f"Neither {where[0].lower() + where[1:]} nor {support_name} names the reader. "
                "Say who it is for: motel owners, caravan parks, B&Bs, plumbers.", 0.0, "hook")


def _words(text: str) -> list[str]:
    return [w for w in TAG.sub(" ", text or "").replace("...", " ").split() if re.search(r"\w", w)]


def _sentences(text: str) -> int:
    """Full stops, not the "..." pauses the voice direction uses."""
    text = re.sub(r"\.\.\.|…", " ", TAG.sub(" ", text or ""))
    # a full stop inside "6.5" or "Booking.com" doesn't end a sentence
    return len([s for s in re.split(r"[.?!]+(?=\s|$|[\"'’”)])", text) if re.search(r"\w", s)])


class Report:
    def __init__(self, weights: dict | None = None, cfg: dict | None = None):
        self.weights = weights or {}
        self.cfg = cfg or {}
        self.score = 100
        self.fixes: list[dict] = []
        self.dips: list[tuple[float, float]] = []  # (second, extra drop in %)
        self.bonuses: list[dict] = []

    def bonus(self, rule: str, pts: int, msg: str):
        """Points back for something done well. The total never goes over 100 (see run)."""
        pts = int(round(self.weights.get(rule, pts)))
        self.score += pts
        self.bonuses.append({"rule": rule, "pts": pts, "msg": msg})

    def tip(self, rule: str, msg: str):
        """Advice with no points."""
        self.fixes.append({"rule": rule, "pts": 0, "at": None, "area": "tip", "msg": msg})

    def fix(self, rule: str, pts: int, msg: str, at: float | None = None, area: str = ""):
        """pts is the starting weight; config/prepost.json "weights" (tuned weekly by engine/calibrate.py) wins."""
        base, pts = pts, int(round(self.weights.get(rule, pts)))
        self.score -= pts
        self.fixes.append({"rule": rule, "base": base, "pts": pts, "at": None if at is None else round(at, 1), "area": area, "msg": msg})


# Video ---------------------------------------------------------------------
def _timeline(spec: dict, meta: dict | None, voice: list | None):
    """Per beat: (start s, spoken start s, spoken end s, [[word, abs s]]). Estimated when there's no render."""
    beats = spec.get("data", {}).get("beats") or []
    starts = (meta or {}).get("starts") or []
    rows, t = [], 0.0
    for i, b in enumerate(beats):
        v = voice[i] if voice and i < len(voice) else None
        n = len(_words(b.get("vo", "")))
        secs = v["secs"] if v else n / WORDS_PER_SEC
        s0 = starts[i] if i < len(starts) else t
        vo0 = s0 + 0.02
        words = [[w, vo0 + ws] for w, ws in (v.get("words") or [])] if v else \
            [[w, vo0 + k / WORDS_PER_SEC] for k, w in enumerate(_words(b.get("vo", "")))]
        rows.append((s0, vo0, vo0 + secs, words))
        t = vo0 + secs + 0.25
    duration = (meta or {}).get("duration") or (t if rows else 0)
    return rows, duration, bool(voice and any(voice))


def check_flash(spec: dict, rep: Report, meta: dict | None) -> float:
    """A number flash (scene-video, data.scene "flash"): the whole hook and the number are on frame 0,
    so the check is on the words, not on timing."""
    d = spec.get("data", {})
    f = d.get("flash") or {}
    hook, value = str(f.get("hook") or ""), str(f.get("value") or "")
    if not hook:
        rep.fix("hook.no_hook", 15, "No hook (data.flash.hook).", 0.0, "hook")
    else:
        if len(_words(hook)) > 9:
            rep.fix("hook.long", 8, f"The hook is {len(_words(hook))} words. Keep it to 9 or fewer: it is read in one glance.", 0.0, "hook")
        if not HOOKY.search(hook) and not NUMBER.search(hook):
            rep.fix("hook.no_pull", 7, "The hook has no number, question or \"you/your\". Lead with the owner's loss.", 0.0, "hook")
        if not WEBSITE.search(hook + " " + str(f.get("kicker") or "")):
            rep.fix("hook.no_website", 6, "Neither the hook nor the kicker says website or homepage.", 0.0, "hook")
        check_hook_rubric(rep, rep.cfg, "hook", hook, f"{f.get('kicker') or ''} {f.get('line') or ''} {d.get('vo') or ''}",
                          value, "The hook", "the kicker, the line under the number or the spoken line")
    if not value:
        rep.fix("flash.no_number", 15, "No big number (data.flash.value).", 0.0, "hook")
    if not f.get("line"):
        rep.fix("flash.no_line", 6, "No supporting line (data.flash.line): say what the number is a share of.", 0.9, "one idea")
    elif len(_words(f["line"])) > 14 or _sentences(f["line"]) > 1:
        rep.fix("idea.screen_line", 3, "The supporting line is long. One sentence, 14 words at most.", 0.9, "one idea")
    if not f.get("source") or not spec.get("sources"):
        rep.fix("flash.no_source", 10, "No source on screen (data.flash.source) or in \"sources\".", area="one idea")
    n = len(_words(d.get("vo", "")))
    if n > 18 or _sentences(d.get("vo", "")) > 1:
        rep.fix("idea.spoken_line", 3, f"The spoken line is {n} words. One short sentence.", 0.5, "one idea")
    dur = (meta or {}).get("duration") or float(d.get("secs") or 7)
    if dur > 8.05:
        rep.fix("pace.flash_long", 8, f"{dur:.1f} s long. A number flash is 6 to 8 s: cut the spoken line.", dur, "pacing")
    return dur


def check_video(spec: dict, rep: Report, meta: dict | None, voice: list | None):
    d = spec.get("data", {})
    if spec.get("format") == "scene-video" and d.get("scene") == "flash":
        return check_flash(spec, rep, meta)
    beats = d.get("beats") or []
    if not beats:
        rep.fix("video.no_beats", 10, "No beats to check: only story-style videos with data.beats get a full check", area="hook")
        return 0.0
    rows, dur, measured = _timeline(spec, meta, voice)
    first = beats[0]
    s0, vo0, vo1, words = rows[0]

    # Hook: the first 3 seconds (35 points)
    if vo0 > 1.0:
        rep.fix("hook.voice_late", 10, f"The voice starts at {vo0:.1f} s. Start talking within the first second.", vo0, "hook")
    said_site = next((t for w, t in (w for r in rows for w in r[3]) if WEBSITE.search(w)), None)
    if said_site is None or said_site > HOOK_SECS:
        # a design 2 story video opens on the "Website redesign" banner; the other families only have their words
        banner = " Website redesign" if spec.get("format") == "story-video" and d.get("coverOpen") is not False else ""
        on_screen = WEBSITE.search(first.get("text", "")) or WEBSITE.search(json.dumps(d.get("cover", {})) + banner)
        if not on_screen:
            rep.fix("hook.no_website", 10, "Nobody says or shows \"website\" in the first 3 s. Put it in the first spoken line.",
                    said_site or 0.0, "hook")
        elif said_site is None or said_site > HOOK_SECS + 2:
            rep.fix("hook.website_not_said", 4, "\"Website\" is only on screen early, not said. Say it in the first line too.", 0.0, "hook")
    first_stop = next((t for w, t in words if re.search(r"[.?!]$", w.strip("\"'’”)"))), vo1)
    if first_stop > HOOK_SECS:
        rep.fix("hook.first_sentence_long", 8, f"The first sentence runs to {first_stop:.1f} s. Land the hook by 3 s: cut it in two.",
                first_stop, "hook")
    if not HOOKY.search(TAG.sub("", first.get("vo", ""))) and not NUMBER.search(_plain(first.get("vo", ""))):
        rep.fix("hook.no_pull", 7, "The opening line has no number, question or \"you/your\". Lead with the owner's loss.", 0.0, "hook")
    # The hook rubric (docs/HOOKS.md): the hook is on screen in the first beat, with a number, for a named reader
    if not _plain(first.get("text", "")):
        rep.fix("hook.no_frame0_text", 6, "The first beat has no on-screen text, so the hook isn't on the first frame. "
                "Give beat 1 a \"text\" line.", 0.0, "hook")
    opener = banned_opener(first.get("vo", ""), rep.cfg.get("bannedOpeners") or BANNED_OPENERS)
    if opener and not banned_opener(first.get("text", ""), rep.cfg.get("bannedOpeners") or BANNED_OPENERS):
        rep.fix("hook.banned_opener", 8, f"The first spoken line opens with \"{opener}\", a banned opener (docs/HOOKS.md). "
                "Open on what the owner loses or gains.", 0.0, "hook")
    check_hook_rubric(rep, rep.cfg, "hook", first.get("text", "") or first.get("vo", ""), first.get("vo", ""),
                      first.get("vo", ""), "The opening line", "the first spoken line")

    # One idea per line (15 points)
    lost = 0
    for i, b in enumerate(beats):
        at = rows[i][0]
        if b.get("show") != "end" and (len(_words(b.get("text", ""))) > 6 or _sentences(b.get("text", "")) > 2):
            lost += 3
            rep.fix("idea.screen_line", 3, f"Beat {i + 1}: on-screen line holds more than one idea. Two short phrases, 6 words max.", at, "one idea")
        n = len(_words(b.get("vo", "")))
        if n > 18 or _sentences(b.get("vo", "")) > 3:
            lost += 3
            rep.fix("idea.spoken_line", 3, f"Beat {i + 1}: spoken line is {n} words. Split it so each line makes one point.", at, "one idea")
        if lost >= 15:
            break

    # Pacing (20 points)
    pace = 0
    for i in range(len(rows)):
        nxt = rows[i + 1][1] if i + 1 < len(rows) else dur
        gap = nxt - rows[i][2]
        if i + 1 < len(rows) and gap > 1.0 and pace < 20:
            pace += 4
            rep.fix("pace.dead_air", 4, f"{gap:.1f} s of silence after beat {i + 1}. Trim it or start the next line sooner.", rows[i][2], "pacing")
            rep.dips.append((rows[i][2], 6))
        held = (rows[i + 1][0] if i + 1 < len(rows) else dur) - rows[i][0]
        moving = any(beats[i].get(k) for k in ("focus", "tap", "msgs", "lines", "notes", "left", "right", "big", "walk"))
        if held > 4.0 and pace < 20 and not moving:
            pace += 3
            rep.fix("pace.long_hold", 3, f"Beat {i + 1} holds one picture for {held:.1f} s. Add a focus move or a tap.", rows[i][0], "pacing")
            rep.dips.append((rows[i][0] + 3, 5))
    if dur > 25:
        rep.fix("pace.over_25s", 12, f"{dur:.1f} s long. Aim for 15 to 20 s: cut a beat.", dur, "pacing")
    elif dur > 20.5:
        rep.fix("pace.over_20s", 5, f"{dur:.1f} s long. Aim for 15 to 20 s: trim words.", dur, "pacing")
    elif 0 < dur < 7:
        rep.fix("pace.under_7s", 5, f"Only {dur:.1f} s. Under 7 s rarely makes the point.", dur, "pacing")
    if not measured:
        rep.fixes.append({"rule": "note", "pts": 0, "at": None, "area": "note", "msg": "Timing estimated from word counts (no voiced render)."})
    return dur


def retention(rep: Report, dur: float) -> list[int]:
    """A rough per-second curve: an opening drop that grows with every hook fault, a slow slide, dips at dead air."""
    hook_pts = sum(f["pts"] for f in rep.fixes if f["area"] == "hook")
    level, out = 100.0, []
    for s in range(int(dur) + 1):
        if s <= 3:
            level -= (25 + hook_pts) / 4
        else:
            level -= 2.5
        level -= sum(x for at, x in rep.dips if s <= at < s + 1)
        out.append(max(0, round(level)))
    return out


# Carousel ------------------------------------------------------------------
def check_carousel(spec: dict, rep: Report):
    d = spec.get("data", {})
    hook = d.get("hook") or ""
    if isinstance(hook, dict):
        hook = hook.get("text", "")
    if not hook:
        rep.fix("cover.no_hook", 15, "No cover hook (data.hook).", area="hook")
    else:
        if len(hook) > 50 or len(_words(hook)) > 9:
            rep.fix("cover.hook_long", 10, f"Cover hook is {len(_words(hook))} words. Keep it to 9 or fewer so it reads as a thumbnail.", area="hook")
        if not HOOKY.search(hook) and not NUMBER.search(hook):
            rep.fix("cover.no_pull", 7, "Cover hook has no number, question or \"you/your\". Lead with the owner's loss.", area="hook")
    if spec["format"] == "redesign-carousel" and not WEBSITE.search(d.get("hookSub", "")):
        rep.fix("cover.no_website", 5, "hookSub doesn't say website or homepage, so it may not read as a redesign.", area="hook")
    stat = d.get("coverStat") or {}
    check_hook_rubric(rep, rep.cfg, "cover", hook, f"{d.get('hookSub') or ''} {d.get('coverKicker') or ''} {stat.get('label') or ''}",
                      str(stat.get("value") or ""), "The cover hook", "hookSub")


# Carousel method (Graham, 20 Dec 2026; docs/WRITER.md): 60 words at most a slide, and slide 2 is a second hook,
# because Instagram shows a skipped carousel again from slide 2. Small points only, never enough alone to HOLD.
SLIDE_MAX_WORDS = 60
TEXT_KEYS = {"hook", "hookSub", "coverKicker", "kicker", "title", "headline", "sub", "body", "foot", "label", "note",
             "value", "stat", "name", "why", "text", "beforeTitle", "afterTitle", "share", "shareKicker", "caption"}
SKIP_KEYS = {"screen", "screens", "mark", "anchor", "type", "size", "layout", "bg", "visual", "icon", "cta", "audience"}
INTRO = re.compile(r"^\s*(here[’']?s\b|here (is|are)\b|let[’']?s\b|let me\b|so[,.]?\s|in this (post|carousel|one)\b|today (we|i)\b|"
                   r"first,|a quick\b|read on\b|swipe\b|keep reading\b|this is why\b|that[’']?s why\b|the reason\b|"
                   r"why\??$|introducing\b|welcome\b)", re.I)


def _slide_text(node) -> list[str]:
    """Every reader-facing string in one slide's data, in order (titles, kickers, bodies, item names and lines)."""
    out = []
    if isinstance(node, dict):
        for k, v in node.items():
            if k in SKIP_KEYS:
                continue
            if isinstance(v, str) and k in TEXT_KEYS:
                out.append(v)
            elif isinstance(v, (dict, list)):
                out += _slide_text(v)
    elif isinstance(node, list):
        for v in node:
            out += _slide_text(v)
    return out


def carousel_slides(spec: dict) -> list[list[str]]:
    """The text on each slide, worked out from the spec (no render), slide 1 first. Close enough for word counts:
    the kit's fixed labels ("Redesign", footers) are left out. The last call-to-action slide is left out too."""
    d, fmt = spec.get("data") or {}, spec.get("format")
    cover = [x for x in (d.get("hook") if isinstance(d.get("hook"), str) else "", d.get("hookSub"), d.get("coverKicker"),
                         (d.get("coverStat") or {}).get("label") if isinstance(d.get("coverStat"), dict) else None) if isinstance(x, str) and x]
    if fmt == "stat-carousel":
        return [cover] + [_slide_text(s) for s in d.get("slides") or [] if isinstance(s, dict) and s.get("type") != "cta"]
    if fmt == "list-carousel":
        return [cover] + [_slide_text(g) for g in d.get("groups") or [] if isinstance(g, dict)]
    if fmt == "redesign-carousel":
        slides = [cover]
        if ((d.get("design") or 2) >= 2):
            slides.append(_slide_text({k: v for k, v in (d.get("closeup") or {}).items() if k in ("title", "beforeTitle", "afterTitle")}))
        for side in ("before", "after"):
            s = d.get(side) or {}
            slides.append(_slide_text({"title": s.get("title"), "items": s.get("items")}) if isinstance(s, dict) else [])
        if isinstance(d.get("money"), dict):
            slides.append(_slide_text(d["money"]))
        return slides
    return [cover]


def check_carousel_method(spec: dict, rep: Report):
    slides = carousel_slides(spec)
    long = [(i + 1, n) for i, s in enumerate(slides) if (n := len(_words(" ".join(s)))) > SLIDE_MAX_WORDS]
    if long:
        where = ", ".join(f"slide {i} ({n} words)" for i, n in long[:3])
        msg = f"{where}: over {SLIDE_MAX_WORDS} words. One idea a slide, 50 to 60 words at most; split it or cut it (WRITER.md \"Carousel method\")."
        if spec.get("format") == "list-carousel":
            # a list slide is rows to scan, already held to 5 + 12 words an item by list.item_long: advice only
            rep.tip("carousel.slide_words", msg + " On a list, shorter item lines or fewer items a slide.")
        else:
            rep.fix("carousel.slide_words", min(6, 2 * len(long)), msg, area="one idea")
    if len(slides) > 1 and slides[1]:
        # the slide's headline and kicker (its first two lines), not the items under them
        opener = next((s for s in slides[1][:2] if INTRO.search(s)), None)
        if opener:
            rep.fix("carousel.slide2_intro", 3, f"Slide 2 opens like an intro (\"{opener[:50]}\"). Instagram shows a skipped "
                    "carousel again from slide 2, so make it a second hook: the stake again, from a new angle, with its own "
                    "number (WRITER.md \"Carousel method\").", area="hook")


MAX_LIST_SLIDES = 10  # publish/instagram.py MAX_CAROUSEL_ITEMS, publish/facebook.py MAX_PHOTOS
STAT_IN_ITEM = re.compile(r"\d+(\.\d+)?\s?%|\b\d+ (in|of|out of) \d+\b|\$\s?\d")


def list_items(d: dict) -> list[dict]:
    return [it for g in d.get("groups") or [] if isinstance(g, dict) for it in g.get("items") or [] if isinstance(it, dict)]


def check_list(spec: dict, rep: Report):
    """list-carousel (docs/FORMATS.md): the count in the title is the count shown, every item is short enough to
    scan, no statistics in the items (they are advice, and nothing fact-checks them), and the websites are on screen."""
    d = spec.get("data", {})
    groups = [g for g in d.get("groups") or [] if isinstance(g, dict)]
    items = list_items(d)
    m = re.match(r"\s*(\d+)\s+\S", str(d.get("hook") or ""))
    if not m:
        rep.fix("list.no_count", 10, "The title doesn't start with the count. Write it as \"25 things to fix on your motel website\".", area="hook")
    elif int(m.group(1)) != len(items):
        rep.fix("list.count_mismatch", 15, f"The title says {m.group(1)} but the slides show {len(items)} items. They must match.", area="hook")
    if len(groups) + 2 > MAX_LIST_SLIDES:
        rep.fix("list.too_many_slides", 15, f"{len(groups) + 2} slides. Instagram and Facebook take {MAX_LIST_SLIDES}: a cover, "
                f"up to {MAX_LIST_SLIDES - 2} item slides and the last slide.", area="layout")
    long = [it for it in items if len(_words(it.get("name", ""))) > 5 or len(_words(it.get("why", ""))) > 12]
    if long:
        rep.fix("list.item_long", min(9, 3 * len(long)), f"{len(long)} item{'s' if len(long) != 1 else ''} too long to scan "
                f"(name 5 words, line 12 words at most), first: \"{long[0].get('name', '')}\".", area="one idea")
    stats = [it for it in items if STAT_IN_ITEM.search(f"{it.get('name', '')} {it.get('why', '')}")]
    if stats:
        rep.fix("list.stat_in_item", 6, f"\"{stats[0].get('name', '')}\" carries a statistic or a dollar figure. List items are advice: "
                "leave numbers to the data posts, where they are fact-checked.", area="one idea")
    pictured = [g for g in groups if any(isinstance(it.get("visual"), dict) and it["visual"].get("screen") for it in g.get("items") or [] if isinstance(it, dict))]
    cover = [n for n in (d.get("cover") or {}).get("screens") or [] if isinstance(n, str)]
    if len(cover) < 4:
        rep.fix("visual.list_cover", 3, "The cover shows fewer than 4 websites (data.cover.screens). Without them it is text on colour.", area="visual")
    elif groups and len(pictured) * 2 < len(groups):
        rep.fix("visual.list_few", 3, f"Only {len(pictured)} of {len(groups)} item slides show a website. Give at least half a visual "
                "({\"screen\", \"focus\"}).", area="visual")


# Shared --------------------------------------------------------------------
def check_captions_cta(spec: dict, rep: Report, keywords: set[str]):
    caps = spec.get("captions") or {}
    texts = [v if isinstance(v, str) else " ".join(map(str, v.values())) for v in caps.values() if v]
    asked = {w for t in texts for w in COMMENT_WORD.findall(t)}
    cta = spec.get("data", {}).get("cta")
    if spec.get("format") == "list-carousel" and (cta is None or (isinstance(cta, dict) and not cta.get("headline") and cta.get("mode") not in ("save", "follow"))):
        asked.add("AUDIT")  # the list's own last slide: "Comment AUDIT." (engine/kit/list.js DEFAULT_CTA)
    if isinstance(cta, dict):  # the word a video types on screen at the end, or a carousel's "Comment AUDIT." slide
        if isinstance(cta.get("word"), str) and cta["word"].strip():
            asked.add(cta["word"].strip().upper())
        asked |= set(COMMENT_WORD.findall(str(cta.get("headline") or "")))
    dead = sorted(w for w in asked if w not in keywords)
    if dead:
        rep.fix("cta.dead_keyword", 10, f"Comment {', '.join(dead)} has no auto-reply set up. Add it to config/comment-automations.json "
                    "or use a live word.", area="cta")
    elif not asked and cta not in ("save",) and spec.get("funnel") != "top" and not spec.get("account"):
        # top of funnel ends on save or follow, no ask; lane accounts ("account") have no comment replies yet
        rep.fix("cta.no_ask", 5, "No \"Comment WORD\" ask in the captions. Give people one small thing to do.", area="cta")
    ig = caps.get("instagram")
    if isinstance(ig, str) and ig:
        first = ig.strip().splitlines()[0]
        if len(first) > 125:
            rep.fix("cta.caption_cut", 3, "The Instagram caption's first line is cut off at about 125 characters. Shorten it.", area="cta")


def check_candidates(spec: dict, rep: Report):
    """The optional "hooks" list (docs/SPEC.md): the five hooks written for this post. Advice only, no points."""
    hooks = spec.get("hooks")
    if hooks is None:
        return
    rows = [h for h in hooks if isinstance(h, dict) and h.get("text")] if isinstance(hooks, list) else []
    picked = [h for h in rows if h.get("picked")]
    msg = None
    if len(rows) < 5:
        msg = f"\"hooks\" lists {len(rows)} candidate{'s' if len(rows) != 1 else ''}. Write five, ship the best two (docs/HOOKS.md)."
    elif len(picked) != 1:
        msg = f"\"hooks\" marks {len(picked)} as picked. Mark exactly one."
    elif any(isinstance(h.get("score"), (int, float)) and h["score"] > picked[0].get("score", 0) for h in rows):
        msg = "A hook in \"hooks\" outscores the picked one. Ship the best, or say why not in the PR body."
    if msg:
        rep.fixes.append({"rule": "note", "pts": 0, "at": None, "area": "note", "msg": msg})


def check_layout(checks: list, rep: Report):
    warns = [c for c in checks or [] if c.get("level") == "warn"]
    for c in warns[:5]:
        rep.fix("layout.warning", 3, f"Render warning: {c.get('msg', '')}", area="layout")


def run(spec: dict, checks: list | None = None, meta: dict | None = None, voice: list | None = None) -> dict:
    cfg = config()
    if spec.get("format") == "photo-carousel":
        # finished portfolio pictures (the Sissons Design lane): none of the Pryce post rules apply
        return {"id": spec.get("id"), "score": 100, "holdBelow": cfg["holdBelow"], "hold": False,
                "override": "photo-carousel: finished pictures, not scored", "bonuses": [], "fixes": [], "retention": []}
    rep = Report(cfg.get("weights"), cfg)
    rep.audience = str((spec.get("data") or {}).get("audience") or "")  # the chip on the first frame names the reader too
    curve: list[int] = []
    if spec.get("format") in CAROUSELS:
        check_carousel(spec, rep)
        check_carousel_method(spec, rep)
        if spec.get("format") == "list-carousel":
            check_list(spec, rep)
    else:
        dur = check_video(spec, rep, meta, voice)
        curve = retention(rep, dur) if dur else []
    check_reader_and_picture(spec, rep)
    check_captions_cta(spec, rep, live_keywords())
    check_candidates(spec, rep)
    check_layout(checks or [], rep)
    score = min(100, max(0, rep.score))
    hold = bool(cfg.get("enabled", True)) and score < cfg["holdBelow"] and not spec.get("prepostOverride")
    return {"id": spec.get("id"), "score": score, "holdBelow": cfg["holdBelow"], "hold": hold,
            "override": spec.get("prepostOverride"), "bonuses": rep.bonuses,
            "fixes": sorted([f for f in rep.fixes], key=lambda f: (f["at"] is None, f["at"] or 0, -f["pts"])),
            "retention": curve}


SPARK = "▁▂▃▄▅▆▇█"


def sparkline(curve: list[int]) -> str:
    return "".join(SPARK[min(7, max(0, v * 8 // 101))] for v in curve)


def markdown(r: dict) -> str:
    head = f"**Pre-post check: {r['score']}/100**"
    if r.get("hold"):
        head += f" (under {r['holdBelow']}: held, fix before it can post)"
    elif r.get("override"):
        head += f" (override: {r['override']})"
    lines = [head, ""]
    if r.get("retention"):
        c = r["retention"]
        lines += [f"Rough retention guide, per second: `{sparkline(c)}` about {c[3] if len(c) > 3 else c[-1]}% "
                  f"at 3 s, {c[-1]}% at the end (estimated from these rules, not measured).", ""]
    fixes = [f for f in r["fixes"] if f["pts"] or f["area"] in ("note", "tip")]
    for b in r.get("bonuses") or []:
        lines.append(f"- done well (+{b['pts']}): {b['msg']}")
    if not fixes:
        lines.append("Nothing to fix.")
    for f in fixes:
        at = f"{f['at']:.1f} s, " if f["at"] is not None else ""
        pts = f" (−{f['pts']})" if f["pts"] else ""
        lines.append(f"- {at}{f['area']}{pts}: {f['msg']}")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    worst = 100
    for p in argv:
        spec = json.loads(Path(p).read_text())
        r = run(spec)
        worst = min(worst, r["score"])
        print(f"## {r['id']}\n{markdown(r)}")
    return 0 if worst >= config()["holdBelow"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
