import unittest

from scripts.delivery_summary import summarize
from scripts.summary_card import render_summary


class SummaryTest(unittest.TestCase):
    def setUp(self):
        self.page = {"has_more": False, "messages": []}
        self.entries = []
        for n, count in enumerate((8, 4, 2, 10), 1):
            sha = str(n) * 40
            stage = str(n)
            report = dict(revision=sha, claimed_stage=stage, mode="isolated", state="completed",
                          stages={stage: "pass"}, checks={stage: dict(passed=count, collected=count)})
            self.entries.append((n, stage, report))
            for minute, seat, body in [(0, "owner", "build"), (1, "review", "ACCEPT " + sha),
                                       (2, "lead", "FINAL ACCEPTED " + sha), (3, "review", "ok")]:
                self.page["messages"].insert(0, dict(
                    id=stage if not minute else f"{stage}-{minute}", sender_id=seat,
                    sender_type="User" if not minute else "Agent", content=body,
                    inserted_at=f"2026-12-16T0{n}:0{minute}:00Z"))

    def card(self):
        return render_summary(summarize(self.page, "lead", "review", self.entries))

    def test_all_accepted(self):
        card = self.card()
        self.assertIn("连续交付 4/4", card)
        self.assertEqual(card.count("2 分 0 秒"), 4)
        self.assertIn("测试 10/10", card)
        self.assertNotIn("阻塞", card)
        self.assertTrue(card.endswith("\n"))

    def test_green_without_final_breaks_chain(self):
        self.page["messages"] = [m for m in self.page["messages"] if m["id"] != "2-2"]
        card = self.card()
        self.assertIn("连续交付 1/4", card)
        self.assertIn("协调席未发最终报告", card)
        self.assertIn("测试 4/4", card)
        self.assertIn("S3、S4", card)

    def test_pending_breaks_chain(self):
        self.entries.pop(1)
        card = self.card()
        self.assertIn("连续交付 1/4", card)
        self.assertIn("待运行", card)
        self.assertNotIn("0/0", card)

    def test_blocked_without_reason(self):
        rows = summarize(self.page, "lead", "review", self.entries)
        rows[0].update(status="blocked")
        card = render_summary(rows)
        self.assertIn("连续交付 0/4", card)
        self.assertIn("待核查", card)

    def test_duplicate_stage(self):
        self.entries.append(self.entries[0])
        self.assertRaises(ValueError, self.card)

    def test_wrong_revision(self):
        self.entries[0][2]["revision"] = "f" * 40
        self.assertIn("连续交付 0/4", self.card())

    def test_invalid_counts(self):
        self.entries[0][2]["checks"]["1"]["passed"] = 9
        self.assertRaises(ValueError, self.card)
