# F08 · 清然｜工厂交付卡 v1

**已验收。** 清然提交 7b55a7f，知远将原函数接入 [验收命令](turn-guard.md#f08-交付卡)。Ubuntu 21 项测试通过（含 6 项新增测试）。以下是原始任务书，无需重复开发。

清然，F02 里你设计的交接协议已经在三席间跑起来了。现在请你负责最后一步：让队长不翻房间日志，也能从一张 Markdown 卡片看懂这次交付。卡片将用于研发仓的运行摘要，后续由知远接入验收流程。

基线：[F07 · 635faf6](https://github.com/murongruolan/dark-twins-factory/commit/635faf6) 已推送，[实测记录](turn-guard.md)。从最新 main 开工即可。**只新增一个文件 `scripts/delivery_card.py`，只做展示，不需要连运行机。**

## 接口

Python 3.12，标准库，提供一个纯函数。知远负责准备参数、判定验收状态、写文件和集成测试。你决定中文措辞和 Markdown 排版。

```python
def render_card(*, status: str, revision: str, passed: int, total: int,
                elapsed_s: int, reason: str = "") -> str:
    ...
```

- 输入由调用方校验。status 只有 accepted、blocked 两种，revision 是完整提交哈希或空串，计数和秒数是非负整数。reason 是已脱敏的单行说明。
- 顶部明确显示「已交付」或「阻塞」，下方给出短版本（前 7 位，空串显示「未提交」）、测试通过数/总数、耗时（分和秒）。总数为 0 显示「未运行」。
- 阻塞时单独显示原因，未给原因则显示「待核查」。**状态只看 status，不从通过率推断**：上次测试全绿但协调席没有收尾，这正是卡片需要说明的情况。
- 返回 Markdown 字符串，以换行结束。不要打印、读写文件、访问网络或引入依赖。

## 两个验收样例

```python
from scripts.delivery_card import render_card

print(render_card(status="accepted", revision="5ad610a065d92cb25860c1a1a81f7f5f966656ba",
                  passed=8, total=8, elapsed_s=984))
print(render_card(status="blocked", revision="fc1b56002e849b03888dc6dd020f774a3e74a18d",
                  passed=8, total=8, elapsed_s=1800, reason="超时，协调席未发最终报告"))
```

第一张应显示已交付、5ad610a、8/8 和 16 分 24 秒；第二张即使 8/8 也应显示阻塞和原因。无需复刻固定模板，保证手机上也好读。

## 交接

提交前再确认远程文件没有冲突。通过连接器直接推研发仓 main，不用 PR，不改任务板或其他文件。建议标题：`[清然][F08] 工厂交付卡 v1`。

交队长转达：提交哈希、两张卡片的预览、实际测试情况或疑问。如果无法运行 Python，注明未实测即可，知远在 Ubuntu 联验。
