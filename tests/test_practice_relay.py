"""Synthetic rooms only. Do not load real specs or send real messages."""
import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

from scripts import practice_relay as relay


class RelayTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name).resolve()
        self.head = "a" * 40
        self.args = Namespace(repo=root, checks=root, base="b" * 40, room="practice", frozen_head=None,
                              ids=("L", "B", "R"), dispatch="0", human="U")
        report = f"COMMIT: {self.head}\nPARENT: {self.args.base}\nChecks: passed."
        messages = [
            ("U", "L", "Task"),
            ("L", "B", "Implement\nTask"),
            ("B", "L", report),
            ("L", "R", f"Review {self.head}\nTask\n{report}"),
            ("R", "L", f"ACCEPT {self.head}"),
            ("L", "U", f"FINAL ACCEPTED {self.head}"),
        ]
        self.page = dict(page=1, total_pages=0, has_more=False, messages=[
            dict(id=str(i), sender_type="User" if author == "U" else "Agent",
                 sender_id=author, content=f"@[[{to}]] {text}",
                 inserted_at=f"2026-12-20T00:00:0{i}Z")
            for i, (author, to, text) in enumerate(messages)])
        self.path = root / "f29-s3-review-first" / "report.json"
        self.path.parent.mkdir()
        self.report = dict(revision=self.head, state="completed", track="exposure",
                           claimed_stage="3", highest_contiguous=3, mode="isolated",
                           stages={"1": "pass", "2": "pass", "3": "pass"},
                           started_at="2026-12-20T00:00:03Z", finished_at="2026-12-20T00:00:04Z")
        self.save()
        self.mock(relay, "ready")
        self.mock(relay.check_frozen, "check", self.head)
        self.mock(relay.review_gate, "verify_history")
        self.freeze = self.mock(relay, "freeze")
        self.read = self.mock(relay, "read_room", self.page)
        self.spec = self.mock(relay, "assignment", "next task")
        self.send = self.mock(relay.turn_guard, "jam")

    def mock(self, module, name, result=None):
        p = patch.object(module, name, return_value=result)
        self.addCleanup(p.stop)
        return p.start()

    def save(self):
        self.path.write_text(json.dumps(self.report), encoding="utf-8")

    def advance(self):
        return relay.advance(self.page, self.args, float("inf"))

    def test_once_after_freeze(self):
        self.spec.side_effect = lambda *_: "next task" if self.freeze.called else self.fail()
        self.assertEqual(self.advance(), "next task")
        with self.assertRaises(FileExistsError):
            self.advance()
        self.send.assert_called_once_with("room", "send", "practice", "next task", "--mention", "L")
        self.spec.assert_called_once()

    def test_ambiguous_send_not_retried(self):
        self.send.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            self.advance()
        with self.assertRaises(FileExistsError):
            self.advance()
        self.send.assert_called_once()

    def test_no_report_no_open(self):
        self.path.unlink()
        with self.assertRaises(ValueError):
            self.advance()
        self.spec.assert_not_called()
        self.send.assert_not_called()

    def test_mismatched_report_or_incomplete_chain(self):
        for key, value in (("revision", self.args.base), ("highest_contiguous", 2),
                           ("mode", "host"), ("stages", {"3": "pass"}),
                           ("started_at", "2026-12-19T01:00:00Z")):
            with self.subTest(key=key):
                old = self.report[key]
                self.report[key] = value
                self.save()
                with self.assertRaises(ValueError):
                    self.advance()
                self.report[key] = old
        self.spec.assert_not_called()
        self.send.assert_not_called()

    def test_wrong_recipient_or_rejected_or_tampered(self):
        for index, old, new in ((5, "[[U]]", "[[R]]"), (5, "ACCEPTED", "BLOCKED"),
                                (4, "ACCEPT", "REJECT"), (3, "passed", "changed"),
                                (5, self.head, self.args.base)):
            msg = self.page["messages"][index]
            original = msg["content"]
            msg["content"] = original.replace(old, new)
            with self.assertRaises((ValueError, relay.audit.Fail, relay.audit.Review)):
                self.advance()
            msg["content"] = original
        self.spec.assert_not_called()
        self.send.assert_not_called()

    def test_changed_after_freeze(self):
        self.read.side_effect = [self.page, dict(self.page, has_more=True)]
        with self.assertRaises(relay.audit.Review):
            self.advance()
        self.send.assert_not_called()

    def test_expired_before_freeze(self):
        with self.assertRaises(ValueError):
            relay.advance(self.page, self.args, 0)
        self.freeze.assert_not_called()
        self.spec.assert_not_called()
        self.send.assert_not_called()

    def test_frozen_read_only_review(self):
        self.args.frozen_head = self.head
        self.assertEqual(self.advance(), "next task")
        self.send.assert_called_once()

    def test_different_revision_cannot_pass_read_only_review(self):
        self.args.frozen_head = "c" * 40
        with self.assertRaisesRegex(ValueError, "read-only revision"):
            self.advance()
        self.spec.assert_not_called()
        self.send.assert_not_called()

    def test_read_only_decision_after_45_minutes(self):
        self.args.frozen_head = self.head
        self.page["messages"][-1]["inserted_at"] = "2026-12-20T00:45:01Z"
        with self.assertRaisesRegex(ValueError, "late read-only"):
            self.advance()
        self.spec.assert_not_called()
        self.send.assert_not_called()

    def test_blocked_final_ends_observation(self):
        msg = self.page["messages"][-1]
        msg["content"] = "@[[U]] FINAL BLOCKED reason"
        self.mock(relay.time, "time", relay.audit.timestamp(self.page["messages"][0]).timestamp())
        self.mock(relay.time, "sleep")
        self.read.side_effect = [self.page, self.page]
        relay.run(self.args)
        self.freeze.assert_not_called()
        self.spec.assert_not_called()
        self.send.assert_not_called()
