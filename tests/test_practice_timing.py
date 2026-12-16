import json
import sqlite3
import unittest

from scripts.practice_timing import turns


class TimingTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE session(id TEXT, directory TEXT);
            CREATE TABLE message(id TEXT, session_id TEXT, time_created INTEGER, data TEXT);
            CREATE TABLE part(message_id TEXT, session_id TEXT, time_created INTEGER, data TEXT);
            INSERT INTO session VALUES ('old','run'), ('new','run'), ('other','run2');
        """)

    def add(self, session, tick, role="user", **extra):
        data = json.dumps(dict(role=role, **extra))
        self.db.execute("INSERT INTO message VALUES (?,?,?,?)", (str(tick), session, tick, data))

    def test_interleaved_and_rotated(self):
        self.add("old", 10)
        self.add("new", 11)
        self.add("other", 12)
        self.add("old", 13, "assistant", finish="tool-calls", time={"completed": 21})
        self.add("new", 14, "assistant", error={"message": "private"})
        self.add("old", 22, "assistant", finish="stop", time={"completed": 30})
        self.db.executescript("""
            INSERT INTO part VALUES ('13','old',14,'{"type":"text"}'),
                                    ('13','old',19,'{"type":"tool"}'),
                                    ('13','old',15,'{"type":"tool"}');
        """)
        records = turns(self.db, "run")
        first, second = records
        self.assertEqual(first, dict(session=1, start_ms=10, assistant_ms=3,
                                     first_tool_ms=5, elapsed_ms=20, status="finished"))
        self.assertEqual(second["status"], "error")
        self.assertIsNone(second["first_tool_ms"])
        self.assertNotIn("private", json.dumps(records))

    def test_no_inherited_tool_or_finish(self):
        self.add("old", 10)
        self.add("old", 11, "assistant", finish="stop", time={"completed": 12})
        self.add("old", 20)
        self.add("old", 21, "assistant")
        self.add("old", 30)
        records = turns(self.db, "run")
        self.assertEqual([r["status"] for r in records], ["finished", "unfinished", "no_response"])
        self.assertIsNone(records[1]["elapsed_ms"])
        self.assertEqual(turns(self.db, "absent"), [])
