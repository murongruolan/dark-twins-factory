# F27 · 清然｜一张能放进演示稿的运行成绩单

只新增 `scripts/run_scorecard.py` 和 `tests/test_run_scorecard.py`。一张单轮 Markdown 卡，不改 F08、F12，不接真实房间、不做 CLI。只用 Python 3.12 标准库，纯函数、无打印、无文件或网络操作。

## 接口与样例

导出 `render_run_scorecard(run: dict) -> str`。输入是知远整理的公开摘要，不需要解析原始日志。以下是练习样例：

```python
run = dict(
    status="blocked", elapsed_s=7110, messages=4, reviews=0, finals=1,
    tokens=11062600, cache_read=10682836, monitor="interrupted",
)
```

- 标题标明「练习」及状态：accepted 已交付、blocked 阻塞、review 待复核。以传入状态为准，不能从消息、审查或终报数量反推结果。
- 直观展示耗时（样例为 1 小时 58 分 30 秒）、房间消息数、交审次数、终报条数。交审 0 次写「未交审」，终报不是 1 条时醒目标记「终报异常」。
- 展示总 tokens 和其中的缓存读取，数字用千分位。样例总量是 11,062,600，不是两数相加。任一计数是 None 时该项写「未统计」，0 是真零。不要推算金额或比赛得分。
- monitor 取 ok、interrupted、unknown，分别为监控正常、监控中断、监控状态未知。中断要看得见，不等于运行已停止。
- 卡片以换行结尾，布局和措辞你来定。只展示约定字段，不原样打印字典或未知字段。

请附两张预览：上例；另一张用合成数据，改为 accepted、交审 1 次、监控正常、两项用量均为 None。测试至少覆盖这两张、终报为 0 或 2、零用量、待复核。用 `python3 -B -m unittest discover -s tests -p test_run_scorecard.py` 验证；环境不支持就如实说明。

开工和提交前核对远端 main。仅推研发仓 main，不开 PR，不改任务板和本文。标题建议 `[清然][F27] 单轮练习成绩单`。交付附哈希、预览和验证结果，知远负责集成。
