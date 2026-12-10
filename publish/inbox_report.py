"""Inbox report for the Pryce Digital mailbox, sent to Graham's Telegram at 9am, 1pm and 5pm.

    python -m publish.inbox_report --hours 4

Reads the mailbox over IMAP (read-only unless autofile is on), then sends one Telegram message:
what is sitting in the inbox (those are the emails that need a reply), what is marked
"Action needed", and what arrived since the last report and where it was filed.

With "autofile": true in config/inbox-rules.json, new inbox mail that matches a rule gets that
rule's Gmail label and leaves the inbox. Nothing is ever deleted: filing only adds a label and
removes the Inbox label.

Secrets: GMAIL_USER, GMAIL_APP_PASSWORD (a Google app password), TELEGRAM_BOT_TOKEN,
TELEGRAM_CHAT_ID. Without them it does nothing and exits 0.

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


def build_report(inbox: list[dict], recent: list[dict], keep_label: str, hours: float, filed_now: dict[str, int]) -> str:
    """inbox / recent: one dict per conversation with name, addr, subject, labels, guess."""
    action = [m for m in inbox if keep_label in m["labels"]]
    reply = [m for m in inbox if keep_label not in m["labels"] and m["guess"] is None]
    unfiled = [m for m in inbox if keep_label not in m["labels"] and m["guess"] is not None]

    out = ["Pryce inbox report", ""]
    if reply:
        out.append(f"Needs a reply: {len(reply)}")
        out += [line(m) for m in reply[:SHOW]]
        if len(reply) > SHOW:
            out.append(f"  and {len(reply) - SHOW} more")
    else:
        out.append("Needs a reply: nothing. Inbox is clear.")
    out.append("")
    if action:
        out.append(f"Action needed (bills, failures): {len(action)}")
        out += [line(m) for m in action[:SHOW]]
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
        _, rows = conn.uid("FETCH", chunk, "(X-GM-THRID X-GM-LABELS INTERNALDATE BODY.PEEK[HEADER.FIELDS (FROM SUBJECT)])")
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
            msg = {"uid": uid.group(1) if uid else "", "thread": thrid.group(1) if thrid else head,
                   "name": name, "addr": addr, "subject": subject, "labels": parse_labels(head),
                   "ts": ts, "guess": classify(f"{name} {addr}", subject, rules)}
            old = msgs.get(msg["thread"])
            if old is None or msg["ts"] >= old["ts"]:
                if old:
                    msg["uids"] = old.get("uids", [old["uid"]]) + [msg["uid"]]
                msgs[msg["thread"]] = msg
            else:
                old.setdefault("uids", [old["uid"]]).append(msg["uid"])
    return sorted(msgs.values(), key=lambda m: -m["ts"])


def autofile(conn: imaplib.IMAP4, inbox: list[dict], keep_label: str) -> dict[str, int]:
    """Label and archive inbox conversations that match a rule. Never deletes anything."""
    done: dict[str, int] = {}
    for m in inbox:
        if m["guess"] is None or keep_label in m["labels"]:
            continue
        uids = ",".join(m.get("uids", [m["uid"]]))
        conn.uid("STORE", uids, "+X-GM-LABELS", f"({_quote(m['guess'])})")
        conn.uid("STORE", uids, "-X-GM-LABELS", "(\\Inbox)")
        done[m["guess"]] = done.get(m["guess"], 0) + 1
        m["filed"] = True
    return done


def run(user: str, password: str, hours: float, config: dict) -> str:
    rules, keep = config["rules"], config.get("keep_label", "Action needed")
    conn = imaplib.IMAP4_SSL("imap.gmail.com")
    try:
        conn.login(user, password)
        conn.select(_quote(all_mail_folder(conn)), readonly=not config.get("autofile"))
        inbox = fetch(conn, "X-GM-RAW \"in:inbox\"", rules)
        filed = autofile(conn, inbox, keep) if config.get("autofile") else {}
        inbox = [m for m in inbox if not m.get("filed")]
        since = datetime.now(timezone.utc) - timedelta(hours=hours)
        recent = fetch(conn, f"X-GM-RAW \"after:{int(since.timestamp())} -in:sent -in:drafts -in:chats\"", rules)
        return build_report(inbox, recent, keep, hours, filed)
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
