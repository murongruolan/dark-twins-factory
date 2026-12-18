"""Exercise the exact generic assembly example shipped in the mandate."""
import json
from pathlib import Path
import sqlite3
import unittest

from scripts.turn_guard import repeated


def load_relay():
    path = Path(__file__).resolve().parents[1] / "candidates/v18/coordinator.md"
    source = path.read_text(encoding="utf-8").split("```python\n")[1].split("\n```")[0]
    namespace = {}
    exec(compile(source, str(path), "exec"), namespace)
    return namespace["relay"]


relay = load_relay()
TASK = "Preserve &amp; and $(text).\nRepeat\nRepeat"
A, B, C = (x * 40 for x in "abc")


def add(rows, sender, recipient, body):
    i = str(len(rows)).zfill(3)
    rows.append(dict(id=i, inserted_at=i, sender_id=sender,
                     sender_type="User" if sender == "U" else "Agent",
                     content=f"@[[{recipient}]] {body}"))
    return i


def run(rows, head=A):
    return relay(rows[::-1], rows[-1]["id"], "U", "L", "B", "R", head)


class RelayTest(unittest.TestCase):
    def setUp(self):
        self.rows = []
        add(self.rows, "U", "L", TASK)

    def test_repeated_repairs_preserve_original_and_only_current_evidence(self):
        rows = self.rows
        self.assertEqual(run(rows), ("B", "Implement\n" + TASK))
        add(rows, "L", *run(rows))
        for head in (A, B, C):
            report = f"COMMIT: {head}\nChecks\n  line\n  line"
            inbound = add(rows, "B", "L", report)
            target, body = run(rows, head)
            self.assertEqual(target, "R")
            self.assertEqual(body.split("\n", 2)[2], TASK + "\n" + report)
            add(rows, "L", target, body)
            self.assertIsNone(relay(rows, inbound, "U", "L", "B", "R", head))
            reject = "REJECT " + head + "\nReason"
            add(rows, "R", "L", reject)
            self.assertEqual(run(rows, head), ("B", "Implement\n" + TASK + "\n" + reject))
            add(rows, "L", *run(rows, head))

    def test_new_dispatch_resets_source_and_preserves_internal_mentions(self):
        add(self.rows, "U", "L", "Next @someone")
        self.rows[-1]["content"] = "@org/lead Next @someone"
        self.assertEqual(relay(self.rows, "001", "U", "L", "B", "R", A, "org/lead"),
                         ("B", "Implement\nNext @someone"))

    def test_wrong_recipient_double_route_or_duplicate_page_rejected(self):
        for text in ("@[[X]] body", "@[[L]] @[[R]] body", "@[[L]]"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                run([dict(self.rows[0], content=text)])
        with self.assertRaises(ValueError):
            run(self.rows * 2)

    def test_wrong_identity_revision_and_order_rejected(self):
        add(self.rows, "L", *run(self.rows))
        for sender, text in [("R", "COMMIT: " + A), ("B", "COMMIT: " + B),
                             ("B", "COMMIT: " + A[:8]), ("R", "REJECT " + A)]:
            rows = self.rows.copy()
            add(rows, sender, "L", text)
            with self.subTest(text=text), self.assertRaises(ValueError):
                run(rows)
        add(self.rows, "B", "L", "COMMIT: " + A)
        add(self.rows, "L", *run(self.rows))
        add(self.rows, "R", "L", "REJECT " + B)
        with self.assertRaises(ValueError):
            run(self.rows, B)

    def test_guard_distinguishes_identical_inbound_from_separate_turns(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE part(session_id TEXT, data TEXT)")
        for mid, blocked in [("one", False), ("two", False), ("two", True)]:
            payload = {"tool": "jam-runtime_jam_no_reply",
                       "state": {"input": {"message_id": mid}, "status": "completed"}}
            db.execute("INSERT INTO part VALUES ('lead', ?)", (json.dumps(payload),))
            self.assertEqual(repeated(db, "lead"), blocked)
            self.assertFalse(repeated(db, "other"))
