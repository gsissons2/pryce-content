#!/usr/bin/env python3
"""Clarity pack: exactly what a stranger sees and hears in each post, and nothing else.

Graham, 19 Dec 2026: a queued hook ("Website: open. Google: closed?") read as gibberish to him.
Before any batch is pushed, a fresh reader with no context (a new Claude agent given ONLY this
pack, see docs/WRITER.md "Clarity audit") must be able to say in one sentence what each post
means and why an owner should care. This script builds that pack from the specs: the words that
really render on screen, in the order they appear, the spoken lines, and the caption. No spec
notes, no hook scores, no file names that explain the idea, and no values that never render
(timings, colours, block ids, layout names).

Each format's lines are taken from the fields its template prints (engine/kit/*.js), not from a
walk over the spec, so a new field shows up here only once it is added below. Pictures are noted in
square brackets: "[phone showing kelpwater-before website]".

    python engine/clarity.py queue/2027-01-*.json > pack.md      # key (number -> file) goes to stderr
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

TAG = re.compile(r"\[[^\]]*\]")
# engine/kit/slides.js CTA: the built-in end cards
CTA = {
    "review": {"kicker": "Is yours doing this?", "headline": "We’ll show you what to fix first.", "sub": "A free review of your homepage on a phone. Plain English, no obligation.", "label": "Book a free review", "url": "prycedigital.com/book"},
    "bio": {"kicker": "Is yours doing this?", "headline": "Free homepage review.", "sub": "Plain English, no obligation. Book it from the link in our bio.", "label": "Book a free review", "url": "Link in bio"},
    "comment": {"kicker": "Want this for yours?", "headline": "Comment AUDIT.", "sub": "We’ll send you a link for a free homepage review. Plain English, no obligation.", "label": "Or book it", "url": "Link in bio"},
    "save": {"kicker": "Worth keeping", "headline": "Save this. Check your site tonight.", "sub": "Want a second pair of eyes? Free homepage review, link in bio.", "label": "Free homepage review", "url": "Link in bio"},
    "redesign": {"kicker": "Want one of these?", "headline": "We redesign one homepage a week. Free.", "sub": "Send us your link. You see it first, before anything gets posted.", "label": "Send your link", "url": "studio@prycedigital.com"},
}
SHARE_SUB = {"review": "Want yours checked? Free homepage review at prycedigital.com/book.", "comment": "Want yours checked? Comment AUDIT."}


def s(v) -> str:
    return " ".join(str(v).split()) if isinstance(v, (str, int, float)) and not isinstance(v, bool) else ""


def add(out: list[str], *vals) -> None:
    """Append each value that is real text."""
    for v in vals:
        t = s(v)
        if t:
            out.append(t)


def join(*vals, sep=" ") -> str:
    return sep.join(t for t in (s(v) for v in vals) if t)


def audience(d: dict) -> str:
    a = s(d.get("audience")).rstrip(": ")
    return f"{a.upper()}:" if a else ""


def screen_name(v) -> str:
    """"screens/kelpwater-before.json" -> "kelpwater-before"; an inlined screen falls back to its business."""
    if isinstance(v, str):
        return Path(v).name.removesuffix(".json")
    if isinstance(v, dict):
        return s(v.get("name")) or s(v.get("business")) or "an invented"
    return ""


def phone_note(p) -> str:
    if not isinstance(p, dict) or not p.get("screen"):
        return ""
    return f"[phone showing {s(p.get('name')) or screen_name(p['screen'])} website]"


def cta_of(d: dict, default="review") -> dict:
    c = d.get("cta")
    return c if isinstance(c, dict) else CTA.get(c or default, CTA[default])


# engine/kit/extras.js END_FREE: the end cards that are a free line, not "Comment WORD"
END_FREE = {"save": {"kicker": "Worth keeping", "headline": "Save this."}, "follow": {"kicker": "More like this", "headline": "Follow for more."}}


def comment_card(d: dict) -> list[str]:
    """The end card of scene and race videos (engine/kit/extras.js endCta): a pill with a small line and
    "Comment WORD", or a free line when cta.mode is save or follow, then one sentence."""
    c = d.get("cta")
    c = ({"mode": c} if c in END_FREE else {}) if isinstance(c, str) else c if isinstance(c, dict) else {}
    out: list[str] = []
    if c.get("mode") in END_FREE or (not c.get("mode") and not c.get("word") and c.get("headline")):
        base = END_FREE.get(c.get("mode")) or END_FREE["save"]
        add(out, c.get("kicker") or base["kicker"], s(c.get("headline") or base["headline"]).upper(), c.get("sub"))
    else:
        add(out, c.get("kicker") or "Want yours checked?", f"COMMENT {s(c.get('word')) or 'AUDIT'}", c.get("sub"))
    return out


def unstar(t) -> str:
    return s(t).replace("*", "")


# ---- scene-video ----------------------------------------------------------
def scene_lines(d: dict) -> list[str]:
    sc = d.get("scene") or "kinetic"
    beats = [b for b in d.get("beats") or [] if isinstance(b, dict)]
    out: list[str] = []
    add(out, audience(d))
    if sc == "flash":
        f = d.get("flash") or {}
        add(out, phone_note(d.get("phone")), f.get("kicker") or "From our study", s(f.get("hook")).upper(), f.get("qualifier"), f.get("value"))
        if f.get("share") is not None:
            out.append(f"[bar filled to {s(f['share'])} in 100]")
        add(out, f.get("line"), f.get("source"))
        return out
    can_phone = sc in ("kinetic", "receipt")
    showing = phone_note(d.get("phone")) if can_phone else ""
    add(out, showing)
    if sc == "chat":
        ch = d.get("chat") or {}
        add(out, join("[text message thread]", ch.get("name"), ch.get("sub"), sep=" · "))
    elif sc == "receipt":
        rc = d.get("receipt") or {}
        add(out, "[a receipt prints line by line]", s(rc.get("title")).upper(), s(rc.get("sub")).upper())
    elif sc == "lock":
        add(out, join("[phone lock screen]", (d.get("lock") or {}).get("date"), sep=" · "))
    end = next((i for i, b in enumerate(beats) if b.get("end")), len(beats) - 1)
    for i, b in enumerate(beats):
        if i == end:
            break
        if can_phone:
            note = phone_note({**(d.get("phone") or {}), **b["phone"]}) if isinstance(b.get("phone"), dict) else ""
            if note and note != showing:
                out.append(note)
                showing = note
        if sc == "kinetic":
            add(out, s(b.get("tag")).upper(), b.get("big"), unstar(b.get("text")).upper())
            continue
        if sc == "lock":
            add(out, join("[clock]", b.get("time")) if b.get("time") else "")
        add(out, b.get("text"))  # the caption for the beat
        for m in b.get("msgs") or []:
            if m.get("time") or m.get("seen"):
                add(out, m.get("time") or m.get("seen"))
            else:
                add(out, join("[message sent]" if m.get("from") == "me" else "[message received]", m.get("text")))
        for ln in b.get("lines") or []:
            if ln.get("head"):
                add(out, s(ln["head"]).upper())
            elif not ln.get("rule"):
                add(out, join(s(ln.get("l")).upper(), ln.get("r"), sep="  "))
        for n in b.get("notes") or []:
            add(out, join("[notification]", join(n.get("title") or n.get("app"), n.get("body"), sep=": ")))
    return out + comment_card(d)


# ---- race-video -----------------------------------------------------------
def race_lines(d: dict) -> list[str]:
    out: list[str] = []
    lab, done = d.get("labels") or {}, d.get("done") or {}
    left, right = lab.get("left") or "The usual website", lab.get("right") or "Our redesign"
    add(out, audience(d))
    out.append(f"[two phones side by side: {screen_name((d.get('before') or {}).get('screen'))} website labelled \"{s(left)}\", "
               f"{screen_name((d.get('after') or {}).get('screen'))} website labelled \"{s(right)}\"]")
    out.append(f"[a counter above each phone, counting {s(d.get('counterLabel')) or 'taps'}]" if d.get("counterLabel") and d.get("mode") == "walk"
               else "[a tap counter above each phone]" if d.get("mode") == "walk" else f"[a running clock, starting {s(d.get('clock') or '10:40')}]")
    sheets = d.get("sheets") or {}
    for b in d.get("beats") or []:
        if b.get("focus") == "end":
            continue
        add(out, b.get("text"))
        for side, name in (("left", left), ("right", right)):
            for a in b.get(side) or []:
                if a.get("type"):
                    add(out, join(f"[typed into the {s(name)} phone]", ", ".join(s(x) for x in a["type"])))
                if a.get("sheet"):
                    sh = sheets.get(side) or {}
                    booked = sh.get("kind") == "booked"
                    add(out, join(f"[pop-up on the {s(name)} phone]", sh.get("title") or ("Booking confirmed" if booked else "Thank you"),
                                  sh.get("sub"), "" if booked else (sh.get("button") or "OK"), sep=" · "))
                    if side == "right":
                        add(out, join("[label turns green]", done.get("right") or "✓ Booked direct"))
                if a.get("lost"):
                    lost = d.get("lost") or {}
                    add(out, join("[red stamp]", s(lost.get("title") or "Booked on Booking.com").upper(), lost.get("sub"), sep=" · "))
                    add(out, join("[label turns red]", done.get("left") or "✕ Lost to Booking.com"))
    # the end card only renders on a beat with focus "end"; a race without one ends on the phones
    return out + (comment_card(d) if any(b.get("focus") == "end" for b in d.get("beats") or []) else [])


# ---- story-video ----------------------------------------------------------
def _look(d: dict) -> dict:
    """engine/kit/video.js lookFor: labels picked from the business name unless data.look sets them."""
    h = 7
    for ch in s(d.get("business")):
        h = (h * 31 + ord(ch)) & 0xFFFFFFFF
    look = d.get("look") or {}
    lab = [["The usual homepage", "Our redesign"], ["Old site", "Rebuilt"], ["Before", "After the rebuild"]][h % 3]
    return {"before": look.get("before") or lab[0], "after": look.get("after") or lab[1],
            "hookTag": look.get("hookTag") or ["Website redesign · Before → After", "Website redesign", "Old site → new site"][(h >> 3) % 3]}


def story_lines(d: dict, v2: bool) -> list[str]:
    out: list[str] = []
    look = _look(d) if v2 else {"before": "Before", "after": "After", "hookTag": ""}
    add(out, audience(d))
    before, after = screen_name((d.get("before") or {}).get("screen")), screen_name((d.get("after") or {}).get("screen"))
    out.append(f"[phone showing {before} website, later {after} website]")
    c = cta_of(d)
    for b in d.get("beats") or []:
        show = b.get("show")
        if show == "hook":
            add(out, s(look["hookTag"]).upper(), s(b.get("text")).upper())
        elif show in ("before", "after"):
            add(out, join(f"[{s(look[show])}]", b.get("text")))
            tags = b.get("tags")
            for t in tags if isinstance(tags, list) else [tags]:
                add(out, join("[label on the page]", t) if s(t) else "")
            if b.get("tap") and show == "after" and isinstance(d.get("payoff"), dict):
                p = d["payoff"]
                call = p.get("kind") == "call"
                add(out, join("[the phone starts a call]" if call else "[booking confirmation]", p.get("title") or ("" if call else "Booking confirmed"), p.get("sub"), sep=" · "))
        elif show == "end":
            if v2:
                add(out, b.get("text"), join(c.get("label"), s(c.get("url")).upper(), sep=" · "))
            else:
                add(out, c.get("kicker"), c.get("headline"), c.get("sub"), join(c.get("label"), c.get("url"), sep=" · "))
    if v2 and d.get("coldOpen"):
        add(out, join("[struck through on the old page]", d.get("strikeText")) if d.get("strikeText") else "")
    return out


# ---- carousels ------------------------------------------------------------
def _pick(items: list, k) -> dict:
    if isinstance(k, str):
        return next((it for it in items if it.get("mark") == k), items[0] if items else {})
    return items[min(max(k or 0, 0), len(items) - 1)] if items else {}


def redesign_slides(d: dict, v2: bool) -> list[list[str]]:
    before, after = d.get("before") or {}, d.get("after") or {}
    bl = d.get("beforeLabel") or "The usual homepage"
    bn, an = screen_name(before.get("screen")), screen_name(after.get("screen"))
    slides: list[list[str]] = []
    if not v2:
        s1: list[str] = []
        add(s1, s(d.get("hook")), d.get("hookSub"), f"[phone showing {bn} website]")
        slides.append(s1)
        for side, lab, name in ((before, "Before", bn), (after, "After", an)):
            sl = [f"[phone showing {name} website]"]
            add(sl, lab, side.get("title"))
            for it in side.get("items") or []:
                add(sl, join(it.get("title"), it.get("body"), sep=": "))
            slides.append(sl)
        s4: list[str] = []
        add(s4, join("Before", before.get("stat"), sep=": "), join("After", after.get("stat"), sep=": "), f"[phones showing {bn} and {an} websites]")
        slides.append(s4)
        c = cta_of(d)
        s5: list[str] = []
        add(s5, c.get("kicker"), c.get("headline"), c.get("sub"), join(c.get("label"), c.get("url"), sep=" · "))
        slides.append(s5)
        return slides
    cov = d.get("cover") or {}
    layout = cov.get("layout") if cov.get("layout") in ("phone", "tilt", "pair", "crop", "type") else "phone"
    s1 = []
    add(s1, audience(d))
    if d.get("banner") is not False:
        add(s1, join("Website redesign", s(d.get("bannerSub") or "How we’d fix it").upper(), sep=" · "))
    add(s1, s(d.get("hook")).upper())
    if (layout == "pair" and cov.get("sub")) or layout in ("phone", "tilt", "crop"):
        add(s1, d.get("hookSub"))
    if layout == "pair":
        s1.append(f"[two phones: {bn} website labelled \"{s(bl)}\", {an} website labelled \"Redesign\"]")
    elif layout == "crop":
        s1.append(f"[close-up of part of the {bn} website, labelled \"{s(bl)}\"]")
    else:
        s1.append(f"[phone showing {bn} website, labelled \"{s(bl)}\"]")
    slides.append(s1)
    cu = d.get("closeup") or {}
    b_it, a_it = _pick(before.get("items") or [], cu.get("before")), _pick(after.get("items") or [], cu.get("after"))
    s2: list[str] = []
    add(s2, s(cu.get("kicker") or "Up close").upper(), cu.get("title") or "The change that matters most",
        join(f"[close-up of the {bn} website, labelled \"{s(bl)}\"]", cu.get("beforeTitle") or b_it.get("title")),
        join(f"[close-up of the {an} website, labelled \"Redesign\"]", cu.get("afterTitle") or a_it.get("title")))
    slides.append(s2)
    for side, lab, name in ((before, f"{s(bl)} · what’s wrong", bn), (after, "Redesign · what changed", an)):
        sl = [f"[phone showing {name} website]"]
        add(sl, lab.upper(), side.get("title"))
        for it in side.get("items") or []:
            add(sl, join(it.get("title"), it.get("body"), sep=": "))
        slides.append(sl)
    s5 = []
    m = d.get("money")
    if isinstance(m, dict):
        sv = m.get("survey") or {}
        add(s5, sv.get("value"), sv.get("body"), sv.get("foot"), s(m.get("kicker")).upper(), m.get("title"))
        for r in m.get("rows") or []:
            add(s5, join(join(r.get("label"), r.get("note"), sep=" (") + (")" if s(r.get("note")) else ""), r.get("value"), sep=": "))
        add(s5, m.get("foot"))
    else:
        add(s5, join(s(bl).upper(), before.get("stat"), sep=": "), join("REDESIGN", after.get("stat"), sep=": "), f"[phones showing {bn} and {an} websites]")
    slides.append(s5)
    c = cta_of(d)
    s6: list[str] = []
    if c.get("dm"):
        add(s6, s(c.get("kicker")).upper(), c.get("headline"), c.get("sub"))
        if c.get("rec") is not False:
            add(s6, f"[small phone showing {bn} website, marked as a recording]", "● REC 1:52",
                *(c.get("gets") or ["Your site, recorded on a phone", "Where people get stuck", "The first thing I’d fix"]))
    elif d.get("share"):
        key = d.get("cta") if isinstance(d.get("cta"), str) else "review"
        add(s6, s(d.get("shareKicker") or c.get("shareKicker") or "Know one?").upper(), d.get("share"),
            c.get("shareSub") or SHARE_SUB.get(key) or "Want yours checked? It’s free, in plain English, no obligation.")
    else:
        add(s6, s(c.get("kicker")).upper(), c.get("headline"), c.get("sub"))
    if c.get("url"):
        add(s6, join(s(c.get("label")).upper(), s(c.get("url")).upper(), sep=" · "))
    slides.append(s6)
    return slides


def stat_slide(sl: dict) -> list[str]:
    """One stat-carousel slide, by type (engine/kit/slides.js STAT and statV2)."""
    t, out = sl.get("type"), []
    if t == "cta":
        c = sl.get("cta") if isinstance(sl.get("cta"), dict) else CTA.get(sl.get("cta") or "review", CTA["review"])
        add(out, s(c.get("kicker")).upper(), c.get("headline"), c.get("sub"))
        if c.get("dm") and c.get("gauge"):
            add(out, f"[score dial showing {s(c['gauge'].get('value'))} out of 100]", "● REC 1:52", *(c.get("gets") or []))
        if c.get("url"):
            add(out, join(s(c.get("label")).upper(), s(c.get("url")).upper(), sep=" · "))
        return out
    add(out, s(sl.get("kicker")).upper())
    if t == "bars":
        add(out, sl.get("title"))
        for b in sl.get("bars") or []:
            add(out, join(b.get("label"), b.get("display") if b.get("display") is not None else join(b.get("value"), sl.get("unit"), sep=""), sep=": "))
        mk = sl.get("marker")
        if isinstance(mk, dict):
            add(out, join("[line on the chart]", mk.get("note")))
    elif t == "statement":
        add(out, sl.get("title"))
        for f in sl.get("facts") or []:
            add(out, join(f.get("value"), f.get("label"), sep=": "))
        add(out, sl.get("body"))
    elif t == "list":
        add(out, sl.get("title"))
        for n, it in enumerate(sl.get("items") or [], 1):
            add(out, f"{n:02d}  " + join(it.get("title"), it.get("body"), sep=": "))
    elif t == "loading":
        add(out, "[drawing of a phone with an empty page]", s(sl.get("button") or "Book now").upper(), sl.get("status") or "Still loading · 9.4 s", sl.get("title"), sl.get("body"))
    elif t == "percent":
        add(out, sl.get("value"), sl.get("body"), "[100 squares, that share filled in]", "EACH SQUARE IS 1% OF SITES")
    elif t == "bignum":
        add(out, join(sl.get("value"), sl.get("unit")), sl.get("body"))
    elif t == "proofcard":
        add(out, sl.get("title"), join(sl.get("score"), "out of 100, Google’s phone test") if s(sl.get("score")) else "")
        for r in sl.get("rows") or []:
            add(out, join(r.get("label"), r.get("value"), sep=": "))
        add(out, sl.get("body"))
    else:  # a type this script doesn't know: show its plain text fields rather than nothing
        add(out, sl.get("title"), sl.get("value"), sl.get("body"))
    return out


def stat_slides(d: dict, v2: bool) -> list[list[str]]:
    slides: list[list[str]] = []
    footer = s(d.get("footer"))
    if v2 and d.get("hook"):
        cov = d.get("cover") or {}
        st = d.get("coverStat") or {}
        s1: list[str] = []
        add(s1, audience(d), s(d.get("coverKicker") or "From our study").upper())
        if (cov.get("layout") or "number") == "type":
            add(s1, s(d.get("hook")).upper(), join(st.get("value"), s(st.get("label")).upper(), sep=" · "))
        else:
            g = d.get("coverGauge")
            if isinstance(g, dict):
                add(s1, f"[score dial showing {s(g.get('value'))}, with a mark at {s(g.get('markLabel') or 'Good: 90+')}]")
            add(s1, st.get("value"), s(st.get("label")).upper(), s(d.get("hook")).upper(), d.get("hookSub"))
        add(s1, footer)
        slides.append(s1)
    for sl in d.get("slides") or []:
        out = stat_slide(sl)
        add(out, sl.get("foot") or footer)
        slides.append(out)
    return slides


# engine/kit/list.js DEFAULT_CTA
LIST_CTA = {"kicker": "Want yours checked?", "headline": "Comment AUDIT.", "sub": "I’ll send you a link for a free homepage review. Plain English, no obligation.",
            "label": "Or go straight to", "url": "prycedigital.com/audit"}


def list_slides(d: dict) -> list[list[str]]:
    """list-carousel (engine/kit/list.js): the cover, one slide per group, the last slide."""
    groups = [g for g in d.get("groups") or [] if isinstance(g, dict)]
    total = sum(len(g.get("items") or []) for g in groups)
    footer = s(d.get("footer")) or "Save this for later"
    m = re.match(r"\s*(\d+)\s+(.+)$", s(d.get("hook")))
    s1: list[str] = []
    add(s1, audience(d), m.group(1) if m else "", (m.group(2) if m else s(d.get("hook"))).upper(), d.get("hookSub"))
    names = [screen_name(n) for n in (d.get("cover") or {}).get("screens") or [] if isinstance(n, str)]
    if names:
        s1.append(f"[a wall of small phones showing {', '.join(names)} websites]")
    s1.append("Swipe →")
    slides, n = [s1], 0
    for g in groups:
        items = [it for it in g.get("items") or [] if isinstance(it, dict)]
        sl = [f"{n + 1} TO {n + len(items)} of {total}"]
        add(sl, g.get("title"))
        for it in items:
            n += 1
            v = it.get("visual") if isinstance(it.get("visual"), dict) else {}
            note = f"[small picture: part of the {screen_name(v['screen'])} website]" if v.get("screen") else "[small icon]" if v.get("icon") else ""
            add(sl, join(f"{n:02d}  " + join(it.get("name"), it.get("why"), sep=": "), note))
        add(sl, footer)
        slides.append(sl)
    c = d.get("cta")
    if isinstance(c, dict) and c.get("mode") in END_FREE:  # a free last slide: no comment word, no link box unless given
        c = {**END_FREE[c["mode"]], "sub": "", **c}
    else:
        c = {**LIST_CTA, **c} if isinstance(c, dict) else CTA.get(c, LIST_CTA)
    last: list[str] = []
    add(last, s(c.get("kicker")).upper(), c.get("headline"), c.get("sub"))
    if c.get("url"):
        add(last, join(s(c.get("label")).upper(), s(c.get("url")).upper(), sep=" · "))
    add(last, footer)
    slides.append(last)
    return slides


# ---- pack -----------------------------------------------------------------
def shown(spec: dict) -> list[str]:
    """Every line of text that renders, in the order a viewer meets it. Carousels: "Slide n:" headers between."""
    fmt, d = spec.get("format", ""), spec.get("data") or {}
    v2 = (spec.get("design") or 1) >= 2
    if fmt == "scene-video":
        return scene_lines(d)
    if fmt == "race-video":
        return race_lines(d)
    if fmt == "story-video":
        return story_lines(d, v2)
    if fmt in ("redesign-carousel", "stat-carousel", "list-carousel"):
        slides = redesign_slides(d, v2) if fmt == "redesign-carousel" else list_slides(d) if fmt == "list-carousel" else stat_slides(d, v2)
        out: list[str] = []
        for n, sl in enumerate(slides, 1):
            out.append(f"Slide {n}:")
            out += sl
        return out
    if fmt == "stat-video":
        return [ln for sl in d.get("slides") or [] for ln in stat_slide(sl)]
    if fmt == "redesign-video":
        out = []
        add(out, d.get("hook"))
        for side, lab in ((d.get("before") or {}, "Before"), (d.get("after") or {}, "After")):
            add(out, f"[phone showing {screen_name(side.get('screen'))} website]", lab, side.get("title"))
            for it in side.get("items") or []:
                add(out, join(it.get("title"), it.get("body"), sep=": "))
        c = cta_of(d)
        add(out, c.get("kicker"), c.get("headline"), c.get("sub"), join(c.get("label"), c.get("url"), sep=" · "))
        return out
    return []


def spoken(spec: dict) -> list[str]:
    d = spec.get("data") or {}
    lines = [b.get("vo") for b in d.get("beats") or [] if isinstance(b, dict)]
    if spec.get("format") == "scene-video" and d.get("scene") == "flash":
        lines = [d.get("vo")]
    return [t for t in (" ".join(TAG.sub(" ", s(v)).split()) for v in lines) if t]


def caption(spec: dict) -> str:
    caps = spec.get("captions") or {}
    for plat in ("instagram", "tiktok", "facebook"):
        if isinstance(caps.get(plat), str) and caps[plat].strip():
            return caps[plat]
    yt = caps.get("youtube")
    if isinstance(yt, dict):
        return ((yt.get("title") or "") + "\n" + (yt.get("description") or "")).strip()
    return ""


def pack(spec: dict, n: int) -> str:
    kind = "Video" if "video" in spec.get("format", "") else "Swipe-through picture post"
    out = [f"## Post {n} ({kind})", "", "On screen, in order:"]
    for t in shown(spec):
        out.append(f"\n{t}" if re.fullmatch(r"Slide \d+:", t) else f"- {t}")
    said = spoken(spec)
    if said:
        out += ["", "Voice says:"] + [f"- {t}" for t in said]
    cap = caption(spec)
    out += ["", "Caption under the post:", "> " + cap.replace("\n", "\n> ") if cap else "> (none)", ""]
    return "\n".join(out)


def main(argv: list[str]) -> int:
    paths = [Path(p) for p in argv if p.endswith(".json")]
    if not paths:
        print(__doc__)
        return 1
    key = []
    for n, p in enumerate(paths, 1):
        spec = json.loads(p.read_text())
        print(pack(spec, n))
        # the key (stderr only) also says which lane account a post is for, so packs can be read per account
        key.append(f"{n}\t{p.name}" + (f"\t{spec['account']}" if isinstance(spec, dict) and spec.get("account") else ""))
    sys.stderr.write("\n".join(key) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
