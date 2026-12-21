# Dark Twins Factory 任务板

## 正式运行准备

| 编号 | 负责人 | 状态 | 范围 |
|---|---|---|---|
| F30 | 知远 | 已冻结运行；S1–S3 验收，S4 已提交但未完成交审，公开检查连续 4/4 | docs/f30.md、candidates/final/、scripts/formal_relay.py、tests/test_formal_relay.py、运行机与独立结果仓初始化 |
| F31 | 知远 | 已核对导出与账单，独立交付副本通过 check 及干净克隆 4/4，队长已确认公开范围 | docs/f31.md、运行机私有交付副本及非应用材料（README、FACTORY、mandates、room、usage） |
| F32 | 知远 | 已发布 [结果仓 962810e](https://github.com/murongruolan/dark-twins-factory-result/commit/962810ed85a2060bbcda3fb0cb0b7398257484c5)；公开克隆核对 17 个提交、完整导出、指令、check、隔离 4/4、四版启动及 S4 桌面/窄屏交互通过，未代交赛事平台 | TASKS.md、独立结果仓 main、临时传输和核验副本 |
| F33 | 知远 | 已完成英文 PDF 7 页、BAND 交接与公开版应用实录 2:34、字幕、封面及上传文案；本地交队长终审，未代上传或提交 | TASKS.md、artifacts/f33/、运行机独立展示副本；不改公开结果仓 |
| F34 | 知远 | 已独立评估 13 个公开生成季度、S4 历史语义及三种屏宽；记录 S3/S4 规划超时与 S4 冷历史并发风险，不作正式验收或隐藏成绩 | TASKS.md、artifacts/f34/、运行机独立评估副本；不动结果仓与正式房间 |
| F35 | 知远 | 仅完成规则与时限评估、只读环境核查和 7 项模拟测试；按队长决定未启动新轮 | TASKS.md、artifacts/f35/、运行机独立预检；不改原结果仓或原房间 |
| F36 | 知远 | [独立第二轮](docs/f36.md) S1 返工中遇上游额度错误，阶段超时停机，未晋级；保留原版 | TASKS.md、docs/f36.md、scripts/formal_relay.py、tests/test_formal_relay.py、artifacts/f36/、运行机全新空间及新房间；不改原结果仓与旧轮次 |
| F37 | 知远 | 已按交审快照校验多次提交，逐提交查范围、逐快照查直接父提交及裁决，最终 HEAD 需双席证据；独立回归 173/173，未启动新轮 | TASKS.md、scripts/formal_relay.py、tests/test_formal_relay.py、artifacts/f37/、运行机独立测试副本 |
| F38 | 知远 | [独立第三轮](docs/f38.md) S1 已验收；S2 末版双席公开检查通过，最终复审超时，未晋级 | TASKS.md、docs/f38.md、artifacts/f38/、运行机独立空间和新房间，不改旧轮次成果 |
| F39 | 知远 | [独立第四轮](docs/f39.md) S1 返工转交遭 BAND HTTP 500，未投递，停止并保留证据 | TASKS.md、docs/f39.md、scripts/formal_relay.py、tests/test_formal_relay.py、artifacts/f39/、运行机独立空间及新房间 |
| F40 | 知远 | [独立第五轮](docs/f40.md) 179 项回归通过；协调席调用不存在的 python 别名，首次交接未发出，停止 | TASKS.md、docs/f40.md、candidates/f40/coordinator.md、tests/test_coordinator_relay.py、artifacts/f40/、运行机新空间及新房间 |
| F41 | 知远 | [第六轮](docs/f41.md) 04:57 完成四阶段独立验收，应用 HEAD 0af4cc3；未替换首轮 | TASKS.md、docs/f41.md、candidates/f41/coordinator.md、tests/test_coordinator_relay.py、artifacts/f41/、运行机新空间及新房间 |
| F42 | 知远 | [第六轮交付候选 83b320c](docs/f42.md)，完整导出、官方检查、干净克隆 4/4、独立季度 13/13；本地备份已核对 | TASKS.md、docs/f42.md、artifacts/f42/、运行机独立交付空间，不改两轮应用与首轮提交 |
| F43 | 知远 | [第二版已就绪](docs/f43.md)：独立公开仓 83b320c，视频 2:45、PDF 7 页及文案已交接。仅待队长决定换交，后续定时唤醒不再开新轮、不改仓、不代交 | TASKS.md、docs/f43.md、artifacts/f43/、运行机独立展示目录、dark-twins-factory-result-v2，保持第一版、平台提交和两轮应用不变 |

## 第三轮：通用审查能力校准

| 编号 | 负责人 | 状态 | 范围 |
| --- | --- | --- | --- |
| F20-R2 | 知远 | S1 彩排完成，样例 8/8，独立复现四项问题，阻塞，未晋级 | candidates/v12/、docs/f20-r2.md、运行机独立练习 |
| F20-R3 | 知远 | 两次返工，独立补测通过，末次复审超时，未晋级 | candidates/v13/、docs/f20-r3.md、运行机独立练习 |
| F20-R4 | 知远 | S1 两轮返工后补测通过，缺末次复审且终报错投，阻塞；寻址修订待实测 | candidates/v14/、docs/f20-r4.md、运行机独立练习 |
| F21 | 知远 | 终报唯一且正确投递，但越级交审、重复结算触发保护 | docs/f21.md、运行机独立练习 |
| F21-R1 | 知远 | [短任务 7 分 31 秒通过](docs/f21.md)，六条消息、一次交审、一次终报、无重复结算 | candidates/v15/、docs/f21.md、运行机独立练习 |
| F22 | 知远 | 缺件时正确拒收，终报只发给派工人一次；交审首行残留地址 | docs/f22.md、运行机独立练习 |
| F22-R1 | 知远 | [阻塞投递练习 5 分 23 秒通过](docs/f22.md)，交审证据通过，候选版本按预期拒收 | candidates/v16/coordinator.md、docs/f22.md、运行机独立练习 |
| F23 | 知远 | 实现席请求 504，未产出；单席重启未续作 | docs/f23.md、运行机独立练习 |
| F23-R1 | 知远 | 4 轮交审证据通过，4 次拒收；末版超时未交审 | candidates/v17/implementer.md、docs/f23.md、运行机独立练习 |
| F23-V | 知远 | 冻结 R1 末版只读复核，发现导入状态不一致，正确阻塞 | docs/f23.md、运行机独立练习 |
| F23-R2 | 知远 | [S1 修复版公开 8/8、独立复测通过](docs/f23.md)，审查席异常终止，缺裁决，未晋级 | docs/f23.md、运行机独立练习 |
| F23-V2 | 知远 | [S1 冻结练习版 a0891a51 通过只读验收](docs/f23.md#f23-v2)，可作为 S2 练习基线；非正式交付 | docs/f23.md、运行机独立练习 |
| F24 | 知远 | [S2 练习阻塞](docs/f24.md)：S1 未变，公开 8/8 + 12/12；导入阻塞查询、交审混入旧版本、重复结算触发保护，无终报 | docs/f24.md、运行机独立练习 |
| F25 | 知远 | [连续返工离线回放通过](docs/f25.md)，3/3 交审证据，122/122 测试；重复结算保护保留 | candidates/v18/coordinator.md、tests/test_coordinator_relay.py、docs/f25.md、运行机离线回放 |
| F24-R1 | 知远 | [原始规格丢失，唯一阻塞终报，未交审](docs/f24.md#f24-r1)；单次导入和页面已改善，双导入仍超时 | docs/f24.md、运行机独立练习 |
| F25-R1 | 知远 | [V19 交接实机通过](docs/f25.md)，Ubuntu 专项 7/7，两次交审、一次派修、唯一阻塞终报，无重复结算 | candidates/v19/coordinator.md、tests/test_coordinator_relay.py、docs/f25.md、运行机独立练习 |
| F24-R2 | 知远 | [公开 8/8 + 12/12，独立复现四份无关历史并发超时](docs/f24.md#f24-r2)；正确拒收，未晋级 | docs/f24.md、运行机独立练习 |
| F24-R3 | 知远 | [四路冷导入 6.986 秒；50 份独立历史仍有 45 份超时，未晋级](docs/f24.md#f24-r3) | candidates/v20/implementer.md、docs/f24.md、运行机独立练习 |
| F24-R4 | 知远 | [换席复现，替代原型未达标，未交审](docs/f24.md#f24-r4) | candidates/v21/implementer.md、candidates/v21/reviewer.md、docs/f24.md、运行机独立练习 |
| F24-R5 | 知远 | [同批 50 路导入零超时；合法导出跨 256 MiB 被拒，混合读写超时，阻塞](docs/f24.md#f24-r5) | candidates/v22/implementer.md、docs/f24.md、运行机独立练习 |
| F24-R6 | 知远 | [原型改善迁移与首读，但冷导入 14/50 超时；监控中断，唯一阻塞终报已送达](docs/f24.md#f24-r6) | docs/f24.md、运行机独立练习 |
| F24-R7 | 知远 | [实现席 502，单席重启未续作，保留 13 个未提交文件](docs/f24.md#f24-r7) | docs/f24.md、运行机独立练习 |
| F24-R7-R1 | 知远 | [人工恢复后完整转交，首个实现请求遇上游错误，快照完好，阻塞](docs/f24.md#f24-r7-r1) | docs/f24.md、运行机独立练习 |
| F24-R7-R2 | 知远 | [GLM 实现请求被限流，未交审](docs/f24.md#f24-r7-r2) | docs/f24.md、运行机独立预检与练习 |
| F24-R7-R3 | 知远 | [原三组负载通过，随机包组合迁移被拒；返工遇宿主 OOM，未提交版仍超时](docs/f24.md#f24-r7-r3) | docs/f24.md、运行机独立预检与练习 |
| F28 | 知远 | [专项 7/7，两次实机验证超量停机与跨轮隔离](docs/f28.md) | scripts/practice_containers.py、tests/test_practice_containers.py、docs/f28.md、运行机独立预检 |
| F24-R7-R4 | 知远 | [返工版 65677dd 公开 20/20，原拒收样本复测通过；缺末版独立裁决，阻塞](docs/f24.md#f24-r7-r4) | docs/f24.md、运行机独立练习 |
| F24-V | 知远 | [冻结 65677dd 只读复审拒收：公开 20/20，满容量冷导入三次超过 48 秒，S2 阻塞](docs/f24.md#f24-v) | docs/f24.md、运行机独立练习 |
| F24-R8 | 知远 | [末版 531aab9 公开 20/20，缺独立裁决；两份不同大历史并发导入两次超时，S2 阻塞](docs/f24.md#f24-r8) | docs/f24.md、运行机独立预检与练习 |
| F24-R9 | 知远 | [e9d903a 公开 20/20，重复四路通过；四份不同大历史两轮各超时两路，阻塞](docs/f24.md#f24-r9) | docs/f24.md、运行机独立预检与练习 |
| F29 | 知远 | [S3 末版 4369ad3 公开 26/26；第七轮审查覆盖不足，阻塞，S4 未派发](docs/f29.md) | docs/f29.md、scripts/practice_relay.py、tests/test_practice_relay.py、运行机独立练习 |
| F29-V | 知远 | [S3 补验通过并接力 S4；末版 00fe209 干净克隆公开 4/4，50 路导入超时，S4 未验收](docs/f29.md#s4-练习结果) | docs/f29.md、scripts/practice_relay.py、tests/test_practice_relay.py、运行机独立练习 |
| F29-G | 知远 | [区分派工指定的 Docker 标签与短版本，原记录回放通过，Ubuntu 159/159](docs/f29.md#f29-g) | scripts/review_gate.py、tests/test_review_gate.py、docs/f29.md |
| F26 | 大肥鱼 | [89feb30 已部署，专项 18/18，F29 收尾三席实停并读回确认；未实测断网](docs/f26-guard.md) | 知远派单 docs/f26-guard.md；大肥鱼 scripts/turn_guard.py、tests/test_turn_guard.py |
| F27 | 清然 | [442459c 验收通过，R8 真实摘要回放通过，合并后 Ubuntu 全套 147/147](docs/f27-scorecard.md) | 知远派单 docs/f27-scorecard.md；清然 scripts/run_scorecard.py、tests/test_run_scorecard.py |
| F20 | 知远 | [工具已更新，toy 通过，Exposure S1 彩排阻塞](docs/f20.md)：公开 8/8，独立多区间计划超时 | docs/f20.md、运行机官方题包与彩排目录；不建立正式结果仓 |
| F19 | 知远 | [首轮阻塞，澄清后连续两次交付](docs/f19.md)，跨版回归及最终 17/17 通过 | drills/counter/NOTE.md、KITCHEN.md、verify_upgrade.py、verify_delivery.py（可选端口），docs/f19.md，运行机独立练习 |
| F18 | 知远 | [全栈交付 17 分 04 秒，双轮审计及独立验收通过](docs/f18.md) | drills/counter/、docs/f18.md、运行机独立练习 |
| F17-T | 知远 | 长转短触控回归：第二版失败，最终版通过 | drills/cue/verify_delivery.py |
| F17-R3 | 知远 | [提词台自主交付，两次驳回，三轮审计通过](docs/f17-r3.md) | docs/f17-r3.md、运行机独立练习；角色正文及审计不变 |
| F17-R2 | 知远 | [完成首步检查，下一请求截断](docs/f17.md)，未交付 | candidates/v11/implementer.md、docs/f17.md；运行机独立练习 |
| F17 | 知远 | [陌生任务：提词台实现席首请求截断](docs/f17.md)，浏览器验收待跑 | candidates/v10/reviewer.md、drills/cue/、docs/f17.md；运行机独立练习 |
| F16-R9 | 知远 | [自主交付，F16-G 两次通过，F11 复审短号需复核](docs/f16-r9.md)，24/24、1 万步 | candidates/v9/coordinator.md、docs/f16-r9.md；运行机独立练习 |
| F16-R8 | 知远 | [自主交付，F11 两轮通过，F16-G 仍告警](docs/f16-r8.md)，35/35、1 万步 | candidates/v8/implementer.md、docs/f16-r8.md；运行机独立练习 |
| F16-R7 | 知远 | [自主返工完成，严格审计需复核](docs/f16-r7.md)，两次原文转交，17/17、1 万步 | candidates/v7/coordinator.md、docs/f16-r7.md；运行机独立练习 |
| F16-L | 知远 | [只读观测与增量回放通过](docs/f16-live.md)，5/5 符合预期，117/117；R7 活跃房间已观测 | scripts/watch_review.py、tests/test_watch_review.py、docs/f16-live.md |
| F16-R6 | 知远 | [真实返工已提交，交接失败并停机](docs/f16-r6.md) | candidates/v6 仅留档，不晋级；暂缓 F17 |
| F16-G | 大肥鱼、知远集成 | [离线验收完成](docs/f16-gate.md)，5/5 实机判定符合预期，108/108 | scripts/review_gate.py、tests/test_review_gate.py；未接入实时派发 |
| F16-R5 | 知远 | [从零交付成功，审计需复核](docs/f16-r5.md)：短版本引用、额外终报，未触发返工 | drills/dispatch；练习应用仅在运行机生成，暂缓 F17 |
| F16-R4 | 知远 | [V5 只读联演通过](docs/f16-r4.md)，复用三席，F11 pass，12 分 08 秒 | docs/f16-r4.md、candidates/v5；未验证从零开发或驳回重交 |
| F16-U | 大肥鱼、知远联验 | [99612a9 实机验收通过](docs/f16-usage.md)，V5 用量一致，混入中断记录拒绝出账 | scripts/practice_usage.py、tests/test_practice_usage.py；知远记录回放结果 |
| F16-R3 | 知远 | [显式发送两次单点成功，第二次回合结算重复](docs/f16-r3.md) | candidates/v5/coordinator.md 静态通过，未部署；F17 仍暂缓 |
| F16-R2 | 知远 | [只读联演阻塞](docs/f16-r2.md)：转交行完整，交审多收件人触发重复无回复保护 | candidates/v4 仅留档；下一步隔离验证点名路由，暂缓 F17 |
| F16-R1 | 知远 | [断电后复核完成](docs/f16-stock.md)，三席均有首动作延迟，待新房间验证路由和耗时 | scripts/practice_timing.py、tests/test_practice_timing.py、docs/f16-stock.md；不改历史记录与 F11 判据 |
| F16 | 知远 | [超时阻塞](docs/f16-stock.md)，无裁决或终报；独立复测 44/44、4 万步通过 | [独立练习规格](drills/stock/SPEC.md)、candidates/v3；暂缓 F17 |
| F15 | 知远 | 单席 XML 传输回显逐字符一致，完成跨会话用量核对 | [联验及用量](docs/f15-transport.md)、scripts/practice_usage.py |
| F14 | 知远 | [V2 三席联演](docs/f14-booking.md) 自主修复通过，交接原文审计失败 | 候选版暂不晋级；下一轮检查转义、回执和首行裁决 |
| F13 | 知远 | [两轮校准](docs/reviewer-calibration.md) 共 4 次正确判定、1 次权限阻塞，已接续 F14 | drills/booking、tests/test_booking_drill.py、candidates/v2/reviewer.md |
| F04 | 猫猫、知远联验 | 85e5408 已接收，离线冷启动通过，断网反馈缺失 | [原稿](docs/ideas.md) · [实测与分镜修正](docs/f04-design-review.md) · scripts/toy_visual_check.py |

## 第二轮：交付证据与提交预演（2026-12-16）

基线 f4a3347，三项互不等待。研发只进本仓 main，不建正式结果仓。队长转达任务，知远负责集成、实机验证和更新任务板。

| 编号 | 负责人 | 状态 | 文件范围与验收 |
| --- | --- | --- | --- |
| F10 | 知远 | toy 预演通过，正式提交另验 | [完整导出与干净克隆复测](docs/submission-rehearsal.md) |
| F11 | 大肥鱼 | cb2f2d4 工具验收完成，78/78；历史 S1 需复核，S2–4 缺报告行 | [交接证据审计器及回放反馈](docs/f11-handoff-audit.md)；scripts/audit_handoff.py、tests/test_audit_handoff.py |
| F12 | 清然、知远联验 | 7103d96 已接入，真实 4/4 与模拟阻塞 1/4 回放通过 | [四阶段总览卡](docs/f12-summary-card.md)；scripts/summary_card.py、scripts/delivery_summary.py、tests/test_summary_card.py |

**本轮通过条件**：官方检查结果可复现；F11 对四次真实派发逐次给出可核对结论，缺证据时不报通过；F12 同时覆盖完整交付和中途阻塞。

## 第一轮：让三席协作跑通 toy

> **决策变更（2026-12-15）**：单仓方案驳回，改双仓，见 [决策记录](docs/decision-dual-repo.md)。知远请勿按 submission 分支路线推进。

首期 F03 和 F07 已联验通过。见 [首期开发交接](docs/phase-1.md) 和 [F07 验收记录](docs/turn-guard.md)。

| 编号 | 负责人 | 状态 | 范围 | 验收 |
| --- | --- | --- | --- | --- |
| F01 | 知远 | 规则已核对，待环境实测 | docs/baseline.md | 核对官方四道门槛、本机依赖、BAND 可用席位，并标明哪些必须实跑确认 |
| F02 | 清然 | 5c00186 已审，知远补齐全量交接和停止优先级，文档通过 | docs/handoff.md | 给出三席交接协议，含一次审查驳回、修复、复验的消息示例和停止条件 |
| F03 | 大肥鱼 | ce477b4 已验收：离线 24/24，Ubuntu 实机通过 | scripts/preflight.sh、tests/preflight_test.sh | 只读环境预检、离线故障测试，实测见首期交接 |
| F05 | 知远 | toy S1–S4、完整房间导出和离线检查已通过 | mandates/ | 编写通用三席指令，用 toy 验证双向交接、审查与导出检查，记录实际时间和调用量 |
| F06 | 队长提供机器，知远验收 | 登录、模型、三席交接与导出已验证 | 运行机器 | 装机清单见 baseline；BAND Desktop 登录；三席 @handle 双向互通；共享结果路径可写；房间导出实测一次 |
| F07 | 知远 | 通过：15 项测试、旧记录回放、新房间 S1 自然结束 | mandates/、scripts/、tests/（排除 F03 两文件） | 修复协调席重复调用，验证终止、预算与唯一最终报告，复跑 toy S1 |
| F08 | 清然、知远联验 | 7b55a7f 已接入，21 项测试及两次 S1 回放通过 | scripts/delivery_card.py、scripts/check_delivery.py、tests/test_delivery.py | [工厂交付卡 v1](docs/f08-qingran.md)：区分已交付与测试全绿但流程阻塞 |
| F09 | 知远 + 验收子代理 | S3 → S4 自动接力完成，干净克隆四阶段隔离复测通过 | 子代理：scripts/check_delivery.py、tests/test_delivery.py；知远：运行保护、练习联验及记录 | [分阶段验收与接力](docs/toy-stages.md) |
