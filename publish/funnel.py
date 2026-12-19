"""The website half of the daily socials report: what the views turned into.

Reads prycedigital.com/api/funnel/report (prycedigital repo, lib/funnel.ts): visits by source,
taps on our tagged links (publish/links.py), and what visitors did (audits run, forms, calls booked).

No password is stored anywhere. The workflow asks GitHub for the short-lived sign-in token every
Actions run can get (permissions: id-token: write) and the site checks it is this repository's
main branch. Outside Actions there is no token, so the section says it is unavailable.
"""
from __future__ import annotations

import os

from .http import Http

REPORT_URL = "https://prycedigital.com/api/funnel/report"
SOCIAL = ("instagram", "facebook", "tiktok", "youtube", "linkedin")
NAMES = {"instagram": "Instagram", "facebook": "Facebook", "tiktok": "TikTok", "youtube": "YouTube",
         "linkedin": "LinkedIn", "google": "Google search", "bing": "Bing", "duckduckgo": "DuckDuckGo",
         "direct": "Direct (typed or untagged)", "letter": "Letters", "email": "Email", "ai-chat": "AI chats",
         "press": "Press", "google-business": "Google profile", "other-search": "Other search"}
ACTIONS = {"audit_run": "audits started", "audit_completed": "audits finished", "lead_form": "enquiry forms",
           "cal_booking": "calls booked", "cta_book": "Book a call clicks", "cta_audit": "Free audit clicks",
           "cta_call": "phone clicks", "phone_click": "phone clicks", "email_click": "email clicks",
           "cal_click": "Cal link clicks", "cta_other": "other button clicks", "calculator_used": "calculator uses"}
# What counts as an enquiry: someone handed over a site, their details, or a time.
ENQUIRIES = ("audit_completed", "lead_form", "cal_booking")


def oidc_token(http: Http) -> str:
    url, bearer = os.environ.get("ACTIONS_ID_TOKEN_REQUEST_URL", ""), os.environ.get("ACTIONS_ID_TOKEN_REQUEST_TOKEN", "")
    if not (url and bearer):
        return ""
    r = http.request("GET", url, headers={"Authorization": f"Bearer {bearer}"}, params={"audience": REPORT_URL}, dry={})
    return (r.json().get("value") or "") if r.status_code < 400 else ""


def fetch(http: Http, days: int = 7) -> tuple[dict | None, str]:
    """(report, note). The report is None when it could not be read; the note says why."""
    token = oidc_token(http)
    if not token:
        return None, "Website numbers need the workflow's GitHub sign-in token (id-token: write)."
    r = http.request("GET", REPORT_URL, headers={"Authorization": f"Bearer {token}"}, params={"days": days}, dry={})
    if r.status_code >= 400:
        return None, f"Website numbers unavailable (site answered {r.status_code})."
    try:
        return r.json(), ""
    except ValueError:
        return None, "Website numbers unavailable (unreadable answer)."


def _n(value) -> int:
    return int(value or 0)


def _name(source: str) -> str:
    return NAMES.get(source, source)


def by_source(window: dict) -> dict[str, int]:
    out: dict[str, int] = {}
    for row in window.get("sources") or []:
        out[row["source"]] = out.get(row["source"], 0) + _n(row.get("visits"))
    return out


def action_totals(window: dict, sources: tuple[str, ...] | None = None) -> dict[str, int]:
    out: dict[str, int] = {}
    for row in window.get("actions") or []:
        if sources is None or row.get("source") in sources:
            out[row["name"]] = out.get(row["name"], 0) + _n(row.get("n"))
    return out


def _window_lines(title: str, window: dict) -> list[str]:
    totals = window.get("totals") or {}
    visits = by_source(window)
    social = sum(n for s, n in visits.items() if s in SOCIAL)
    lines = [f"{title}: {_n(totals.get('visits')):,} visits, {social:,} from socials, "
             f"{_n(totals.get('link_clicks')):,} taps on tagged links"]
    if visits:
        top = sorted(visits.items(), key=lambda kv: -kv[1])[:7]
        lines.append("- From: " + ", ".join(f"{_name(s)} {n:,}" for s, n in top))
    acts = action_totals(window)
    shown = [f"{n:,} {ACTIONS.get(k, k)}" for k, n in sorted(acts.items(), key=lambda kv: -kv[1]) if n][:6]
    if shown:
        lines.append("- Did: " + ", ".join(shown))
    social_acts = action_totals(window, SOCIAL)
    enquiries = sum(social_acts.get(k, 0) for k in ENQUIRIES)
    if social:
        lines.append(f"- From socials: {enquiries:,} enquiries (audits finished, forms, calls booked)")
    return lines


def top_links(window: dict, limit: int = 5) -> list[str]:
    rows: dict[tuple[str, str], dict] = {}
    for row in window.get("links") or []:
        if row.get("campaign") in ("", "profile") and row.get("content") == "bio":
            key = (row["source"], "profile link")
        else:
            key = (row["source"], row.get("campaign") or "")
        t = rows.setdefault(key, {"clicks": 0, "visits": 0, "acted": 0})
        for k in t:
            t[k] += _n(row.get(k))
    best = sorted(rows.items(), key=lambda kv: -(kv[1]["clicks"] + kv[1]["visits"]))[:limit]
    return [f"- {_name(src)}: {what[11:] if what[:4].isdigit() and len(what) > 11 else what}: {t['clicks']:,} taps, "
            f"{t['visits']:,} visits" + (f", {t['acted']:,} took an action" if t["acted"] else "")
            for (src, what), t in best]


def funnel_line(impressions: int | None, window: dict) -> str:
    """Views -> taps -> visits -> enquiries, with the step rates."""
    visits = by_source(window)
    social = sum(n for s, n in visits.items() if s in SOCIAL)
    taps = _n((window.get("totals") or {}).get("link_clicks"))
    acts = action_totals(window, SOCIAL)
    enquiries = sum(acts.get(k, 0) for k in ENQUIRIES)
    parts = []
    if impressions:
        parts.append(f"{impressions:,} views")
    parts += [f"{taps:,} link taps", f"{social:,} site visits from socials", f"{enquiries:,} enquiries"]
    line = "Funnel (7 days): " + " > ".join(parts)
    if impressions and social:
        line += f". 1 visit per {round(impressions / social):,} views"
    return line


def section(report: dict | None, note: str = "", impressions: int | None = None) -> list[str]:
    """Lines for the Telegram report."""
    if not report:
        return ["", "Website:", f"- {note or 'no numbers yet'}"]
    lines = [""] + _window_lines("Website (last 24 h)", report.get("day") or {})
    week = report.get("period") or {}
    lines += [""] + _window_lines(f"Website (last {report.get('days', 7)} days)", week)
    links = top_links(week)
    if links:
        lines += ["Best links (7 days):"] + links
    lines += ["", funnel_line(impressions, week)]
    since = (report.get("tracking_since") or "")[:10]
    if since:
        lines.append(f"(Website tracking started {since}; earlier visits are not counted.)")
    return lines
