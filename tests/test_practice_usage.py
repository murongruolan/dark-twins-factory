import json
import sqlite3
import unittest

from scripts.practice_usage import totals


class PracticeUsageTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE session(id TEXT, directory TEXT);
            INSERT INTO session VALUES ('old','run'), ('new','run'), ('other','run2');
            CREATE TABLE message(session_id TEXT, data TEXT);
        """)
        self.data = dict(role="assistant", finish="stop", tokens=dict(
            total=30, input=2, output=3, reasoning=5, cache=dict(read=20, write=0)))

    def add(self, session, data):
        self.db.execute("INSERT INTO message VALUES (?,?)", (session, json.dumps(data)))

    def test_rotation_and_scope(self):
        for session in ("old", "new", "other"):
            self.add(session, self.data)
        self.add("new", dict(role="user"))
        self.assertEqual(totals(self.db, "run"), dict(
            sessions=2, messages=2, total=60, input=4, output=6, reasoning=10,
            cache_read=40, cache_write=0))

    def test_refuse_empty_unfinished_or_inconsistent(self):
        with self.assertRaises(ValueError):
            totals(self.db, "run")
        self.add("new", dict(self.data, finish=None))
        with self.assertRaises(ValueError):
            totals(self.db, "run")
        self.data["tokens"]["total"] += 1
        self.add("other", self.data)
        with self.assertRaises(ValueError):
            totals(self.db, "run2")
