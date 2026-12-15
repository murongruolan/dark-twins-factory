# Dark Twins Factory

> **决策变更（2026-12-15）**：单仓双分支方案已驳回，改双仓。不要创建 submission 分支，不要按原路线准备正式运行。详见 [决策记录](docs/decision-dual-repo.md)。

Dark Twins 队的研发仓库。当前 main 是研发分支，先用 toy 验证分工、返工和交付。正式运行从全新本地空仓库和全新 BAND 房间开始；正式运行开始时另开一个干净的公开结果仓（拟名 dark-twins-factory-result，建仓时不初始化任何文件），运行完成后把结果历史原样推入该仓并提交其链接。本研发仓不作为提交仓，两个仓库不合并、不互相推送。

- [任务板](TASKS.md) · [F11 大肥鱼](docs/f11-handoff-audit.md) · [F12 清然](docs/f12-summary-card.md)
- [首期开发交接](docs/phase-1.md) · [远程协作](AGENTS.md) · [正式运行与交付](docs/baseline.md) · [决策记录](docs/decision-dual-repo.md)
- [官方规则](https://github.com/band-ai/starfield-buildathon-2026/blob/main/docs/participant-guide.md) · [练习赛道](https://github.com/band-ai/starfield-buildathon-2026/tree/main/challenges/toy)

本机的 work/、data/、artifacts/ 不入库。不要上传凭证、原始会话或未脱敏日志。
正式运行由 BAND 内的席位完成，外部研发成员不代写参赛应用、不介入运行。
