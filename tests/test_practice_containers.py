import json
import unittest
from unittest.mock import patch
from uuid import uuid4

from scripts import practice_containers as guard


class PracticeContainersTest(unittest.TestCase):
    def setUp(self):
        self.run = uuid4()
        self.ids = [c * 64 for c in "abc"]
        self.rows = [
            " ".join(map(json.dumps, [cid, f"2026-01-01T00:00:0{i}Z", str(self.run)]))
            for i, cid in enumerate(self.ids)
        ]

    @patch.object(guard, "docker")
    def test_pair_untouched(self, docker):
        docker.return_value = "\n".join(self.ids[:2])
        guard.reconcile(self.run)
        docker.assert_called_once_with("ps", "--no-trunc", "--quiet", "--filter",
                                       f"label={guard.LABEL}={self.run}")

    @patch.object(guard, "docker")
    def test_newest_only(self, docker):
        docker.side_effect = ["\n".join(reversed(self.ids)), "\n".join(self.rows), ""]
        guard.reconcile(self.run)
        docker.assert_called_with("stop", "--timeout", "3", self.ids[2])
        self.assertEqual(docker.call_count, 3)

    @patch.object(guard, "docker")
    def test_close(self, docker):
        docker.side_effect = [self.ids[0], self.rows[0], ""]
        guard.reconcile(self.run, closing=True)
        docker.assert_called_with("stop", "--timeout", "3", self.ids[0])

    def test_no_stop_if_mismatched_or_missing(self):
        for rows in (self.rows[:2], self.rows[:2] + [self.rows[0]],
                     [r.replace(str(self.run), str(uuid4())) for r in self.rows]):
            with patch.object(guard, "docker", side_effect=["\n".join(self.ids),
                                                          "\n".join(rows)]):
                with self.assertRaises(ValueError):
                    guard.reconcile(self.run)

    @patch.object(guard, "docker", return_value="test-name")
    def test_no_name_or_partial_id(self, docker):
        with self.assertRaises(ValueError):
            guard.reconcile(self.run, closing=True)
        self.assertEqual(docker.call_count, 1)

    @patch.object(guard.time, "sleep")
    @patch.object(guard.time, "monotonic", side_effect=[0, 0, 1, 4])
    @patch.object(guard, "reconcile", side_effect=[OSError(), None])
    def test_transient_inventory_error(self, reconcile, clock, sleep):
        self.assertEqual(guard.watch(self.run, 4), 0)
        reconcile.assert_called_with(self.run, closing=True)

    @patch.object(guard.time, "sleep")
    @patch.object(guard.time, "monotonic", side_effect=[0, 4, 7, 10])
    @patch.object(guard, "reconcile", side_effect=OSError("offline"))
    def test_cleanup_cannot_retry_forever(self, reconcile, clock, sleep):
        self.assertEqual(guard.watch(self.run, 4), 1)
        self.assertEqual(reconcile.call_count, 3)
