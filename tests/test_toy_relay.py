import json
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import Mock, patch

from scripts.toy_relay import check_start, finished, select_dispatch, wait_for_final


def message(index, seat, content):
    return dict(id=str(index), sender_type="User" if seat == "owner" else "Agent",
                sender_id=seat, content=content, inserted_at=f"2026-12-16T00:00:0{index}+00:00")


class RelayTests(unittest.TestCase):
    def setUp(self):
        self.base = "a" * 40
        self.args = SimpleNamespace(room="lab", lead="lead", ids=["lead", "builder", "review"])
        self.previous = message(0, "lead", "FINAL ACCEPTED " + self.base)
        self.dispatch = message(1, "owner", "next assignment")
        self.final = message(5, "lead", "FINAL ACCEPTED " + "b" * 40)
        complete = json.dumps(dict(event="turn_complete", outcome="complete"))
        self.tasks = [message(i, seat, complete) for i, seat in enumerate(self.args.ids, 6)]
        self.guard = Mock()
        self.guard.poll.return_value = None

    def test_dispatch_once(self):
        history = {"messages": [self.previous]}
        self.assertEqual(select_dispatch(history, "lead", self.base), "0")
        history["messages"].append(self.dispatch)
        self.assertRaises(ValueError, select_dispatch, history, "lead", self.base)

    @patch("scripts.toy_relay.page")
    def test_start_requires_verified_toy_revision(self, page):
        self.args.start = 3
        self.args.base = "b" * 40
        self.args.previous_dispatch = "1"
        report = dict(revision=self.args.base, state="completed", mode="isolated",
                      claimed_stage="2", stages={"2": "pass"}, track="toy")
        self.args.previous_report = Mock()
        self.args.previous_report.read_text.return_value = json.dumps(report)
        review = message(4, "review", "ACCEPT " + self.args.base)
        page.return_value = {"has_more": False, "messages": [self.dispatch, review, self.final]}
        check_start(self.args)
        self.args.previous_report.read_text.return_value = json.dumps(dict(report, mode="host"))
        self.assertRaises(ValueError, check_start, self.args)
        self.args.previous_report.read_text.return_value = json.dumps(dict(report, track="other"))
        self.assertRaises(ValueError, check_start, self.args)

    def test_new_wake_requires_new_completion(self):
        start = datetime.fromisoformat(self.dispatch["inserted_at"])
        self.assertTrue(finished(self.tasks, self.args.ids, start))
        self.tasks.append(message(9, "review", '{"event":"turn_started"}'))
        self.assertFalse(finished(self.tasks[::-1], self.args.ids, start))

    @patch("scripts.toy_relay.time.sleep")
    @patch("scripts.toy_relay.page")
    def test_final_after_dispatch(self, page, _sleep):
        page.side_effect = [{"messages": [self.final, self.dispatch, self.previous]},
                            {"messages": self.tasks}]
        _, dispatch, final = wait_for_final(self.args, "0", self.guard, float("inf"))
        self.assertEqual((dispatch["id"], final["id"]), ("1", "5"))

    @patch("scripts.toy_relay.time.sleep")
    @patch("scripts.toy_relay.page")
    def test_extra_human_input_stops(self, page, _sleep):
        page.return_value = {"messages": [self.previous, self.dispatch, message(2, "owner", "go")]}
        self.assertRaisesRegex(ValueError, "human", wait_for_final,
                               self.args, "0", self.guard, float("inf"))

    def test_expired_guard(self):
        self.guard.poll.return_value = 1
        self.assertRaisesRegex(RuntimeError, "guard", wait_for_final,
                               self.args, "0", self.guard, float("inf"))
