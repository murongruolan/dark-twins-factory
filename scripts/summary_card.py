"""四阶段总览卡（F12）。

把四个阶段的验收结果渲染成一张 Markdown 总览，让队长四行看完
每阶段表现，并区分「本阶段测试通过」与「实际连续交付到了哪一
阶段」。纯展示：不打印、不读写文件、不访问网络、无依赖。
状态只看调用方给的 status，不从测试通过率推断。
"""

_STATUS_LABEL = {
    "accepted": "✅ 已交付",
    "blocked": "⛔ 阻塞",
    "pending": "⏳ 待运行",
}


def _elapsed(elapsed_s: int) -> str:
    return f"{elapsed_s // 60} 分 {elapsed_s % 60} 秒"


def render_summary(stages: list[dict]) -> str:
    """渲染四阶段总览，返回以换行结束的 Markdown 字符串。

    stages 按阶段顺序恰好四行，每行含 stage（1 至 4）、status
    （accepted、blocked 或 pending）、passed、total（该阶段新增
    测试数）、elapsed_s（非负整数秒）、reason（已脱敏单行说明）。
    输入由调用方校验。连续交付从 S1 起累计，遇到第一个 blocked
    或 pending 即停止；后续阶段仍按原始状态展示。
    """
    continuous = 0
    for row in stages:
        if row["status"] != "accepted":
            break
        continuous += 1

    lines = [f"## 四阶段总览 · 连续交付 {continuous}/4", ""]

    first_blocked = next(
        (row for row in stages if row["status"] == "blocked"), None
    )
    if first_blocked is not None:
        reason = str(first_blocked.get("reason", "")).strip() or "待核查"
        lines.append(f"> **S{first_blocked['stage']} 阻塞原因**：{reason}")
        lines.append("")

    for row in stages:
        tests = f"{row['passed']}/{row['total']}" if row["total"] else "未运行"
        lines.append(
            f"- **S{row['stage']}** {_STATUS_LABEL[row['status']]}"
            f" · 测试 {tests} · 耗时 {_elapsed(row['elapsed_s'])}"
        )

    later_accepted = [
        f"S{row['stage']}"
        for row in stages[continuous + 1 :]
        if row["status"] == "accepted"
    ]
    if continuous < 4 and later_accepted:
        lines.append("")
        lines.append(
            f"注：{'、'.join(later_accepted)} 虽已交付，"
            "因前序阶段未连续通过，不计入连续交付。"
        )

    return "\n".join(lines) + "\n"
