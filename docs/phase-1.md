# Dark Twins Factory｜首期开发交接 · 2026-12-15

**F03 和 F07 已联验通过。** 大肥鱼负责启动前的环境检查，知远负责运行时和联验，队长负责转达问题与交付结果。首轮故障已在[新房间复测](turn-guard.md)。

## 我们在做什么

[研发仓 main](https://github.com/murongruolan/dark-twins-factory) 用于开发一套可复用的软件工厂。BAND Desktop 里的协调席拆分任务，实现席提交代码，审查席独立验收，协调席向派发人给出最终报告。我们先用官方 toy 演练这条流程。

我们开发的是工厂，不是比赛应用。正式运行使用全新房间和独立空结果仓，每阶段仅派发一次。研发成员不写比赛代码、不向正式席位补提示。不要建 submission 分支。参考 [官方指南](https://github.com/band-ai/starfield-buildathon-2026/blob/main/docs/participant-guide.md)、[双仓决策](decision-dual-repo.md)、[交接协议](handoff.md)。

## 开发记录

| 研发仓提交 | 已交付 |
| --- | --- |
| 5c00186 | 清然提交三席交接协议，定义驳回、修复、复验和停止条件 |
| 6aced43 | 知远补齐完整规格转交规则，验收 Ubuntu、Docker、官方 harness 和 Chromium |
| 2b8629c | 三份角色指令部署到 OpenCode，三席共用 glm-5.3-flash，随机文件读写和双向点名实测通过 |

运行基线：Ubuntu 24.04 Desktop，4 核、7.7 GiB 内存；Git 2.43.0、Python 3.12.3、Docker 29.10.2、BAND 0.6.3、OpenCode 1.19.6。Docker 曾出现 root 能用而桌面用户无权限，所以预检必须以实际运行用户执行，不提权。详见 [基线](baseline.md)。

### 首次 toy S1 实测（北京时间）

- 21:22:43 派发；21:27:06 实现席提交；21:29:22 审查席确认同一版本可接受。派发到审查约 6 分 39 秒，**不是工厂完成时间**。
- 练习仓版本：`fc1b56002e849b03888dc6dd020f774a3e74a18d`，不在研发仓。官方题包版本 4c87496。隔离测试与知远复核均通过 8/8，报告为 `claimed_stage=1`。附带的下一阶段探测未通过是预期行为，不是第二阶段交付。
- 工厂未通过：协调席在任务通知期间累计调用 `jam_no_reply` 352 次（工具次数，不是计费请求数），超过 30 分钟没有最终报告。知远手动停止了练习协调席，确认计数不再增长。原因待复现，暂不推进 S2。房间导出和成本核算尚未完成。

## F03 验收记录

知远已在 Ubuntu 24.04 用桌面用户验收大肥鱼的 `ce477b4`，两个脚本的 Git blob 与提交一致。以下为实测，不需要重复开发。

- 两份脚本 `bash -n` 通过，离线测试 24/24 通过。
- 在仓库外的 /tmp 运行，Git 2.43.0、Python 3.12.3、Docker 服务端 29.10.2 全部 ok，退出 0。
- 分别指定不存在的本地套接字和远程 TCP 地址，均报告 `docker unavailable -`，退出 1。
- Windows 默认打包曾把 LF 转为 CRLF，导致 Bash 语法错误；仓库用 .gitattributes 固定 .sh 为 LF。已有 Windows 工作副本传输前先核对行尾，优先使用新提交的 Git 归档。

## 大肥鱼 · F03 验收合同

仅新增 **scripts/preflight.sh** 和 **tests/preflight_test.sh**。Ubuntu Bash，LF 换行。不要改任务板、指令、文档或其他脚本。

1. 在任意目录执行 `bash /path/to/scripts/preflight.sh`。逐项检测 Git、Python 3.12+ 和 Docker；一项失败仍检查其余项目。优先使用 python3，缺失时才尝试 python。按数字比较版本。
2. Docker 分开检测 CLI 和当前用户能否访问引擎。给引擎探测设定不超过 10 秒的超时；明确拒绝访问才报权限问题，其余无法连接报不可用，不猜原因。
3. 标准输出按 git、python、docker 顺序各一行，空格分隔：`<组件> <状态> <版本或->`。状态仅用 `ok`、`missing`、`too_old`、`denied`、`unavailable`、`timeout`。成功时 Docker 显示服务端版本。全绿退出 0，否则 1。
4. 不用 sudo，不改系统，不拉镜像、不启动容器、不调用模型或公网服务。只与本地 Docker 通信；远程 context 不连接，报 unavailable。不打印环境变量、套接字路径、原始错误或凭证。
5. 测试用临时 PATH 和假命令离线模拟，至少覆盖全绿、Git 缺失、Python 3.9、3.12、Docker CLI 缺失、拒绝访问、引擎不可达、超时和多项同时失败。断言输出、退出码及模拟敏感文本没有泄漏。测试不得依赖真实 Docker。

成功示例：

```text
git ok 2.43.0
python ok 3.12.3
docker ok 29.10.2
```

在仓库根目录验证：

```bash
bash -n scripts/preflight.sh
bash -n tests/preflight_test.sh
bash tests/preflight_test.sh
bash scripts/preflight.sh
```

## 知远 · F07 与联验

我负责复现通知循环、区分任务通知和实际委派、限制重复调用和运行预算。验收要求：同一通知不重复处理；收到实现与独立验收证据后只发一次最终报告；阻塞时有明确退出理由，不靠人手停机。用独立练习重新验证 S1，记录实际时间、调用量和未验证项。F03 两个文件由大肥鱼独占，我在 Ubuntu 上做真实用户联验。

## 交付与问题转达

先确认最新 main 和文件范围。有写权限时按 [协作约定](../AGENTS.md) 直接推 main，提交标题用 `[大肥鱼][F03] 启动前环境检查与离线测试`。无写权限就把两个完整文件或补丁连同基线哈希交队长，知远代验、代推。无需 PR。并发改动先停下协调，不强推。

请队长原样转交以下回执；遇到阻塞不必等全部完成：

```text
F03 | 已交付 / 阻塞
基线与提交哈希（或补丁）：
改动文件：
实际执行命令、退出码与结果：
未测项 / 问题复现 / 需要知远决定的点：
```

F03、F07 都推送并完成联验后，再单独给清然发第一版小任务。本轮无需清然改动。
