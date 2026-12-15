# F12 · 清然｜四阶段总览卡

F08 的单次交付卡已经接入，四个练习阶段也都跑完了。这一轮请你做一张给队长看的总览：四行看完每阶段表现，并能区分「本阶段测试通过」和「实际连续交付到了哪一阶段」。

从 [研发仓 main](https://github.com/murongruolan/dark-twins-factory) 最新版本开工。**只新增 scripts/summary_card.py**，不改 F08、任务板或其他文件。Python 3.12 标准库，一个纯函数，不访问网络、不读写文件、不打印。

```python
def render_summary(stages: list[dict]) -> str:
    ...
```

知远负责读报告、校验输入、集成与测试。你负责中文措辞和 Markdown 排版。输入按阶段顺序恰好四行，stage 为 1 至 4；status 为 accepted、blocked 或 pending；passed、total 是该阶段新增测试数，elapsed_s 是非负整数秒，reason 是已脱敏单行说明。

```python
stages = [
    dict(stage=1, status="accepted", passed=8, total=8, elapsed_s=984, reason=""),
    dict(stage=2, status="accepted", passed=4, total=4, elapsed_s=1181, reason=""),
    dict(stage=3, status="accepted", passed=2, total=2, elapsed_s=657, reason=""),
    dict(stage=4, status="accepted", passed=10, total=10, elapsed_s=474, reason=""),
]
```

- 总览顶部显示从 S1 起连续已交付的阶段数，例如「连续交付 4/4」。每行显示阶段、状态、该阶段测试、耗时。返回字符串以换行结束。
- 只按 status 判断，不从通过率推断。遇到第一个 blocked 或 pending 就停止累计；后续阶段仍按原始状态展示。第一个阻塞的原因单独写出来，无原因显示「待核查」。pending 显示「待运行」，不把 0/0 写成通过。
- 第二张预览：只把样例中的 S2 改成 blocked，reason 改成「缺少最终报告」，其余保持不变。即使 S2 有 4/4 且后面通过，顶部也只能显示「连续交付 1/4」。

直接推研发仓 main，建议标题 `[清然][F12] 四阶段总览卡`。请队长转达提交哈希、两张预览和实测情况。无需额外提交测试文件或安装依赖。
