"""工厂交付卡 v1（F08）。

把一次运行的验收结论渲染成一张 Markdown 卡片，让队长不翻房间日志
也能看懂这次交付。纯展示：不打印、不读写文件、不访问网络、无依赖。
验收状态由调用方判定，本模块不从测试通过率推断状态。
"""


def render_card(
    *,
    status: str,
    revision: str,
    passed: int,
    total: int,
    elapsed_s: int,
    reason: str = "",
) -> str:
    """渲染交付卡，返回以换行结束的 Markdown 字符串。

    status 只有 "accepted"、"blocked" 两种；revision 是完整提交哈希
    或空串；passed、total、elapsed_s 是非负整数；reason 是已脱敏的
    单行说明。输入由调用方校验。
    """
    accepted = status == "accepted"
    title = "✅ 已交付" if accepted else "⛔ 阻塞"
    version = f"`{revision[:7]}`" if revision else "未提交"
    tests = f"{passed}/{total} 通过" if total else "未运行"
    elapsed = f"{elapsed_s // 60} 分 {elapsed_s % 60} 秒"

    lines = [f"## {title}", ""]
    if not accepted:
        lines.append(f"- **原因**：{reason.strip() or '待核查'}")
    lines.append(f"- **版本**：{version}")
    lines.append(f"- **测试**：{tests}")
    if not accepted and total and passed == total:
        lines.append("- **说明**：测试虽全绿，状态仍以协调席结论为准")
    lines.append(f"- **耗时**：{elapsed}")
    return "\n".join(lines) + "\n"
