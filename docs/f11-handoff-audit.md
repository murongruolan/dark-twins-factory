# F11 · 大肥鱼｜交接证据审计器

## R3 收口 · cb2f2d4

Ubuntu 专项 28/28、全套 78/78。原始 CLI 单页 29 条文本、四次派发，均 rounds=0。以下是交接证据结论，不改变官方功能测试成绩。

- S1：review / ambiguous_receipt，退出 2。上轮合成样例误将两个 7 位前缀替换为完整版本，还省略了回执中的核验细节。实机解析止于版本子句。人工比对两个前缀分别匹配主报告当前和父提交，不能用它们作为完整版本凭证。后续裁决首行也缺完整版本，故不放行。
- S2–4：fail / missing_report，退出 1，与逐行核对一致。保持历史证据原样。

工具验收结束，不再扩展旧回执语法。下一轮使用 [v2 候选三席](../candidates/v2)：协调席不另发进度回执，原样转交；实现席一次报告、完整版本分行；审查席首行裁决和完整版本。必须另跑真实 BAND 联验。

## F11-R3 · 40f6611 联验与任务

Ubuntu 专项 26/26，全套 76/76。原 CLI 页 29 条文本，四次原样回放均 rounds=0。下表右栏是临时进程内隔离两处解析问题后的诊断结果，不是已提交程序的输出。没有改原消息。

| 阶段 | R2 原样回放（退出码） | R3 预期首个阻断 |
| --- | --- | --- |
| S1 | fail / out_of_order (1) | review / ambiguous_verdict (2) |
| S2 | fail / missing_report (1) | 保持不变 |
| S3、S4 | review / ambiguous_revision (2) | fail / missing_report (1) |

大肥鱼仅改原两文件，A、B 代指合成完整当前和父版本。补两组端到端正反例，勿特判阶段、房间或整句：

1. S1 已发交审、正等待裁决时，协调席向实现席发进度回执。合成结构：`Implementation report for r1 is validated against the repo (commit A on base B) and the same revision has been handed off for independent review. Awaiting the review verdict before any final decision.` 这不是新派工。仅在上下文、版本和通知语义明确时按回执处理；混有新指令、版本冲突或不明确时不能静默跳过。覆盖合法裁决可通过与原样首行只有 ACCEPT、无完整 SHA 时仍复核两例。
2. S3、S4 主报告先有完整 COMMIT A、PARENT B，随后单独一行 `1. Baseline: git rev-parse HEAD -> bbbbbbbb...; git status --porcelain empty. Exit 0.`，8 位短引用均匹配已声明的 B。只允许明确标记的基线验证引用唯一匹配已声明父版本，不可用短引用建立版本身份。覆盖与 A 共前缀、错前缀、未声明父版本、短当前版本及短裁决不得通过。确保后续摘要不能掩盖交审缺行。

沿用下文测试与提交要求。不要放宽逐行合同，不修改历史产物。知远负责真实回放。

## F11-R2 · dd02d26 实机回放及任务

知远用 Ubuntu 上同一页 29 条 CLI 文本逐次派发回放，全套测试 73/73。四次均不再误判分片，rounds 均为 0。下表是团队交接审计，不是官方应用测试结果。

| 阶段 | CLI 首个阻断 | 另行逐行核对实现主报告 |
| --- | --- | --- |
| S1 | review / ambiguous_revision | 22/22 行按序转发 |
| S2 | review / ambiguous_revision | 17/19，缺首尾 |
| S3 | fail / missing_report | 16/18，缺首尾 |
| S4 | fail / missing_report | 16/18，缺首尾 |

S2–4 缺的是报告标题和停止说明，非测试结果，但仍违反本工具的逐行合同。知远已在候选协调席要求去掉路由点名后逐行照转，不更改历史记录。**不要忽略这两行；S2 解除解析歧义后也应报 missing_report。**

大肥鱼只改原两文件。以下为脱敏结构，合成测试中 A、B、C 换成不同的完整哈希：

1. S1 实现报告形如 `**1. Commit:** A (parent B, history preserved)`。识别同行括号内明确标注的父版本，不能把第三个无归属哈希当父版本。
2. S2 分行 `COMMIT: A`、`PARENT: B`，随后 `1. Baseline: git rev-parse HEAD -> B; clean`。已明确的父版本在基线证据重复出现，不是新版本。后续短摘要 `- Commit A (parent 前缀...)` 不得取代主报告；前缀冲突或归属不清仍复核。
3. 用独立完整交审样例验证裁决：首行 ACCEPT A，后面明确复述 parent B 可与主报告核对；裁决指向 B、未知版本 C、矛盾结论均不得通过。S1 首行只有 ACCEPT，后文才有 Revision reviewed 字段，按现有首行约束保留复核，不要专为历史记录放宽。

交付要求沿用下文：补正反例，跑专项和全套，直推 main，反馈提交、验证和限制。知远再回放。目标是定位首个真实缺口，不是四个 pass。

## 7932e54 联验反馈 · 请修订

Ubuntu 单测 19/19；同房间原始 CLI 文本页共 29 条，四个派发窗口均为 review / ambiguous_parts，rounds=0。请在原两文件内补充合成样例并修订，优先定位最早的歧义。不要改原始记录、放松证据门槛或特判房间名。

1. 已复现：一条完整消息内部用 `PART 1 — VERIFIED BASELINE`、`PART 2 — ORIGINAL DISPATCHER TASK` 分节，正文还有 `see PART 6`。这些不是跨消息分片，现有 PART_LIKE 误拦。保留对真正缺片、乱序、混合分片的拒绝。另覆盖普通统计 `(0 of 2 repairs)`。
2. 后续兼容性请一起测：实现席主报告同时出现当前提交和明确标注的父提交，后面还有摘要；审查席第一行形如 `REVIEW VERDICT — revision r1: **ACCEPT** <完整哈希>`。只有角色和版本均明确时才可识别，否则仍需复核。
3. 终报可能同时点名审查席和派发人，不能当作新一轮交审。若报告确有缺行，继续如实报告 missing_report，不要为了绿灯删减原合同要求。交付后由知远再次真实回放。

四个 toy 阶段已通过。我们现在能核对测试和最终报告，但还不能自动回答：**实现席与审查席收到的是不是同一份完整需求？** 这次请你独立负责这个检查，输出给知远的提交预演使用。

从 [研发仓 main](https://github.com/murongruolan/dark-twins-factory) 最新版本开工，先看 [交接协议](handoff.md)、[分阶段验收](toy-stages.md) 和 [check_delivery.py](../scripts/check_delivery.py)。**只新增 scripts/audit_handoff.py 和 tests/test_audit_handoff.py**。Python 3.12 标准库，纯离线、只读。无需登运行机、调用模型或获取真实房间数据。

## 接口

```bash
python3 -m scripts.audit_handoff --dispatch-id D --lead L --builder B --reviewer R
```

从 stdin 读取 `jam room messages ROOM --type text --json` 的单页 JSON。不是官网导出的 room.json。D 是本阶段派发消息 ID，L/B/R 是三席参与者 ID，不是显示名。下面是合成最小示例；真实消息可能逆序、有额外字段，ID 是字符串 UUID。

```json
{"has_more":false,"page":1,"total_pages":0,"next_cursor":null,"messages":[
  {"id":"D","sender_type":"User","sender_id":"U","inserted_at":"2026-12-16T00:00:01Z","content":"@[[L]] Build a widget.\n\nKeep it blue."},
  {"id":"m1","sender_type":"Agent","sender_id":"L","inserted_at":"2026-12-16T00:00:02Z","content":"@[[B]] Implement.\nBuild a widget.\n\nSPEC\nKeep it blue."},
  {"id":"m2","sender_type":"Agent","sender_id":"B","inserted_at":"2026-12-16T00:00:03Z","content":"@[[L]] Built 0123456789abcdef0123456789abcdef01234567"},
  {"id":"m3","sender_type":"Agent","sender_id":"L","inserted_at":"2026-12-16T00:00:04Z","content":"@[[R]] Review.\nBuild a widget.\nKeep it blue.\nBuilt 0123456789abcdef0123456789abcdef01234567"},
  {"id":"m4","sender_type":"Agent","sender_id":"R","inserted_at":"2026-12-16T00:00:05Z","content":"@[[L]] ACCEPT 0123456789abcdef0123456789abcdef01234567"}
]}
```

## 验收规则

1. 复用已有 timestamp 和 dispatch_window，按时间升序切出本次派发窗口。校验完整单页、唯一消息 ID、三席 ID 互异、首条为人类直接派给协调席。分页、格式错误、关键顺序无法判定均不可放行。
2. 识别消息开头的 BAND 点名，正文引用中的点名不算收件人。不把状态通知算成委派。按顺序核对 L→B 派工、B→L 完整 40 位提交号、L→R 交审、R→L 同版本 ACCEPT 或 REJECT。重复摘要不重复计工作量。驳回后新一轮需重新派工、交新版本、再审；不能拿上一轮接受结论顶替。
3. 每轮派工和交审必须包含原始派发去掉开头点名后的全部非空行，保留顺序、重复次数和大小写。允许 CRLF、行首尾空白及插入标题。不要用关键词相似度判通过。交审还需携带实现席原始回报及完整哈希。相同发送方、收件人的连续编号分片可合并检查；缺片、重复、乱序或语义不清时明确报人工复核，不能静默通过。
4. stdout 只输出一份 JSON。字段固定为 status、rounds、reasons。status 取 pass、review、fail；rounds 为已完成审查轮数；reasons 只给稳定原因码数组，例如 missing_spec_line、missing_report、revision_mismatch、ambiguous_parts。通过退出 0，缺失或矛盾退出 1，格式错误或需复核退出 2。**不打印原文、哈希、人员信息、密钥、路径或堆栈。** 它是团队辅助工具，不替代官方检查或最终报告验收。

## 测试与交接

至少覆盖最小示例、逆序、阶段隔离、截断页、假点名、遗漏重复行、完整分片和缺片、错误版本、先审后交、驳回重交、重复摘要、敏感文本不泄露。用合成数据。无法可靠判断的真实边界可先返回 review，并说明限制，不要为样例硬编码。

运行 `python3 -m unittest discover -s tests -p 'test_audit_handoff.py'` 和全套 Python 测试。推送前核对最新 main，直接推主分支，不用 PR，不修改任务板。标题建议 `[大肥鱼][F11] 离线交接证据审计`。交队长转达：提交哈希、测试结果、限制和待确认事项。实机四阶段回放由知远负责；如果真实交接有缺口，保留原记录并报告，不得改证据。
