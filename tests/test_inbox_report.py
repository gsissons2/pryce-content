import json
import unittest

from publish import inbox_report as ir

RULES = json.loads(ir.RULES_PATH.read_text(encoding="utf-8"))["rules"]


def msg(name, subject, labels=("\\Inbox",), addr="a@example.com"):
    return {"name": name, "addr": addr, "subject": subject, "labels": list(labels),
            "guess": ir.classify(f"{name} {addr}", subject, RULES)}


class ClassifyTest(unittest.TestCase):
    def test_known_senders(self):
        self.assertEqual(ir.classify("Bark Team team@bark.com", "New lead", RULES), "Leads - Bark")
        self.assertEqual(ir.classify("Vercel notifications@vercel.com", "Deploy", RULES), "Accounts and services")
        self.assertEqual(ir.classify("ATO noreply@ato.gov.au", "News", RULES), "Government and tax")

    def test_warm_up_code_in_subject(self):
        self.assertEqual(ir.classify("Someone x@gmail.com", "Can we talk? | JD5VF75 8GXMD1C", RULES), "Warm-up")

    def test_real_person_is_not_filed(self):
        self.assertIsNone(ir.classify("Sam Owner sam@wattlecreekmotel.com.au", "Re: your letter", RULES))


class LabelsTest(unittest.TestCase):
    def test_parse(self):
        head = '12 (X-GM-THRID 99 X-GM-LABELS ("\\\\Inbox" "Action needed" Newsletters) UID 7 INTERNALDATE "x"'
        self.assertEqual(ir.parse_labels(head), ["\\Inbox", "Action needed", "Newsletters"])

    def test_none(self):
        self.assertEqual(ir.parse_labels("12 (X-GM-LABELS () UID 7"), [])


class ReportTest(unittest.TestCase):
    def test_sections(self):
        inbox = [
            msg("Sam Owner", "Re: your letter"),
            msg("Google Payments", "Payment failure", ("\\Inbox", "Action needed"), "x@google.com"),
            msg("Bark Team", "New lead", addr="team@bark.com"),
        ]
        recent = [msg("Bark Team", "New lead", ("Leads - Bark",), "team@bark.com"), inbox[0]]
        text = ir.build_report(inbox, recent, "Action needed", 4, {})
        self.assertIn("Needs you: nothing.", text)
        self.assertIn("Not sorted yet: 1 (only an AI key", text)
        self.assertIn("Sam Owner: Re: your letter", text)
        self.assertIn("Action needed (bills, failures): 1", text)
        self.assertIn("Waiting to be filed: 1", text)
        self.assertIn("New in the last 4 hours: 2", text)
        self.assertIn("• Leads - Bark: 1", text)
        self.assertIn("• Inbox: 1", text)

    def test_empty(self):
        text = ir.build_report([], [], "Action needed", 4, {})
        self.assertIn("Needs you: nothing.", text)
        self.assertIn("nothing", text)

    def test_filed_now(self):
        text = ir.build_report([], [], "Action needed", 4, {"Warm-up": 3})
        self.assertIn("Filed just now: 3 (Warm-up 3)", text)


class TriageReportTest(unittest.TestCase):
    def test_needs_you_has_the_reason(self):
        m = dict(msg("Nathan", "Your op-ed", ("\\Inbox", "Needs Graham")), thread="t1")
        text = ir.build_report([m], [], "Action needed", 4, {},
                               {"graham": [{**m, "reason": "Editor wants a phone interview."}], "handled": [], "ai": True})
        self.assertIn("Needs you: 1", text)
        self.assertIn("Why: Editor wants a phone interview.", text)

    def test_done_for_you(self):
        h = {**msg("Tara", "Media kit"), "reason": "Sent rates; thanked her.", "drafted": True}
        text = ir.build_report([], [], "Action needed", 4, {}, {"graham": [], "handled": [h], "signups": 2, "ai": True})
        self.assertIn("Done for you: 1", text)
        self.assertIn("Reply drafted (in Drafts, not sent).", text)
        self.assertIn("Sign-up and verification emails filed: 2", text)


class FakeConn:
    """Records what triage does to the mailbox."""
    def __init__(self, raw=b"From: a@b.c\r\nSubject: hi\r\n\r\nHello there"):
        self.stores, self.appends, self.raw = [], [], raw

    def uid(self, cmd, uids, *args):
        if cmd == "STORE":
            self.stores.append((uids, args[0], args[1]))
            return "OK", []
        if cmd == "FETCH":
            return "OK", [(b"1 (UID 1 BODY[] {10}", self.raw), b")"]
        raise AssertionError(cmd)

    def list(self):
        return "OK", [b'(\\HasNoChildren \\Drafts) "/" "[Gmail]/Drafts"']

    def append(self, folder, flags, when, msg):
        self.appends.append((folder, msg))
        return "OK", []


class FakeClient:
    def __init__(self, answer):
        self.answer = answer


def person(name, subject, uid="5", addr="sam@motel.com.au", headers=None):
    m = msg(name, subject, addr=addr)
    return {**m, "uid": uid, "thread": "t" + uid, "headers": headers or {"message-id": "<x@y>"}}


class TriageTest(unittest.TestCase):
    def setUp(self):
        from publish import inbox_triage
        self.t = inbox_triage
        self._ask = inbox_triage.ask_claude
        self._client = inbox_triage._client

    def tearDown(self):
        self.t.ask_claude, self.t._client = self._ask, self._client

    def run_triage(self, inbox, answer, use_ai=True):
        self.t._client = lambda: FakeClient(answer)
        self.t.ask_claude = lambda client, s, subj, body: client.answer
        conn, done = FakeConn(), {}
        res = ir.triage_inbox(conn, "studio@example.com", inbox, "Action needed", done, use_ai)
        return conn, done, res

    def test_machine_mail_filed_without_ai(self):
        inbox = [person("Svc", "Your verification code", "2", "no-reply@dlook.example"),
                 person("Promo", "Big sale", "3", "hello@shop.example", {"list-unsubscribe": "<mailto:x>"}),
                 person("Sam", "Question about rooms", "4")]
        conn, done, res = self.run_triage(inbox, None, use_ai=False)
        self.assertEqual(done, {"Accounts and services": 1, "Newsletters": 1})
        self.assertEqual(res["signups"], 1)
        self.assertFalse(inbox[2].get("filed"))  # a person stays in the inbox
        self.assertEqual(conn.appends, [])

    def test_graham_bucket_stays_in_inbox(self):
        inbox = [person("Sam", "Can we book a call?")]
        conn, done, res = self.run_triage(inbox, {"bucket": "graham", "label": "Clients and prospects",
                                                  "reason": "Prospect wants a call.", "draft": ""})
        self.assertFalse(inbox[0].get("filed"))
        self.assertIn("Needs Graham", inbox[0]["labels"])
        self.assertEqual(conn.stores, [("5", "+X-GM-LABELS", '("Needs Graham")')])
        self.assertEqual(res["graham"][0]["reason"], "Prospect wants a call.")

    def test_handle_saves_a_draft_and_files(self):
        inbox = [person("Tara", "Media kit")]
        conn, done, res = self.run_triage(inbox, {"bucket": "handle", "label": "Press",
                                                  "reason": "Rates sent.", "draft": "Hi Tara,\n\nThanks,"})
        self.assertTrue(inbox[0]["filed"])
        self.assertEqual(done, {"Press": 1})
        self.assertEqual(len(conn.appends), 1)
        folder, raw = conn.appends[0]
        self.assertEqual(folder, '"[Gmail]/Drafts"')
        self.assertIn(b"Subject: Re: Media kit", raw)
        self.assertIn(b"In-Reply-To: <x@y>", raw)
        self.assertTrue(res["handled"][0]["drafted"])

    def test_no_answer_leaves_it(self):
        inbox = [person("Sam", "Hello")]
        conn, done, res = self.run_triage(inbox, None)
        self.assertFalse(inbox[0].get("filed"))
        self.assertEqual(conn.stores, [])

    def test_never_deletes(self):
        inbox = [person("A", "x", "1"), person("B", "y", "2")]
        conn, _, _ = self.run_triage(inbox, {"bucket": "file", "label": "Cold pitches", "reason": "Pitch.", "draft": ""})
        flags = " ".join(f for _, _, f in conn.stores)
        self.assertNotIn("Deleted", flags)
        self.assertNotIn("Trash", flags)


class HeuristicsTest(unittest.TestCase):
    def test_kinds(self):
        from publish.inbox_triage import heuristics
        self.assertEqual(heuristics("MAILER-DAEMON@googlemail.com", {}), "Notifications")
        self.assertEqual(heuristics("noreply-hotfrog@localboard.io", {}), "Accounts and services")
        self.assertEqual(heuristics("security-noreply@linkedin.com", {}), "Accounts and services")
        self.assertEqual(heuristics("x@y.com", {"auto-submitted": "auto-replied"}), "Accounts and services")
        self.assertIsNone(heuristics("sam@motel.com.au", {}))
        self.assertIsNone(heuristics("sam@motel.com.au", {"auto-submitted": "no"}))


class ValidateTest(unittest.TestCase):
    def test_rejects_unknown_label_and_bad_json(self):
        from publish.inbox_triage import validate
        self.assertIsNone(validate("not json"))
        self.assertIsNone(validate('{"bucket":"file","label":"Trash","reason":"x","draft":""}'))
        d = validate('{"bucket":"file","label":"Press","reason":"x","draft":"ignored"}')
        self.assertEqual(d["draft"], "")

    def test_body_text_strips_links_and_html(self):
        from publish.inbox_triage import body_text
        raw = (b"Content-Type: text/html\r\n\r\n<p>Hi <a href='https://x.example/a?b=c'>click</a> "
               b"https://evil.example/x</p><script>bad()</script>")
        text = body_text(raw)
        self.assertNotIn("evil.example", text)
        self.assertNotIn("bad()", text)
        self.assertIn("Hi", text)


class MainTest(unittest.TestCase):
    def test_no_secrets_is_a_quiet_skip(self):
        import os
        for k in ("GMAIL_USER", "GMAIL_APP_PASSWORD"):
            os.environ.pop(k, None)
        self.assertEqual(ir.main([]), 0)


if __name__ == "__main__":
    unittest.main()
