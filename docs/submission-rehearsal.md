# F10 · 提交预演

知远负责。仅在 toy 独立验收副本操作，不修改三席工作目录，不初始化正式结果仓。

## 首次检查 · 2026-12-16

对练习提交 c31d959 的干净克隆执行官方检查：

```bash
.venv/bin/python -m harness check ../band-work/verify-f09-all --track toy
```

初检提示缺 README.md、FACTORY.md、room.json。四阶段隔离测试已通过，但提交资格尚未验证。初检未报 usage.json 不代表可以省略；仍按官方流程生成，另在 FACTORY.md 报告 OpenCode 用量、计时与实际费用来源。

## 分工

1. 队长在 BAND Desktop 打开 **Dark Twins - F07 S1**（名称带 S1，但实际包含四阶段），右上角 ⋮ → Open in Band → 控制台右上角 ⋮ → Download → Download full session。不要选择 filtered。保存到运行机下载目录，告知知远路径即可，不在聊天或研发仓传原件。
2. 知远核验导出覆盖范围、席位、时间线和敏感信息。遇到隐私风险先停止发布，保留原件。CLI 文本消息仅用于 F11，不替代完整导出。
3. 知远在预演副本补齐说明文档、真实指令和证据，运行官方检查，记录退出码。只在本机对预演副本重新克隆验证；任何提交材料都不回推研发仓。
