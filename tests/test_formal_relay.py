import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scripts import formal_relay as relay


class Formal(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.repo = root / "repo"
        self.repo.mkdir()
        self.args = SimpleNamespace(repo=self.repo, checks=root, kit=root, kit_revision="a"*40,
                                    room="test", ids=["l", "b", "r"], human="h", tag="tag",
                                    peers=["lead", "builder", "reviewer"])
        relay.git(self.repo, "init", "-q", "-b", "main")
        relay.git(self.repo, "config", "user.name", "Test")
        relay.git(self.repo, "config", "user.email", "test@example.invalid")

    def commit(self, n, text):
        path = self.repo / f"stage-{n}"
        path.mkdir(exist_ok=True)
        for filename in ("Dockerfile", "RUN.md"):
            (path / filename).write_text(text)
        relay.git(self.repo, "add", ".")
        relay.git(self.repo, "commit", "-qm", "test")
        return relay.git(self.repo, "rev-parse", "HEAD").strip()

    def stage(self, repair=False, *, n=1, base=None, checkpoints=False):
        seq = [("h", "l", "task")]
        handoff = "Implement\ntask"
        parent = base
        for decision in (["REJECT ", "ACCEPT "] if repair else ["ACCEPT "]):
            if checkpoints:
                parent = self.commit(n, "checkpoint " + decision)
            head = self.commit(n, decision)
            report = "COMMIT: " + head + ("\nPARENT: " + parent if parent else "") + "\nChecks: ok"
            seq.extend([("l", "b", handoff), ("b", "l", report),
                        ("l", "r", "Review " + head + "\nVerify\ntask\n" + report),
                        ("r", "l", decision + head)])
            handoff = "Implement\ntask\n" + decision + head
            parent = head
        seq.append(("l", "h", "FINAL ACCEPTED " + head))
        msgs = [dict(id=str(i), chat_id="test", sender_id=s, sender_type="User" if s=="h" else "Agent",
                     content=f"@[[{to}]] {body}", inserted_at=f"2026-01-01T00:{i:02d}:00Z")
                for i, (s, to, body) in enumerate(seq)]
        for role, offset in (("impl", -5), ("review", -3)):
            d = self.args.checks / f"s{n}-{role}-a"
            d.mkdir()
            result = dict(revision=head, state="completed", mode="isolated", track="exposure",
                          claimed_stage=str(n), highest_contiguous=n,
                          stages={str(i): "pass" for i in range(1, n+1)},
                          started_at=msgs[offset]["inserted_at"], finished_at=msgs[offset+1]["inserted_at"])
            (d / "report.json").write_text(json.dumps(result))
        return msgs, head

    def test_root_and_next_stage(self):
        stage, head = self.stage()
        self.assertEqual(relay.verify(self.args, stage, "task", None, 1), head)
        second = self.commit(2, "two")
        self.assertEqual(relay.revisions(self.repo, head, 2), [second])

    def test_repair_and_evidence(self):
        stage, head = self.stage(True)
        self.assertEqual(relay.verify(self.args, stage, "task", None, 1), head)
        for msg in stage:
            msg["content"] += "!"
            with self.assertRaises(ValueError):
                relay.verify(self.args, stage, "task", None, 1)
            msg["content"] = msg["content"][:-1]
        (self.args.checks / "s1-review-a" / "report.json").unlink()
        with self.assertRaises(ValueError):
            relay.verify(self.args, stage, "task", None, 1)

    def test_checkpoints_before_review_and_repair(self):
        stage, head = self.stage(True, checkpoints=True)
        self.assertEqual(len(relay.revisions(self.repo, None, 1)), 4)
        self.assertEqual(relay.verify(self.args, stage, "task", None, 1), head)
        second, target = self.stage(n=2, base=head, checkpoints=True)
        self.assertEqual(relay.verify(self.args, second, "task", head, 2), target)
        parent = relay.git(self.repo, "rev-parse", "HEAD^").strip()
        for msg in second[2:4]:
            msg["content"] = msg["content"].replace(parent, head)
        with self.assertRaisesRegex(ValueError, "wrong parent"):
            relay.verify(self.args, second, "task", head, 2)

    def test_review_must_reach_tip(self):
        stage, _ = self.stage(checkpoints=True)
        self.commit(1, "unreported")
        with self.assertRaises(ValueError):
            relay.verify(self.args, stage, "task", None, 1)

    def test_snapshot_must_advance_on_real_chain(self):
        stage, head = self.stage(True, checkpoints=True)
        first, rejected, _, _ = relay.revisions(self.repo, None, 1)
        original = stage[6]["content"]
        for candidate in (first, rejected, "a"*40, head[:7]):
            stage[6]["content"] = original.replace(head, candidate)
            with self.assertRaisesRegex(ValueError, "non-advancing"):
                relay.verify(self.args, stage, "task", None, 1)

    def test_root_cannot_claim_parent_or_duplicate_header(self):
        stage, head = self.stage()
        for header in ("PARENT: ", "COMMIT: "):
            forged = [dict(msg) for msg in stage]
            for msg in forged[2:4]:
                msg["content"] += "\n" + header + head
            with self.assertRaisesRegex(ValueError, "unexpected revision header"):
                relay.verify(self.args, forged, "task", None, 1)

    def test_checkpoint_cannot_replace_review_evidence(self):
        stage, head = self.stage(checkpoints=True)
        first, _ = relay.revisions(self.repo, None, 1)
        path = self.args.checks / "s1-review-a" / "report.json"
        path.write_text(path.read_text().replace(head, first))
        with self.assertRaisesRegex(ValueError, "missing independent evidence"):
            relay.verify(self.args, stage, "task", None, 1)

    def test_reverted_edit_still_rejected(self):
        first = self.commit(1, "one")
        self.commit(1, "tamper")
        self.commit(1, "one")
        self.commit(2, "two")
        with self.assertRaises(ValueError):
            relay.revisions(self.repo, first, 2)

    def test_only_open_current_and_earlier(self):
        with patch.object(relay, "git", return_value="spec") as git:
            relay.assignment(self.args, 2, "base")
            self.assertEqual([c.args[-1].split("/")[-1] for c in git.call_args_list],
                             ["stage-1.md", "stage-2.md"])

    def test_pages(self):
        stage, _ = self.stage()
        pages = [json.dumps(dict(messages=stage[3:], has_more=True, next_cursor="x")),
                 json.dumps(dict(messages=stage[:3], has_more=False))]
        with patch.object(relay.turn_guard, "jam", side_effect=pages):
            self.assertEqual([m["id"] for m in relay.history("test")], list("012345"))
        with patch.object(relay.turn_guard, "jam", side_effect=[pages[0], pages[0]]):
            with self.assertRaises(ValueError):
                relay.history("test")

    def test_second_run_scope_and_budget(self):
        with patch.object(relay.time, "time", return_value=1000), \
                patch.object(relay, "git", return_value="spec"):
            self.assertNotIn("world_", relay.assignment(self.args, 1, None))
            self.args.second_until = 1000 + 300 * 60
            self.assertEqual(relay.budget(self.args, 1), 65)
            self.args.second_until = 1000 + 42 * 60
            task = relay.assignment(self.args, 2, "base")
            self.assertIn("37 minutes", task)
            self.assertIn("world_2.py", task)
            self.assertNotIn("world_3", task)
            self.args.second_until = 1000 + 29 * 60
            with self.assertRaises(ValueError):
                relay.run(self.args)

    def test_extended_budget_and_scope(self):
        with patch.object(relay.time, "time", return_value=1000), \
                patch.object(relay, "git", return_value="spec") as git:
            self.args.extended_until = 1000 + 960 * 60
            caps = [relay.budget(self.args, i) for i in range(1, 5)]
            self.assertEqual(caps, [180, 225, 240, 255])
            self.assertLess(sum(caps) + 4 * 5, 960)
            task = relay.assignment(self.args, 1, None)
            self.assertIn("180 minutes", task)
            self.assertIn("world_1.py", task)
            self.assertIn("individual request latency", task)
            self.assertNotIn("world_2", task)
            self.assertEqual(git.call_count, 1)
            self.assertTrue(git.call_args.args[-1].endswith("/stage-1.md"))

    def test_extended_cutoff_includes_handoff_and_refuses_late_dispatch(self):
        with patch.object(relay.time, "time", return_value=1000), \
                patch.object(relay, "dispatch") as dispatch:
            self.args.extended_until = 1000 + 30 * 60
            self.assertEqual(relay.budget(self.args, 4), 25)
            self.args.extended_until -= 1
            with self.assertRaisesRegex(ValueError, "insufficient time"):
                relay.run(self.args)
            dispatch.assert_not_called()

    def test_read_timeout_restarts_snapshot_only(self):
        page = json.dumps(dict(messages=[], has_more=False))
        with patch.object(relay.time, "sleep"), patch.object(
                relay.turn_guard, "jam", side_effect=[subprocess.TimeoutExpired("jam", 1), page]) as cli:
            self.assertEqual(relay.history("test"), [])
            self.assertEqual([c.args[:2] for c in cli.call_args_list], [("room", "messages")]*2)

    def test_uncertain_send_not_retried(self):
        with patch.object(relay, "ready"), patch.object(relay, "assignment", return_value="test"), \
                patch.object(relay.turn_guard, "jam", side_effect=subprocess.TimeoutExpired("jam", 1)) as send:
            relay.dispatch(self.args, [], None, 1)
            with self.assertRaises(FileExistsError):
                relay.dispatch(self.args, [], None, 1)
            send.assert_called_once()

    def test_blocked_no_further_dispatch(self):
        msgs = [dict(sender_type="User", sender_id="h", content="@[[l]] task", inserted_at="now"),
                dict(sender_type="Agent", sender_id="l", content="@[[h]] FINAL BLOCKED")]
        with patch.object(relay, "dispatch", return_value="task") as dispatch, \
                patch.object(relay, "history", return_value=msgs), patch.object(relay.time, "sleep"):
            relay.run(self.args)
            dispatch.assert_called_once()
