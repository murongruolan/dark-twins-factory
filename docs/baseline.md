# 正式运行与交付

2026-12-15 核对：[比赛页](https://starfieldlabs.ai/ai-hackathons/dark-factory-hackathon) · [官方指南](https://github.com/band-ai/starfield-buildathon-2026/blob/main/docs/participant-guide.md)。以下仓库名为队内约定，不是官方要求。

## 两个仓库：研发仓与正式结果仓

官方指南要求正式运行使用全新房间和全新结果仓库。为避免同远程分支是否等同全新仓库的解释风险，队内决定正式结果另开干净新仓，本仓只作研发。

1. 本仓 main 研发通用工厂。官方题包、练习仓库、检查结果放在独立目录。用 toy 排练，冻结席位指令和权限。
2. 工厂冻结、toy 闭环验证通过后，在正式运行开始时才建结果仓：本地新建独立空 Git 仓库（不从本仓克隆），GitHub 上建空的公开仓 dark-twins-factory-result（不初始化 README、.gitignore、License）。提前建仓没有收益，空仓状态越接近运行开始越干净。所有席位使用同一个结果仓库绝对路径，分别配置提交身份。不要把研发目录、后续规格或外部指令带进房间。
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

席位运行机器需要：Ubuntu 24.04 桌面（BAND Desktop 有 Linux .deb 包，两个包一起装；AppImage 不能后台常驻，不用）、Python 3.12+、Git、运行中的 Docker 引擎、浏览器依赖（Playwright Chromium）、到模型接口与 GitHub 的外网。建议至少 4 核、8 GiB 内存、40 GiB 磁盘：隔离检查本身占 2 核 / 3 GiB，三席运行还要留余量。席位所用编码工具（Claude Code、Codex、OpenCode 等）在该机上配置好模型接入，凭证不进任何仓库。

清然的 Linux 环境有 Python 3.12 与 Git、无 Docker，可做离线 harness check 与文档审查，不能跑隔离容器检查，也不是席位运行机。

## 本机初查

Windows 可找到 Git；默认 Python 为 3.10，PATH 未找到 Docker，wsl.exe 报告未安装 WSL。官方要求 Windows 在 WSL2 中运行检查，需 Python 3.12+、Git、运行中的 Docker 引擎和浏览器依赖。BAND Desktop 登录、席位互通、共享路径、无人工审批运行及日志导出尚未验证。
