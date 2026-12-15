# 正式运行与交付

2026-12-15 核对：[比赛页](https://starfieldlabs.ai/ai-hackathons/dark-factory-hackathon) · [官方指南](https://github.com/band-ai/starfield-buildathon-2026/blob/main/docs/participant-guide.md)。以下仓库名为队内约定，不是官方要求。

## 两个仓库：研发仓与正式结果仓

官方指南要求正式运行使用全新房间和全新结果仓库。单远程双分支方案已驳回，决策与理由见 [决策记录](decision-dual-repo.md)。

1. 本仓 main 研发通用工厂。官方题包、练习仓库、检查结果放在独立目录。用 toy 排练，冻结席位指令和权限。
2. 工厂冻结、toy 闭环验证通过后，在正式运行开始时才建结果仓：本地新建独立空 Git 仓库（不从本仓克隆），GitHub 上建空的公开仓 dark-twins-factory-result（不初始化 README、.gitignore、License）。所有席位使用同一个结果仓库绝对路径，分别配置提交身份。不要把研发目录、后续规格或外部指令带进房间。
3. 正式运行每阶段只派发一次任务和当期规格。禁止外部提示、审批、补代码或重跑刷分。协调席先加入全部席位，再用 @handle 交接完整任务和规格，不能只转消息编号。实现席交付完整提交哈希，审查席独立验证。返工在房间内闭环。
4. 前一阶段定稿后才能打开下一阶段规格。席位向前复制并扩展，旧目录冻结。每个完成的 stage-N/ 都有独立源码、Dockerfile 和 RUN.md。只交连续完成的阶段。
5. 补齐 README.md、FACTORY.md、实际 mandates/、原样导出的 room.json 和 harness usage 生成的 usage.json。公开前检查隐私与凭证，有问题先停止发布，不手改房间证据。
6. 在官方题包目录执行 python -m harness check <结果仓库>。通过后将结果历史直接推到结果仓，不压缩、不强推、不合并研发仓。按结果仓全新克隆复检，执行 python -m harness run --track exposure --repo <克隆目录> --all --mode isolated 并人工按 RUN.md 验收。交结果仓链接、演示文稿和展示房间交接及成品的视频。

## 排名门槛

- 至少三个独立 BAND Desktop 席位，可共用模型。每席一份按席位命名的指令，注明实际 Harness: 和 Model:。
- 至少两个自有席位互相 @ 并双向回复，保留真实分工与提交证据。
- stage-1/ 必须按 RUN.md 在干净容器中构建并启动。
- 角色指令通用，应用按规格实现，不针对测试编程。离线检查不能证明容器启动或实现合规，其他检查错误也须清零。

## 运行机器

队长本地局域网机器，2026-12-15 就绪：Ubuntu 24.04.5 LTS Desktop，4 vCPU（宿主 AMD Ryzen 5 5600H），内存 7.7 GiB（可用约 6.4 GiB，Swap 4 GiB），磁盘 40 GiB（可用约 27 GiB）。局域网地址不入库。

装机与验收清单（知远执行，清然远程审查）：

- [x] Python 3.12.3、Git 2.43.0 可用
- [x] Docker 引擎 29.10.2，桌面用户加入 docker 组后新会话无 sudo 运行 hello-world 成功；旧桌面需注销重登
- [x] 官方题包 4c87496，独立 .venv 安装 harness 依赖，python -m harness --help 成功，Playwright 无头启动 Chromium 153.0.8010.12 成功
- [x] BAND Desktop Linux 版 band 与 band-desktop 两个 .deb 同装，均为 0.6.3
- [x] 队长账号登录，daemon 在线，练习团队 Dark Twins Toy
- [x] OpenCode 1.19.6 已安装，OpenAI 兼容提供商的两个候选模型能在本地列出（不代表上游可用）
- [x] 三席运行 OpenCode + glm-5.3-flash，随机文件读取与真实工具调用通过。指令仍为练习版
- [x] Dark Twins - Toy Lab 房间：协调席派发，实现席写随机值并仅回复 READY，审查席独立读回，协调席核对并清理后报告 PASS，Git 工作区无探针残留
- [x] 房间完整导出和干净克隆验收通过，见 [F10](submission-rehearsal.md)

官方 harness usage 不读取 OpenCode。仍按指南生成 usage.json，另按房间绑定的 OpenCode 会话统计模型、时间、token 与实际花费，写入 FACTORY.md。不要把缓存命中算成新增输入或把缺失的价格当作免费。

隔离检查的基础镜像 python:3.12-slim 已从 public.ecr.aws/docker/library/python:3.12-slim 拉取并设置本地标签，未改官方 Dockerfile。磁盘可用约 27 GiB，注意监控余量。

## 本机初查

Windows 可找到 Git；默认 Python 为 3.10，PATH 未找到 Docker，wsl.exe 报告未安装 WSL。官方要求 Windows 在 WSL2 中运行检查，需 Python 3.12+、Git、运行中的 Docker 引擎和浏览器依赖。BAND Desktop 登录、席位互通、共享路径、无人工审批运行及日志导出尚未验证。
