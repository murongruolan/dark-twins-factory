import json
import sqlite3
import unittest
from unittest.mock import patch

from scripts import turn_guard as guard
from scripts.room_usage import usage


class GuardTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("CREATE TABLE part(session_id TEXT, data TEXT)")

    def add(self, session, notice, reason="done"):
        part = {"tool": "jam-runtime_jam_no_reply",
                "state": {"input": {"message_id": notice, "reason": reason}}}
        self.db.execute("INSERT INTO part VALUES (?, ?)", (session, json.dumps(part)))

    def test_distinct_notices_and_sessions(self):
        self.add("one", "a")
        self.add("one", "b")
        self.add("two", "a")
        self.assertFalse(guard.repeated(self.db, "one"))

    def test_same_notice_different_reason(self):
        self.add("one", "a")
        self.add("one", "a", "still done")
        self.assertTrue(guard.repeated(self.db, "one"))

    def test_dormant_binding(self):
        rows = "park room=(parked) uuid=-\nnext room=lab uuid=-"
        self.assertEqual(guard.binding(rows, "lab"), "-")

    def test_usage_excludes_unfinished_and_other_sessions(self):
        self.db.execute("CREATE TABLE message(session_id TEXT, data TEXT)")
        info = dict(role="assistant", modelID="test", finish="stop",
                    tokens={"total": 100, "cache": {"read": 70}})
        for session, row in [("one", info), ("two", info), ("one", dict(info, finish=None))]:
            self.db.execute("INSERT INTO message VALUES (?, ?)", (session, json.dumps(row)))
        self.assertEqual(usage(self.db, "one"), [("test", 1, 1, 100, 70)])

    def test_usage_with_reused_binding(self):
        self.db.execute("CREATE TABLE message(session_id TEXT, data TEXT, time_created INT)")
        info = json.dumps(dict(role="assistant", modelID="test", finish="stop",
                               tokens={"total": 10, "cache": {"read": 8}}))
        for timestamp in (99, 100):
            self.db.execute("INSERT INTO message VALUES ('one', ?, ?)", (info, timestamp))
        self.assertEqual(usage(self.db, "one", 100), [("test", 1, 1, 10, 8)])

    @patch.object(guard, "jam", return_value="room=lab uuid=s room=other uuid=t")
    def test_never_stop_shared_seat(self, jam):
        guard.stop_all("lab", ["lead"], "test")
        jam.assert_called_once_with("sessions", "--as", "lead")

    @patch.object(guard, "jam", return_value="room=lab uuid=s")
    def test_budget(self, jam):
        self.assertEqual(guard.watch(self.db, "lab", ["lead"], 0), 1)
        jam.assert_called_with("stop", "--as", "lead")

    @patch.object(guard, "jam", return_value="room=lab uuid=s")
    def test_loop_stops_all_dedicated_seats(self, jam):
        self.add("s", "a")
        self.add("s", "a")
        self.assertEqual(guard.watch(self.db, "lab", ["lead", "worker"], 60), 1)
        self.assertEqual([c.args[-1] for c in jam.call_args_list if c.args[0] == "stop"],
                         ["lead", "worker"])
