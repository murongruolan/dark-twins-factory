# F09 · 同房间连续练习

只适用于官方 **toy** 练习，不用于正式派发。先按 [F07](turn-guard.md) 建立独立房间、练习仓、三个专用席位。每一阶段只派发一次，基线是上一阶段最终接受的完整提交号。不得把研发脚本放进练习仓。

## 运行记录（北京时间 2026-12-16）

- S2 在原练习房间 00:14:36 派发，00:33:38 审查席接受，00:34:17 唯一最终报告，耗时约 19 分 41 秒。练习仓从 5ad610a 前进到 71d6519，逐提交检查通过。独立干净克隆和审查席的隔离报告一致：S1 8/8、S2 4/4，claimed_stage=2。
- 两次交接都带有原始任务和完整规格。实现席另发了一条摘要，未导致重复审查。三个席位均已结束回合。按派发时间统计 81 条已完成 assistant 消息、3213034 token，其中缓存读取 2924544；不代表实际费用。
- Ubuntu 41 项 Python 测试通过。S3 于 00:34:47 派发，00:45:44 最终接受 f792348，耗时 10 分 57 秒，隔离检查 8+4+2 全过。70 条已完成 assistant 消息，3643641 token，其中缓存读取 3442432。
- 接力验收后 S4 于 00:46:24 自动派发，00:54:18 最终接受 c31d959，耗时 7 分 54 秒，隔离检查 8+4+2+10 全过。54 条已完成 assistant 消息，4248466 token，其中缓存读取 4086528。接力服务正常退出。
- 从 c31d959 干净克隆再次执行官方 toy 的 --all --mode isolated，四个目录依次认领 1、2、3、4，各阶段套件通过率 100%。此结果只验证练习交付，不代表正式赛得分；完整房间导出与 harness check 另验。

## 手动核验

在研发仓根目录用运行用户执行。先设置 F07 中的房间、席位与仓库变量。BASE 是上阶段提交，N 是本阶段号，REPORT 是本阶段隔离报告，SECONDS_USED 是本阶段派发到最终报告的秒数。

```bash
set -eo pipefail
jam room messages "$ROOM" --type text --json |
  jq -r '.messages[] | select(.sender_type=="User") | [.id,.inserted_at] | @tsv'
# 核对后将目标派发的两列分别赋给 DISPATCH 和 SINCE
HEAD_SHA=$(python3 -m scripts.check_frozen "$RESULT" "$BASE" "$N")
jam room messages "$ROOM" --type text --json |
  python3 -m scripts.check_delivery "$REPORT" "$LEAD_ID" "$REVIEWER_ID" "$HEAD_SHA" "$N" \
    --dispatch-id "$DISPATCH" --card "$SECONDS_USED"
python3 -m scripts.room_usage "$ROOM" "$LEAD" "$BUILDER" "$REVIEWER" --since "$SINCE"
```

- 冻结检查只接受从基线线性前进的干净提交，每个提交只能改新阶段目录。中途改旧文件再恢复也不通过。这是团队自定的保守限制。
- 派发 ID 必须唯一匹配人类消息，只检查它到下一条人类消息之前的窗口。拒绝翻页不全、时间边界不明和错误版本。终报须以 FINAL ACCEPTED 或 FINAL BLOCKED 开头，可带 BAND 点名。正文引用派发中的终报格式不算终报。
- 卡片计数只取当前阶段；回归结果另看 report.json 的 stages 和 checks。使用量按会话当前绑定、派发时间下界统计，需在下一阶段前记录，不能靠这个命令恢复已轮换的历史绑定。

## 有限练习接力

先手动验收上一阶段，再启动下列命令。PREV_REPORT、PREV_DISPATCH 指向上一阶段，KIT 是官方题包根目录，CHECKS 是练习仓外已有的输出目录。路径使用绝对路径，三个席位的 handle 和 UUID 必须同序。命令会真实派发并消耗模型额度。

```bash
python3 -m scripts.toy_relay --repo "$RESULT" --kit "$KIT" --checks "$CHECKS" \
  --room "$ROOM" --peers "$LEAD" "$BUILDER" "$REVIEWER" \
  --ids "$LEAD_ID" "$BUILDER_ID" "$REVIEWER_ID" \
  --base "$BASE" --previous-dispatch "$PREV_DISPATCH" --previous-report "$PREV_REPORT" \
  --start 3 --end 4
```

每阶段最多 30 分钟。只在上一阶段验收后读取下一份规格，发一次任务，不替席位写代码或补发提示。只重试读取，不重试发送。遇到超时、重复通知或房间异常会尝试停专用席位；若隔离报告不在指定目录、验收失败或用量无法读取，接力停止。不得同时启动两份接力。中断后先核对房间和提交，不要盲目重跑。

该工具只校验本地证据，不替代人工核对交接内容或官方完整导出。全部结束后在 BAND 控制台选择 **Download → Download full session**，不要使用过滤下载，也不要把 CLI 文本页当成 room.json。
