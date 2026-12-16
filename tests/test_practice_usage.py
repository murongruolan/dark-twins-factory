from contextlib import closing, redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.practice_usage import main, open_db, totals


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

    def enable_time(self):
        self.db.execute("ALTER TABLE message ADD COLUMN time_created INTEGER")

    def at(self, tick, session="new", **fields):
        data = json.dumps(dict(self.data, **fields))
        self.db.execute("INSERT INTO message VALUES (?,?,?)", (session, data, tick))

    def test_adjacent_windows_by_start_across_rotation(self):
        self.enable_time()
        self.at(0, "old", time={"completed": 15})
        self.at(10, "old", finish="tool-calls")
        self.at(11, role="user", tokens=None)
        self.at(11, "other", finish=None)
        self.at(19, time={"completed": 21})
        self.at(20, tokens=dict(self.data["tokens"], input=9, total=37))
        self.assertEqual(totals(self.db, "run", since_ms=0, until_ms=10)["total"], 30)
        self.assertEqual(totals(self.db, "run", since_ms=10, until_ms=20), dict(
            sessions=2, messages=2, total=60, input=4, output=6, reasoning=10,
            cache_read=40, cache_write=0))
        self.assertEqual(totals(self.db, "run", since_ms=20, until_ms=2**63 - 1)["total"], 37)
        self.assertEqual(totals(self.db, "run")["total"], 127)
        with self.assertRaises(ValueError):
            totals(self.db, "run", since_ms=1, until_ms=10)
        for directory in ("run%", "run' OR 1=1 --"):
            with self.subTest(directory=directory), self.assertRaises(ValueError):
                totals(self.db, directory, since_ms=0, until_ms=20)

    def test_malformed_json_outside_scope_is_isolated(self):
        self.enable_time()
        self.at(10)
        self.db.executemany("INSERT INTO message VALUES (?, 'malformed', ?)",
                            [("other", 10), ("new", 11)])
        self.assertEqual(totals(self.db, "run", since_ms=10, until_ms=11)["total"], 30)
        with self.assertRaises(sqlite3.Error):
            totals(self.db, "run", since_ms=10, until_ms=12)

    def test_invalid_windows(self):
        self.enable_time()
        self.at(1)
        for lo, hi in ((None, 2), (0, None), (0, 0), (2, 1), (-1, 2),
                       (False, 2), (0, True), (1.0, 2), (0, "2"), (1, 2**63)):
            with self.subTest(lo=lo, hi=hi), self.assertRaises(ValueError):
                totals(self.db, "run", since_ms=lo, until_ms=hi)

    def test_interrupted_or_unfinished_only_invalidates_its_window(self):
        self.enable_time()
        self.at(9, finish=None)
        self.at(10)
        self.at(11, error={"name": "MessageAbortedError"})
        self.at(12, finish="aborted")
        self.at(13, finish="")
        self.assertEqual(totals(self.db, "run", since_ms=10, until_ms=11)["messages"], 1)
        for lo, hi in ((9, 11), (10, 12), (12, 13), (13, 14), (None, None)):
            with self.subTest(lo=lo, hi=hi), self.assertRaises(ValueError):
                totals(self.db, "run", since_ms=lo, until_ms=hi)

    def test_bad_rows_cannot_cancel_or_hide_behind_a_good_row(self):
        self.enable_time()
        tokens = self.data["tokens"]
        self.at(0, tokens=dict(tokens, total=31))
        self.at(1, tokens=dict(tokens, total=29))
        with self.assertRaises(ValueError):
            totals(self.db, "run", since_ms=0, until_ms=2)
        for bad in (None, dict(tokens, total=None), dict(tokens, cache={"read": 20}),
                    dict(tokens, input=-1, total=27), dict(tokens, input=True, total=29),
                    dict(tokens, output="3"), dict(tokens, total=30.0)):
            with self.subTest(bad=bad):
                self.db.execute("DELETE FROM message")
                self.at(0, "old")
                self.at(1, tokens=bad)
                with self.assertRaises(ValueError):
                    totals(self.db, "run", since_ms=0, until_ms=2)
                with self.assertRaises(ValueError):
                    totals(self.db, "run")

    def cli(self, *args):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                status = main(list(args))
            except SystemExit as exc:
                status = exc.code
        return status, out.getvalue(), err.getvalue()

    @patch("scripts.practice_usage.subprocess.check_output")
    def test_cli_read_only_legacy_window_and_errors(self, db_path):
        self.enable_time()
        self.at(0)
        self.at(1)
        with TemporaryDirectory() as root:
            directory = Path(root).resolve() / "private-path"
            directory.mkdir()
            self.db.execute("UPDATE session SET directory=?", (str(directory),))
            self.db.commit()
            db_path.return_value = str(directory / "usage.db")
            with closing(sqlite3.connect(db_path.return_value)) as target:
                self.db.backup(target)
            with closing(open_db()) as db, self.assertRaises(sqlite3.OperationalError):
                db.execute("DELETE FROM message")
            for flags, total in (([], 60), (["--since-ms", "1", "--until-ms", "2"], 30)):
                status, out, err = self.cli(str(directory), *flags)
                self.assertEqual((status, err), (0, ""))
                self.assertEqual(json.loads(out)["total"], total)
            self.assertEqual(db_path.call_args.kwargs["stderr"], subprocess.DEVNULL)
            db_path.side_effect = OSError("private-key")
            for path in (directory, directory / "absent"):
                status, out, err = self.cli(str(path))
                self.assertNotEqual(status, 0)
                self.assertEqual(out, "")
                self.assertNotIn("private", err)
                self.assertNotIn("Traceback", err)

    @patch("scripts.practice_usage.open_db")
    def test_cli_rejects_invalid_arguments_before_reading(self, connect):
        for flags in (["--since-ms", "0"], ["--until-ms", "1"],
                      ["--since-ms", "1", "--until-ms", "1"],
                      ["--since-ms", "-1", "--until-ms", "9"],
                      ["--since-ms", "0", "--until-ms", str(2**63)],
                      ["--since-ms", "private-key", "--until-ms", "3"], ["--private"]):
            with self.subTest(flags=flags):
                status, out, err = self.cli(".", *flags)
                self.assertNotEqual(status, 0)
                self.assertEqual(out, "")
                self.assertNotIn("private", err)
                self.assertNotIn("Traceback", err)
        connect.assert_not_called()
