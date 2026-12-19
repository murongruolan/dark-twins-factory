"""单轮练习运行成绩单（F27）。

把知远整理的公开摘要渲染成一张能直接放进演示稿的 Markdown
成绩单：运行效率、审查次数、资源消耗和异常情况一目了然。
纯展示：不打印、不读写文件、不访问网络、无依赖。状态以传入的
status 为准，不从消息、审查或终报数量反推结果；不推算金额
或比赛得分，只展示约定字段。
"""

_STATUS_LABEL = {
    "accepted": "✅ 已交付",
    "blocked": "⛔ 阻塞",
    "review": "🕐 待复核",
}

_MONITOR_LABEL = {
    "ok": "✅ 监控正常",
    "interrupted": "⚠️ 监控中断（不等于运行已停止）",
    "unknown": "❔ 监控状态未知",
}


def _elapsed(elapsed_s) -> str:
    if elapsed_s is None:
        return "未统计"
    hours, rest = divmod(elapsed_s, 3600)
    minutes, seconds = divmod(rest, 60)
    if hours:
        return f"{hours} 小时 {minutes} 分 {seconds} 秒"
    if minutes:
        return f"{minutes} 分 {seconds} 秒"
    return f"{seconds} 秒"


def _count(value, unit: str) -> str:
    return "未统计" if value is None else f"{value} {unit}"


def _tokens(value) -> str:
    return "未统计" if value is None else f"{value:,}"


def render_run_scorecard(run: dict) -> str:
    """渲染单轮练习成绩单，返回以换行结束的 Markdown 字符串。

    run 是公开摘要 dict，约定字段：status（accepted、blocked 或
    review）、elapsed_s、messages、reviews、finals、tokens、
    cache_read（总 tokens 中包含的缓存读取，不是两数相加）、
    monitor（ok、interrupted 或 unknown）。任一计数为 None 时
    该项显示「未统计」，0 是真零。输入由调用方校验，未知字段
    不展示。
    """
    status = _STATUS_LABEL[run["status"]]
    reviews = run.get("reviews")
    finals = run.get("finals")
    tokens = run.get("tokens")
    cache_read = run.get("cache_read")

    if reviews is None:
        reviews_text = "未统计"
    elif reviews == 0:
        reviews_text = "未交审"
    else:
        reviews_text = f"{reviews} 次"

    finals_text = _count(finals, "条")
    if finals is not None and finals != 1:
        finals_text += " ⚠️"

    cache_text = _tokens(cache_read)
    if (
        tokens
        and cache_read is not None
        and cache_read <= tokens
    ):
        cache_text += f"（占 {cache_read / tokens:.1%}）"

    lines = [
        f"## 🏭 工厂运行成绩单（练习）· {status}",
        "",
        "| 指标 | 结果 |",
        "|---|---|",
        f"| ⏱ 耗时 | {_elapsed(run.get('elapsed_s'))} |",
        f"| 💬 房间消息 | {_count(run.get('messages'), '条')} |",
        f"| 🔍 交审 | {reviews_text} |",
        f"| 🏁 终报 | {finals_text} |",
        f"| 🪙 总 tokens | {_tokens(tokens)} |",
        f"| ♻️ 其中缓存读取 | {cache_text} |",
        f"| 📡 监控 | {_MONITOR_LABEL[run['monitor']]} |",
    ]

    if finals is not None and finals != 1:
        lines += [
            "",
            f"> ⚠️ **终报异常**：应为 1 条，实际 {finals} 条，请核查投递。",
        ]

    return "\n".join(lines) + "\n"
