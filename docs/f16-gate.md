# F16-G · 大肥鱼｜离线交审前证据校验

## G-R1 集成验收 · 2026-12-16

Ubuntu Python 3.12.3，原始 CLI 文本页与对应练习仓。9e32b61 专项 16/16、全套 106/106，R5、R6 判定准确。R4 的真实 HEAD 复述行比首轮脱敏样例多了工作区状态说明，且交审说明同时要求确认 clean HEAD、报告已验证的完整 HEAD commit ID，仍被误拦。

知远补齐这两处语境及回归：复述须匹配报告首行的完整 SHA，状态说明仍须原样转交；标题中的核验说明须由同一行前面的完整匹配 SHA 锚定。不能单用 HEAD 指定目标。未改 F11、历史记录或 Git 校验。集成后专项 18/18，全套 108/108。房间行号为时间升序、从 1 开始。

| 交审 | 原始回放结果 | 退出码 |
| --- | --- | ---: |
| R4 #4 | pass | 0 |
| R5 #5 | review / ambiguous_revision（短提交号） | 2 |
| R6 #4 | fail / missing_report（4 项改为 26 项） | 1 |
| R6 #5 | fail / missing_fresh_report（无新实现报告） | 1 |
| R6 #10 | fail / missing_report（9 项改为 8 项） | 1 |

5 条判定均符合预期。R6 #5 在来源检查即失败，不能据此声称当次运行触发了 Git 对象检查。本工具仅用于离线复盘，不会拦截正在发送的消息，也不能证明模型实际阅读过报告。

## F16-G-R1 · 4abe740 实机反馈与返工

知远在 Ubuntu Python 3.12.3 复测专项 12/12、全套 102/102。三份完整单页 CLI 文本分别为 6、9、10 条，按时间升序从 1 编号，下表是原始输入和未修改程序的结果。D 是本轮人类派发 ID，不是协调席给实现席的派工 ID。

| 交审 | 结果（退出码） | 判读 |
| --- | --- | --- |
| R4 #4 | review / ambiguous_revision (2) | 误拦：报告正文复述了与 COMMIT 完全相同的 HEAD |
| R5 #5 | review / ambiguous_revision (2) | 正文写了短提交号，保留复核 |
| R6 #4 | review / ambiguous_revision (2) | 标题中的裁决说明先触发歧义，未报出 4 项改成 26 项 |
| R6 #5 | fail / missing_fresh_report (1) | 正确：未收到新报告，不是靠 Git 检查拦截 |
| R6 #10 | fail / revision_mismatch (1) | 标题提到已撤回的错误版本，先于 9 项改成 8 项的缺行报错 |

另做进程内单点诊断，未改历史或仓库：只在身份解析阶段排除 R4 的重复 HEAD 行，原文转交与 Git 都能通过；只跳过标题检查，R6 三次分别命中 missing_report、missing_fresh_report、missing_report。这些不是正式通过结果，勿照搬跳过检查的做法。

### 返工要求

大肥鱼仅修改原两个文件。合成样例中 A、B 换成不同的真实临时仓完整 SHA。

1. R4 主报告首行 COMMIT: A，正文含 “- HEAD: `git rev-parse HEAD` printed `A` — exactly the required revision”。允许这种明确且匹配的完整复述；保留此行参与逐行检查。缺此行仍应 missing_report。与当前版本不符、只有短号、引用代替主报告、重复身份声明不得通过。
2. R6 #4 标题结构为 “Review ... at revision A. ... tied to this exact revision: REJECT with a minimal ...”。区分已明确目标后的裁决说明和版本字段。不要把 REJECT 的首字母 R 当成待解析的版本。孤立的无效版本字段、HEAD、refs、短号及明确指定其他版本仍不能通过。
3. 优先保证完整报告核验不被无关说明掩盖。R6 #4 和 #10 的原文均不完整，要求 fail 并包含 missing_report；#10 可同时报告 revision_mismatch。若报告完整而标题明确指向其他版本仍须 revision_mismatch。不得删除标题校验或仅按首个哈希判通过。

补充正反例、保留旧测试。沿用下文提交和验证约定，标题 [大肥鱼][F16-G-R1] 修正交审报告与标题判定。只用合成数据，知远负责五条原始交审复验。

## 原始任务

背景见 [R6 记录](f16-r6.md)。现有 F11 在第一个缺口处停止。本单需要单独核对指定交审消息，即使更早一轮已经失败也能定位这次的错误。不改 F11，不改停机保护，不向 BAND 发送任何消息。仅用于研发复盘，不加入正式结果仓。

从最新 main 开工，仅新增 scripts/review_gate.py 和 tests/test_review_gate.py，Python 3.12 标准库。接口：

```bash
python3 -B -m scripts.review_gate --dispatch-id D --review-id M --lead L --builder B --reviewer R --repo PATH
```

stdin 为 [F11](f11-handoff-audit.md) 同格式完整单页 CLI 文本。M 是一条 L→R 的交审消息 ID。只核验规范的单消息交审，分片或歧义返回 review。复用已有解析、角色、时间窗口与逐行函数，不复制大段解析器。

1. 严格验证 D、M 所在派发窗口及角色、开头点名、时间顺序。在 M 之前最近一次 L→B 完整派工之后，必须有 B→L 的主报告；首个非空行为 COMMIT: 加完整 40 位 SHA，可跟 PARENT: 加完整父版本。不能复用已交审过的报告，不能用正文引用、摘要或未来报告代替。缺少新报告报 missing_fresh_report。
2. 按 F11 逐行规则核验原派发正文，再核对完整主报告（含头尾），两者不能重复消费同一行。改写或漏行报 missing_report。交审标题若明确指定了另一提交，报 revision_mismatch。
3. 用本地临时 Git 仓验证报告中的完整 SHA 确为 commit 且在当前 HEAD 历史中，若声明父版本则核对直接父子关系。允许历史回放，不能强求 HEAD 相等。禁止联网、自动拉取缺失对象、改写仓库或执行消息里的命令。未识别的版本格式不得作为 Git 参数。
4. 只输出 JSON，字段 status、reasons。pass/0、fail/1、review/2。原因码稳定，不回显正文、哈希、路径、用户信息或堆栈。格式或基础设施问题不能误报为功能缺陷。仅核验候选交审，不宣称验证最终交付、当时的本地状态或模型实际读过报告。

合成测试至少覆盖正常两轮、旧轮出错但新轮规范、交审早于报告、重复交审、虚构版本、改测试数、错误父版本、非祖先、缺页及脱敏。专项与全量 unittest 通过后核对远端 main，直接提交推送，标题 [大肥鱼][F16-G] 离线交审证据校验。交接给提交、验证、限制。实机回放由知远负责。
