"""F27 单轮练习成绩单测试。"""

import unittest

from scripts.run_scorecard import render_run_scorecard


def make_run(**overrides):
    run = dict(
        status="accepted",
        elapsed_s=3296,
        messages=18,
        reviews=1,
        finals=1,
        tokens=None,
        cache_read=None,
        monitor="ok",
    )
    run.update(overrides)
    return run


class RenderRunScorecardTest(unittest.TestCase):
    def test_practice_sample_blocked(self):
        card = render_run_scorecard(
            dict(
                status="blocked",
                elapsed_s=7110,
                messages=4,
                reviews=0,
                finals=1,
                tokens=11062600,
                cache_read=10682836,
                monitor="interrupted",
            )
        )
        self.assertIn("练习", card)
        self.assertIn("阻塞", card)
        self.assertIn("1 小时 58 分 30 秒", card)
        self.assertIn("4 条", card)
        self.assertIn("未交审", card)
        self.assertIn("11,062,600", card)
        self.assertIn("10,682,836", card)
        self.assertIn("监控中断", card)
        self.assertNotIn("终报异常", card)
        self.assertTrue(card.endswith("\n"))

    def test_accepted_without_usage_stats(self):
        card = render_run_scorecard(make_run())
        self.assertIn("已交付", card)
        self.assertIn("1 次", card)
        self.assertIn("监控正常", card)
        self.assertEqual(card.count("未统计"), 2)

    def test_finals_zero_and_two_are_anomalies(self):
        for finals in (0, 2):
            with self.subTest(finals=finals):
                card = render_run_scorecard(make_run(finals=finals))
                self.assertIn("终报异常", card)
                self.assertIn(f"实际 {finals} 条", card)
                # 状态以传入为准，不因终报异常改判
                self.assertIn("已交付", card)

    def test_zero_usage_is_real_zero(self):
        card = render_run_scorecard(make_run(tokens=0, cache_read=0))
        self.assertNotIn("未统计", card)
        self.assertIn("| 🪙 总 tokens | 0 |", card)
        self.assertIn("| ♻️ 其中缓存读取 | 0 |", card)

    def test_review_status_and_unknown_monitor(self):
        card = render_run_scorecard(
            make_run(status="review", monitor="unknown", tokens=100, cache_read=25)
        )
        self.assertIn("待复核", card)
        self.assertIn("监控状态未知", card)
        self.assertIn("25.0%", card)

    def test_unknown_fields_not_shown(self):
        card = render_run_scorecard(make_run(secret_note="不应出现", room_id="xyz"))
        self.assertNotIn("不应出现", card)
        self.assertNotIn("xyz", card)
        self.assertNotIn("secret_note", card)


if __name__ == "__main__":
    unittest.main()
