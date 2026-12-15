import unittest

from scripts.check_delivery import verify


class DeliveryTest(unittest.TestCase):
    def setUp(self):
        self.sha = "a" * 40
        self.report = dict(revision=self.sha, mode="isolated", state="completed",
                           claimed_stage="1", stages={"1": "pass"})
        self.messages = []
        self.add("human", "dispatch")
        self.add("reviewer", "ACCEPT " + self.sha)
        self.add("lead", "FINAL ACCEPTED " + self.sha)

    def add(self, seat, text):
        self.messages.append(dict(sender_type="User" if seat == "human" else "Agent",
                                  sender_id=seat, content=text,
                                  inserted_at=f"2026-12-15T10:00:0{len(self.messages)}Z"))

    def verify(self, more=False):
        verify(dict(messages=self.messages[::-1], has_more=more), self.report,
               "lead", "reviewer", self.sha, "1")

    def test_ok(self):
        self.verify()

    def test_multiple_finals(self):
        self.add("lead", "FINAL ACCEPTED " + self.sha)
        self.assertRaises(ValueError, self.verify)

    def test_no_final(self):
        self.messages.pop()
        self.assertRaises(ValueError, self.verify)

    def test_rejected(self):
        self.messages[1]["content"] = "REJECT " + self.sha
        self.assertRaises(ValueError, self.verify)

    def test_negated_verdict(self):
        self.messages[1]["content"] = "NOT ACCEPTED " + self.sha
        self.assertRaises(ValueError, self.verify)

    def test_changed_head(self):
        self.report["revision"] = "b" * 40
        self.assertRaises(ValueError, self.verify)

    def test_truncated_page(self):
        self.assertRaises(ValueError, self.verify, True)

    def test_steering(self):
        self.add("human", "try again")
        self.assertRaises(ValueError, self.verify)
