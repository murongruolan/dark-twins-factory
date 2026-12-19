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


class OfflineGuardTest(unittest.TestCase):
    """Fake both the subprocess boundary and the monotonic clock, never BAND."""

    def setUp(self):
        from io import StringIO
        self.now = 1000.0
        self.output = StringIO()
        self.calls = []

        def use(mock):
            value = mock.start()
            self.addCleanup(mock.stop)
            return value

        use(patch("sys.stdout", self.output))
        use(patch.object(guard.time, "monotonic", side_effect=lambda: self.now))
        self.sleep = use(patch.object(guard.time, "sleep", side_effect=self.advance))
        self.run = use(patch.object(guard.subprocess, "run", side_effect=self.invoke))
        self.behavior = lambda op, peer, timeout: "room=lab uuid=session"

    def advance(self, seconds):
        self.assertGreater(seconds, 0)
        self.now += seconds

    def invoke(self, args, *, capture_output, text, check, timeout):
        from types import SimpleNamespace
        cmd, op, flag, peer = args
        self.assertEqual((cmd, flag), ("jam", "--as"))
        self.assertIn(op, ("sessions", "stop"))
        self.assertTrue(check and text and capture_output)
        self.assertGreater(timeout, 0)
        self.assertLessEqual(timeout, 10)
        self.calls.append((op, peer, self.now, timeout))
        return SimpleNamespace(stdout=self.behavior(op, peer, timeout))

    @property
    def ops(self):
        return [(op, peer) for op, peer, _, _ in self.calls]

    def test_transient_read_recovers_after_other_seats_first_pass(self):
        def response(op, peer, timeout):
            if len(self.calls) == 1:
                raise OSError("private network diagnostic")
            return "room=lab uuid=s" if op == "sessions" else "OK"
        self.behavior = response
        self.assertEqual(guard.stop_all("lab", ["A", "B", "C"], "elapsed time limit"), 1)
        self.assertEqual(self.ops, [("sessions", "A"), ("sessions", "B"), ("stop", "B"),
                                    ("sessions", "C"), ("stop", "C"), ("sessions", "A"),
                                    ("stop", "A")])
        self.assertIn("BLOCKED: elapsed time limit", self.output.getvalue())
        for peer in "ABC":
            self.assertIn("stop acknowledged: " + peer, self.output.getvalue())
        self.assertNotIn("private", self.output.getvalue())

    def test_stop_timeout_requires_fresh_binding(self):
        for changed in (False, True):
            with self.subTest(changed=changed):
                self.calls.clear()
                self.output.truncate(0)
                self.output.seek(0)

                def response(op, peer, timeout):
                    if len(self.calls) == 2:
                        raise guard.subprocess.TimeoutExpired("secret", timeout)
                    if op == "sessions":
                        r = "other" if changed and len(self.calls) > 2 else "lab"
                        return f"seat room={r} uuid=s"
                    return "OK"
                self.behavior = response
                self.assertEqual(guard.stop_all("lab", ["A"], "original"), 1)
                expected = ["sessions", "stop", "sessions"] + ([] if changed else ["stop"])
                self.assertEqual([op for op, _ in self.ops], expected)
                self.assertIn("stop skipped (unsafe binding): A" if changed
                              else "stop acknowledged: A", self.output.getvalue())
                self.assertNotIn("secret", self.output.getvalue())

    def test_uncertain_stop_is_not_confirmed_by_empty_or_dormant_snapshot(self):
        def response(op, peer, timeout):
            if len(self.calls) == 1:
                return "room=lab uuid=s"
            if op == "stop":
                raise guard.subprocess.CalledProcessError(1, "secret")
            return "room=(parked) uuid=-"
        self.behavior = response
        self.assertEqual(guard.stop_all("lab", ["A"], "original"), 1)
        self.assertEqual(self.ops, [("sessions", "A"), ("stop", "A"),
                                    ("sessions", "A"), ("sessions", "A")])
        self.assertIn("stop unconfirmed: A", self.output.getvalue())
        self.assertNotIn("stop acknowledged:", self.output.getvalue())

    def test_partially_parseable_or_ambiguous_snapshot_never_authorizes_stop(self):
        for bad_row in ("room=other", "uuid=t", "room:other uuid=t", "room= uuid=t",
                        "room=other uuid=", "room=(parked)", "truncated row",
                        "room=lab uuid=s", "room=other uuid=t", "room=lab uuid=s uuid=t"):
            with self.subTest(bad_row=bad_row):
                self.calls.clear()
                self.behavior = lambda *_: "room=lab uuid=s\n" + bad_row
                guard.stop_all("lab", ["A"], "test")
                self.assertGreaterEqual(len(self.ops), 1)
                self.assertLessEqual(len(self.ops), 3)
                self.assertTrue(all(op == ("sessions", "A") for op in self.ops))
        self.assertNotIn("truncated row", self.output.getvalue())

    def test_truncated_snapshot_can_recover_but_foreign_room_is_latched(self):
        for first, expected in [
            ("room=lab uuid=s\ntruncated row", ["sessions", "sessions", "stop"]),
            ("truncated row\nroom=other uuid=t", ["sessions"]),
            ("room=other uuid=t\ntruncated row", ["sessions"]),
            ("room=lab uuid=s\nroom=lab uuid=t", ["sessions"]),
        ]:
            with self.subTest(first=first):
                self.calls.clear()
                self.behavior = lambda *_: first if len(self.calls) == 1 else "room=lab uuid=s"
                guard.stop_all("lab", ["A"], "test")
                self.assertEqual([op for op, _ in self.ops], expected)

    def test_offline_first_seat_does_not_starve_other_seats(self):
        def response(op, peer, timeout):
            if peer == "A":
                self.advance(timeout)
                raise guard.subprocess.TimeoutExpired("secret", timeout)
            return "room=lab uuid=s" if op == "sessions" else "OK"
        self.behavior = response
        guard.stop_all("lab", ["A", "B", "C"], "monitor unavailable")
        self.assertEqual(self.ops, [("sessions", "A"), ("sessions", "B"), ("stop", "B"),
                                    ("sessions", "C"), ("stop", "C"), ("sessions", "A"),
                                    ("sessions", "A")])
        self.assertIn("stop unconfirmed: A", self.output.getvalue())

    def test_all_offline_every_seat_gets_first_round_and_deadlines_hold(self):
        def response(op, peer, timeout):
            self.advance(timeout)
            raise guard.subprocess.TimeoutExpired("private", timeout)
        self.behavior = response
        peers = list("ABCDEFGHIJKL")
        start = self.now
        self.assertEqual(guard.stop_all("lab", peers, "monitor unavailable"), 1)
        self.assertEqual(self.ops, [("sessions", p) for p in peers] * 3)
        self.assertLessEqual(self.now - start, 90 + 1e-7)
        for op, peer, began, timeout in self.calls:
            self.assertLessEqual(began + timeout, start + 90 + 1e-7)
            self.assertEqual(self.output.getvalue().count("stop unconfirmed: " + peer + "\n"), 1)
        self.assertNotIn("acknowledged", self.output.getvalue())

    def test_slow_binding_shortens_subsequent_stop_timeout(self):
        def response(op, peer, timeout):
            if op == "sessions" and peer == "A":
                self.advance(timeout - 0.125)
            return "room=lab uuid=s"
        self.behavior = response
        guard.stop_all("lab", list("ABC"), "test")
        self.assertAlmostEqual(self.calls[1][-1], 0.125)
        self.assertEqual(self.ops[:2], [("sessions", "A"), ("stop", "A")])

    def test_monitor_failure_threshold_retains_reason_and_nonzero_exit(self):
        def response(op, peer, timeout):
            if len(self.calls) <= 3:
                raise OSError("private")
            return "room=lab uuid=s"
        self.behavior = response
        self.assertEqual(guard.watch(None, "lab", ["A"], 100), 1)
        self.assertEqual(self.ops, [("sessions", "A")] * 4 + [("stop", "A")])
        self.assertEqual(self.output.getvalue().splitlines(),
                         ["BLOCKED: monitor unavailable", "stop acknowledged: A"])

    def test_normal_elapsed_budget_without_duplicate(self):
        self.behavior = lambda *_: "room=lab uuid=-"
        self.assertEqual(guard.watch(None, "lab", ["A"], 5), 1)
        self.assertEqual(self.now, 1005)
        self.assertEqual(self.ops, [("sessions", "A")] * 3 + [("stop", "A")])
        self.assertIn("BLOCKED: elapsed time limit", self.output.getvalue())
