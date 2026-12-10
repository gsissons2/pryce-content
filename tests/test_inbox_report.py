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
        self.assertIn("Needs a reply: 1", text)
        self.assertIn("Sam Owner: Re: your letter", text)
        self.assertIn("Action needed (bills, failures): 1", text)
        self.assertIn("Waiting to be filed: 1", text)
        self.assertIn("New in the last 4 hours: 2", text)
        self.assertIn("• Leads - Bark: 1", text)
        self.assertIn("• Inbox: 1", text)

    def test_empty(self):
        text = ir.build_report([], [], "Action needed", 4, {})
        self.assertIn("Inbox is clear", text)
        self.assertIn("nothing", text)

    def test_filed_now(self):
        text = ir.build_report([], [], "Action needed", 4, {"Warm-up": 3})
        self.assertIn("Filed just now: 3 (Warm-up 3)", text)


class MainTest(unittest.TestCase):
    def test_no_secrets_is_a_quiet_skip(self):
        import os
        for k in ("GMAIL_USER", "GMAIL_APP_PASSWORD"):
            os.environ.pop(k, None)
        self.assertEqual(ir.main([]), 0)


if __name__ == "__main__":
    unittest.main()
