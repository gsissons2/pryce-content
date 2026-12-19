"""Inbox report for the Pryce Digital mailbox, sent to Graham's Telegram at 9am, 1pm and 5pm.

    python -m publish.inbox_report --hours 4

Reads the mailbox over IMAP (read-only unless autofile is on), sorts it, then sends one Telegram
message in three parts (Graham, 19 Dec 2026): "Needs you" (rare, each with the reason), "Done for
you" (what Claude dealt with, replies saved as drafts, never sent) and what was filed.

With "autofile": true in config/inbox-rules.json, new inbox mail that matches a rule gets that
rule's Gmail label and leaves the inbox. Mail no rule knows goes to publish/inbox_triage.py:
machine mail (bounces, no-reply senders, mailing lists) is filed; with ANTHROPIC_API_KEY set,
Claude sorts the rest into file / handle / needs Graham. Nothing is ever deleted or sent: filing
only adds a label and removes the Inbox label.

Secrets: GMAIL_USER, GMAIL_APP_PASSWORD (a Google app password), TELEGRAM_BOT_TOKEN,
TELEGRAM_CHAT_ID. Without them it does nothing and exits 0. ANTHROPIC_API_KEY is optional.

This repo is public, so nothing about any email (sender, subject, counts) is ever printed to
the workflow log. Everything goes to Telegram only.
"""
from __future__ import annotations

import argparse
import email
import email.header
import email.utils
import imaplib
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from publish import inbox_triage as triage_mod
from publish.inbox_triage import NEEDS_GRAHAM
from publish.telegram import Bot, TelegramError

RULES_PATH = Path(__file__).resolve().parent.parent / "config" / "inbox-rules.json"
SHOW = 12  # most emails listed per section


# ---------------------------------------------------------------- pure helpers

def decode(value: str | None) -> str:
    if not value:
        return ""
    try:
        return str(email.header.make_header(email.header.decode_header(value))).strip()
    except Exception:
        return value.strip()


def classify(sender: str, subject: str, rules: list[dict]) -> str | None:
    """The label of the first rule that matches, or None (a real email that needs a look)."""
    s, subj = sender.lower(), subject.lower()
    for rule in rules:
        if any(x in s for x in rule.get("from", [])) or any(x in subj for x in rule.get("subject", [])):
            return rule["label"]
    return None


def parse_labels(fetch_head: str) -> list[str]:
    m = re.search(r"X-GM-LABELS \((.*?)\)(?: |$)", fetch_head)
    if not m:
        return []
    found = re.findall(r'"((?:[^"\\]|\\.)*)"|(\S+)', m.group(1))
    return [re.sub(r"\\(.)", r"\1", a) if a else b for a, b in found]


def short(text: str, n: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def line(msg: dict) -> str:
    name = msg["name"] or msg["addr"]
    return f"• {short(name, 28)}: {short(msg['subject'] or '(no subject)', 60)}"


def build_report(inbox: list[dict], recent: list[dict], keep_label: str, hours: float,
                 filed_now: dict[str, int], triage: dict | None = None) -> str:
    """inbox / recent: one dict per conversation with name, addr, subject, labels, guess.

    triage (from triage_inbox): "graham" = emails flagged this run, with a reason; "handled" =
    emails Claude dealt with this run; "signups" = sign-up/verification emails filed; "ai" = whether
    Claude sorted the unknown ones."""
    triage = triage or {}
    reasons = {m["thread"]: m["reason"] for m in triage.get("graham", []) if m.get("thread")}
    needs_you = [m for m in inbox if NEEDS_GRAHAM in m["labels"]]
    action = [m for m in inbox if keep_label in m["labels"] and NEEDS_GRAHAM not in m["labels"]]
    kept = (keep_label, NEEDS_GRAHAM)
    unsorted = [m for m in inbox if not any(k in m["labels"] for k in kept) and m["guess"] is None]
    unfiled = [m for m in inbox if not any(k in m["labels"] for k in kept) and m["guess"] is not None]

    out = ["Pryce inbox report", ""]
    if needs_you:
        out.append(f"Needs you: {len(needs_you)}")
        for m in needs_you[:SHOW]:
            why = reasons.get(m.get("thread"))
            out.append(line(m) + (f"\n   Why: {why}" if why else " (flagged earlier)"))
    else:
        out.append("Needs you: nothing.")
    out.append("")
    if action:
        out.append(f"Action needed (bills, failures): {len(action)}")
        out += [line(m) for m in action[:SHOW]]
        out.append("")

    handled = triage.get("handled", [])
    if handled:
        out.append(f"Done for you: {len(handled)}")
        for m in handled[:SHOW]:
            extra = " Reply drafted (in Drafts, not sent)." if m.get("drafted") else ""
            out.append(line(m) + f"\n   {m['reason']}{extra}")
        out.append("")
    if triage.get("signups"):
        out.append(f"Sign-up and verification emails filed: {triage['signups']}")
        out.append("")

    if unsorted:
        note = "" if triage.get("ai") else " (only an AI key can sort these, so they wait here)"
        out.append(f"Not sorted yet: {len(unsorted)}{note}")
        out += [line(m) for m in unsorted[:SHOW]]
        if len(unsorted) > SHOW:
            out.append(f"  and {len(unsorted) - SHOW} more")
        out.append("")
    if unfiled:
        out.append(f"Waiting to be filed: {len(unfiled)}")
        counts: dict[str, int] = {}
        for m in unfiled:
            counts[m["guess"]] = counts.get(m["guess"], 0) + 1
        out += [f"• {label}: {n}" for label, n in sorted(counts.items(), key=lambda kv: -kv[1])]
        out.append("")

    span = f"last {hours:g} hours"
    if recent:
        out.append(f"New in the {span}: {len(recent)}")
        counts = {}
        for m in recent:
            where = "Inbox" if "\\Inbox" in m["labels"] else next(
                (lab for lab in m["labels"] if not lab.startswith("\\")), "Archived")
            counts[where] = counts.get(where, 0) + 1
        out += [f"• {label}: {n}" for label, n in sorted(counts.items(), key=lambda kv: -kv[1])]
    else:
        out.append(f"New in the {span}: nothing.")
    if filed_now:
        total = sum(filed_now.values())
        out += ["", f"Filed just now: {total} (" + ", ".join(f"{k} {v}" for k, v in filed_now.items()) + ")"]
    return "\n".join(out).strip()


# ---------------------------------------------------------------- mailbox

def _quote(name: str) -> str:
    return '"' + name.replace("\\", "\\\\").replace('"', '\\"') + '"'


def all_mail_folder(conn: imaplib.IMAP4) -> str:
    _, rows = conn.list()
    for row in rows or []:
        text = row.decode("utf-8", "replace")
        if "\\All" in text:
            return text.rsplit(' "/" ', 1)[1].strip().strip('"')
    return "[Gmail]/All Mail"


def fetch(conn: imaplib.IMAP4, criteria: str, rules: list[dict]) -> list[dict]:
    """Newest message of each conversation that matches, newest first."""
    _, data = conn.uid("SEARCH", None, criteria)
    uids = data[0].split() if data and data[0] else []
    if not uids:
        return []
    msgs: dict[str, dict] = {}
    for i in range(0, len(uids), 200):
        chunk = b",".join(uids[i:i + 200]).decode()
        _, rows = conn.uid("FETCH", chunk, "(X-GM-THRID X-GM-LABELS INTERNALDATE BODY.PEEK[HEADER.FIELDS (FROM SUBJECT LIST-UNSUBSCRIBE PRECEDENCE AUTO-SUBMITTED MESSAGE-ID REFERENCES)])")
        for row in rows or []:
            if not isinstance(row, tuple):
                continue
            head = row[0].decode("utf-8", "replace")
            hdr = email.message_from_bytes(row[1])
            name, addr = email.utils.parseaddr(decode(hdr.get("From")))
            subject = decode(hdr.get("Subject"))
            thrid = re.search(r"X-GM-THRID (\d+)", head)
            uid = re.search(r"UID (\d+)", head)
            when = imaplib.Internaldate2tuple(row[0])
            ts = datetime(*when[:6]).timestamp() if when else 0
            headers = {k: decode(hdr.get(k)) for k in ("list-unsubscribe", "precedence", "auto-submitted", "message-id", "references")}
            msg = {"uid": uid.group(1) if uid else "", "thread": thrid.group(1) if thrid else head,
                   "name": name, "addr": addr, "subject": subject, "labels": parse_labels(head),
                   "ts": ts, "guess": classify(f"{name} {addr}", subject, rules), "headers": headers}
            old = msgs.get(msg["thread"])
            if old is None or msg["ts"] >= old["ts"]:
                if old:
                    msg["uids"] = old.get("uids", [old["uid"]]) + [msg["uid"]]
                msgs[msg["thread"]] = msg
            else:
                old.setdefault("uids", [old["uid"]]).append(msg["uid"])
    return sorted(msgs.values(), key=lambda m: -m["ts"])


def file_away(conn: imaplib.IMAP4, m: dict, label: str, done: dict[str, int]) -> None:
    """Add a label and take the conversation out of the inbox. Never deletes anything."""
    uids = ",".join(m.get("uids", [m["uid"]]))
    conn.uid("STORE", uids, "+X-GM-LABELS", f"({_quote(label)})")
    conn.uid("STORE", uids, "-X-GM-LABELS", "(\\Inbox)")
    done[label] = done.get(label, 0) + 1
    m["filed"] = True


def autofile(conn: imaplib.IMAP4, inbox: list[dict], keep_label: str) -> dict[str, int]:
    """Label and archive inbox conversations that match a rule. Never deletes anything."""
    done: dict[str, int] = {}
    for m in inbox:
        if m["guess"] is None or keep_label in m["labels"] or NEEDS_GRAHAM in m["labels"]:
            continue
        file_away(conn, m, m["guess"], done)
    return done


def special_folder(conn: imaplib.IMAP4, flag: str, default: str) -> str:
    _, rows = conn.list()
    for row in rows or []:
        text = row.decode("utf-8", "replace")
        if flag in text:
            return text.rsplit(' "/" ', 1)[1].strip().strip('"')
    return default


def triage_inbox(conn: imaplib.IMAP4, user: str, inbox: list[dict], keep_label: str,
                 done: dict[str, int], use_ai: bool) -> dict:
    """Sort inbox emails no rule knows: machine mail by heuristics, the rest by Claude (if set up).

    Only ever adds labels, archives, and saves reply drafts. Never sends or deletes."""
    result: dict = {"graham": [], "handled": [], "signups": 0, "ai": use_ai}
    todo = [m for m in inbox if not m.get("filed") and m["guess"] is None
            and keep_label not in m["labels"] and NEEDS_GRAHAM not in m["labels"]]
    client = triage_mod._client() if use_ai and todo else None
    asked = 0
    for m in todo:
        label = triage_mod.heuristics(m["addr"], m.get("headers", {}))
        if label:
            if triage_mod.is_signup(m["subject"]):
                result["signups"] += 1
            file_away(conn, m, label, done)
            continue
        if client is None or asked >= triage_mod.MAX_AI:
            continue
        asked += 1
        _, rows = conn.uid("FETCH", m["uid"], "(BODY.PEEK[])")
        raw = next((r[1] for r in rows or [] if isinstance(r, tuple)), b"")
        try:
            d = triage_mod.ask_claude(client, f"{m['name']} <{m['addr']}>", m["subject"], triage_mod.body_text(raw))
        except Exception as e:  # an API problem leaves the email in the inbox for the next run
            print(f"::warning::Claude triage failed ({type(e).__name__}).")
            d = None
        if d is None:
            continue
        if d["bucket"] == "graham":
            uids = ",".join(m.get("uids", [m["uid"]]))
            conn.uid("STORE", uids, "+X-GM-LABELS", f"({_quote(NEEDS_GRAHAM)})")
            m["labels"].append(NEEDS_GRAHAM)
            result["graham"].append({**m, "reason": d["reason"]})
            continue
        if d["bucket"] == "handle":
            drafted = False
            if d["draft"] and m["addr"]:
                h = m.get("headers", {})
                msg = triage_mod.draft_message(user, m["addr"], m["subject"], h.get("message-id", ""),
                                               h.get("references", ""), d["draft"])
                drafts = special_folder(conn, "\\Drafts", "[Gmail]/Drafts")
                conn.append(_quote(drafts), "(\\Draft)", imaplib.Time2Internaldate(datetime.now(timezone.utc)), msg)
                drafted = True
            result["handled"].append({**m, "reason": d["reason"], "drafted": drafted})
        elif triage_mod.is_signup(m["subject"]):
            result["signups"] += 1
        file_away(conn, m, d["label"], done)
    return result


def run(user: str, password: str, hours: float, config: dict) -> str:
    rules, keep = config["rules"], config.get("keep_label", "Action needed")
    conn = imaplib.IMAP4_SSL("imap.gmail.com")
    try:
        conn.login(user, password)
        conn.select(_quote(all_mail_folder(conn)), readonly=not config.get("autofile"))
        inbox = fetch(conn, "X-GM-RAW \"in:inbox\"", rules)
        filed, triage = {}, None
        if config.get("autofile"):
            filed = autofile(conn, inbox, keep)
            triage = triage_inbox(conn, user, inbox, keep, filed, triage_mod.ai_enabled())
        inbox = [m for m in inbox if not m.get("filed")]
        since = datetime.now(timezone.utc) - timedelta(hours=hours)
        recent = fetch(conn, f"X-GM-RAW \"after:{int(since.timestamp())} -in:sent -in:drafts -in:chats\"", rules)
        return build_report(inbox, recent, keep, hours, filed, triage)
    finally:
        try:
            conn.logout()
        except Exception:
            pass


# ---------------------------------------------------------------- cli

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m publish.inbox_report")
    ap.add_argument("--hours", type=float, default=4, help="how far back 'new' looks")
    args = ap.parse_args(argv)

    user = os.environ.get("GMAIL_USER", "").strip()
    password = os.environ.get("GMAIL_APP_PASSWORD", "").replace(" ", "")
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not (user and password and token and chat_id):
        print("Inbox report is not set up yet (docs/SETUP.md section I), skipping.")
        return 0
    config = json.loads(RULES_PATH.read_text(encoding="utf-8"))
    try:
        text = run(user, password, args.hours, config)
    except (imaplib.IMAP4.error, OSError) as e:
        # Say that it failed, never why in detail: the log is public.
        print(f"::warning::Could not read the mailbox ({type(e).__name__}).")
        text = "Pryce inbox report: I could not sign in to the mailbox. The app password may have been removed or changed."
    try:
        Bot(token).call("sendMessage", {"chat_id": chat_id, "text": text[:4000]})
    except TelegramError as e:
        print(f"::warning::{e}")
    print("Inbox report done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
