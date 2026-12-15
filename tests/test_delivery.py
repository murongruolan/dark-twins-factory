import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from scripts.check_delivery import main, verify
from scripts.delivery_card import render_card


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

    def run_cli(self, *options, passed=8):
        self.report["checks"] = {"1": {"passed": passed, "collected": 8}}
        page = json.dumps(dict(messages=self.messages, has_more=False))
        argv = ["check_delivery", "report.json", "lead", "reviewer", self.sha, "1", *options]
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(page)), patch("sys.argv", argv), \
                patch("pathlib.Path.read_text", return_value=json.dumps(self.report)), \
                redirect_stdout(output):
            try:
                main()
            except SystemExit as error:
                return error.code, output.getvalue()
        return 0, output.getvalue()

    def test_card_accepted(self):
        code, card = self.run_cli("--card", "984")
        self.assertEqual(code, 0)
        for expected in ("已交付", "`aaaaaaa`", "8/8", "16 分 24 秒"):
            self.assertIn(expected, card)
        self.assertTrue(card.endswith("\n"))

    def test_card_blocked_even_when_green(self):
        self.messages.pop()
        code, card = self.run_cli("--card", "1800")
        self.assertNotEqual(code, 0)
        for expected in ("阻塞", "协调席未发最终报告", "8/8", "测试虽全绿", "30 分 0 秒"):
            self.assertIn(expected, card)

    def test_card_does_not_publish_room_text(self):
        self.messages[-1]["content"] = "FINAL BLOCKED private detail"
        code, card = self.run_cli("--card", "0")
        self.assertNotEqual(code, 0)
        self.assertIn("协调席报告阻塞", card)
        self.assertNotIn("private detail", card)

    def test_invalid_counts_or_stale_revision_emit_no_card(self):
        self.assertEqual(self.run_cli("--card", "1", passed=9)[1], "")
        self.report["revision"] = "b" * 40
        self.assertEqual(self.run_cli("--card", "1")[1], "")

    def test_plain_mode(self):
        code, output = self.run_cli()
        self.assertEqual(code, 0)
        self.assertTrue(output.startswith("PASS:"))

    def test_card_empty_and_long_runtime(self):
        for duration, label in ((0, "0 分 0 秒"), (5400, "90 分 0 秒")):
            card = render_card(status="blocked", revision="", passed=0, total=0,
                               elapsed_s=duration)
            for expected in ("未提交", "未运行", "待核查", label):
                self.assertIn(expected, card)
