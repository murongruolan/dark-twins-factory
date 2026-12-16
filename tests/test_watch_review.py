import unittest
from unittest.mock import patch

from scripts import watch_review as live


def page(*events):
    rows = [("U", "@[[L]] Task PRIVATE"), *events]
    return dict(page=1, total_pages=1, has_more=False, messages=[
        dict(id=str(i), sender_id=s, sender_type="User" if s == "U" else "Agent",
             inserted_at=f"2026-12-16T00:00:{i:02d}Z", content=t)
        for i, (s, t) in enumerate(rows)])


REPORT = "COMMIT: " + "a" * 40 + "\nChecks: 4 passed."
CYCLE = [("L", "@[[B]] Implement.\nTask PRIVATE"), ("B", "@[[L]] " + REPORT),
         ("L", "@[[R]] Review.\nTask PRIVATE\n" + REPORT)]
FINAL = ("L", "@[[U]] FINAL ACCEPTED")


class WatchTest(unittest.TestCase):
    def setUp(self):
        self.watch = live.Watch("0", "L", "B", "R", "PRIVATE")
        self.events = []
        mock = patch.object(live, "emit", lambda *args: self.events.append(args))
        mock.start()
        self.addCleanup(mock.stop)

    @patch.object(live.review_gate, "verify_history")
    def test_incremental(self, git):
        for i in range(4):
            self.assertFalse(self.watch.update(page(*CYCLE[:i])))
        end = page(*CYCLE, FINAL, ("U", "next"), *CYCLE)
        end["messages"].reverse()
        self.assertTrue(self.watch.update(end))
        git.assert_called_once()
        self.assertEqual(self.events, [("pass", "review_evidence", 4), ("observed", "final_seen", 5)])
        self.assertEqual(self.watch.finish("next_dispatch"), 0)

    def test_changed_report_stays_failed(self):
        changed = ("L", CYCLE[-1][1].replace("4 passed", "26 passed"))
        self.watch.update(page(*CYCLE[:2], changed, FINAL, FINAL))
        self.assertEqual(self.events[0], ("fail", "missing_report", 4))
        self.assertEqual(self.events[-1], ("review", "duplicate_final", 6))
        self.assertEqual(self.watch.finish("deadline"), 1)
        self.assertNotIn("PRIVATE", repr(self.events))

    def test_ambiguous_route(self):
        self.watch.update(page(("L", "@[[B]] @[[R]] Review.")))
        self.assertEqual(self.events[0], ("review", "ambiguous_recipient", 2))

    def test_changed_history(self):
        self.watch.update(page(*CYCLE[:2]))
        for snapshot in (page(), page(CYCLE[0], ("B", "changed"))):
            with self.assertRaisesRegex(live.audit.Review, "history_changed"):
                self.watch.update(snapshot)

    def test_incomplete(self):
        with self.assertRaisesRegex(live.audit.Review, "incomplete_page"):
            self.watch.update(dict(page(), has_more=True))

    @patch.object(live.time, "sleep")
    @patch.object(live, "read_page", side_effect=[OSError(), page(("U", "next"))])
    def test_retry(self, read, sleep):
        self.assertEqual(live.poll(self.watch, "room", 30), 2)
        self.assertEqual([e[1] for e in self.events],
                         ["read_failed", "no_review", "no_final", "next_dispatch"])

    @patch.object(live.time, "sleep")
    @patch.object(live, "read_page", side_effect=OSError("PRIVATE"))
    def test_read_failure(self, read, sleep):
        with self.assertRaisesRegex(live.audit.Review, "read_failed"):
            live.poll(self.watch, "room", 30)
        self.assertEqual(read.call_count, 3)

    @patch.object(live.time, "monotonic", side_effect=[0, 1, 6, 6])
    @patch.object(live, "read_page", return_value=page())
    def test_deadline(self, read, clock):
        self.assertEqual(live.poll(self.watch, "room", 5), 2)
        self.assertEqual(self.events[-1], ("end", "deadline"))

    @patch.object(live.subprocess, "check_output", return_value=b'{"page":1,"page":2}')
    def test_read_only(self, command):
        with self.assertRaisesRegex(live.audit.Review, "invalid_json"):
            live.read_page("room", 5)
        self.assertEqual(command.call_args.args[0],
                         ["jam", "room", "messages", "room", "--type", "text", "--json"])
