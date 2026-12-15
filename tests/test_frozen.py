import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.check_frozen import check


class FrozenTest(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@factory.invalid",
             "-c", "commit.gpgsign=false", *args], cwd=self.repo, text=True).strip()

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "test")
        return self.git("rev-parse", "HEAD")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.git("init", "-q")
        self.old = self.repo / "stage-1" / "RUN.md"
        self.old.parent.mkdir()
        self.old.write_text("original")
        self.base = self.commit()
        new = self.repo / "stage-2"
        new.mkdir()
        for name in ("RUN.md", "Dockerfile"):
            (new / name).write_text("new")
        self.head = self.commit()

    def test_forward(self):
        self.assertEqual(check(self.repo, self.base, 2), self.head)

    def test_edit_then_revert(self):
        self.old.write_text("changed")
        self.commit()
        self.old.write_text("original")
        self.commit()
        with self.assertRaisesRegex(ValueError, "out-of-scope"):
            check(self.repo, self.base, 2)

    def test_dirty(self):
        (self.repo / "loose").write_text("untracked")
        self.assertRaises(ValueError, check, self.repo, self.base, 2)

    def test_existing_destination(self):
        self.assertRaises(ValueError, check, self.repo, self.head, 2)
