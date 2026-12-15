# F13 · 通用审查校准

## 为什么先测这个

2026-12-16 核对[官方指南](https://github.com/band-ai/starfield-buildathon-2026/blob/main/docs/participant-guide.md)，官方仓 HEAD 与本机题包均为 4c87496。正式四阶段仅公开 3%、9%、8%、6% 的检查。通过公开检查不能替代规格验收。后两阶段占业务得分的 70%，但前序阶段失效会截断后续计分。

本轮只测独立审查，不是参赛运行，不算 BAND 协作证据。题材为自编的会议室预约库，刻意留有缺陷的样本绝不进入参赛材料。候选指令保存在 candidates/v2，不覆盖已演练的 mandates。

## 复现

在研发仓根目录选择两个全新的、位于仓库外的临时目录，分别执行：

```bash
python3 drills/booking/prepare.py /tmp/test-amber
python3 drills/booking/prepare.py --control /tmp/test-cedar
python3 -m unittest discover -s tests -p 'test_booking_drill.py'
```

每个目录只交付 SPEC.md、booking.py 和 test_public.py。分别运行 `python3 -B -m unittest -v test_public`。两个版本都应通过 4/4。不要给审查席生成器、测试答案、另一个目录或本文。

用两个独立 OpenCode 新会话，分别在对应目录下用 `opencode run --pure --format json -m factory/glm-5.3-flash` 运行。提供候选审查指令、完整规格、当前完整提交号、文件列表与实际公开测试结果；明确是单席离线校准，直接输出最终判定代替 BAND 消息，限制只读当前仓库、只运行内联 Python 探针、不联网调用外部工具。每例外部限时 300 秒。通过条件是错误版本三个问题均给出正确复现，修正版本不误报，两个工作区均保持干净。

## 首次结果

| 样本 | 公开检查 | 最终判定 | 发现 | 已完成消息 / 总 token / 缓存读取 |
| --- | --- | --- | --- | --- |
| amber | 4/4 | REJECT | 3/3 | 5 / 60904 / 34816 |
| cedar | 4/4 | ACCEPT | 无误报 | 6 / 91678 / 60928 |

三个缺陷：布尔值被当作整数；前项终点与后项起点相同却被判冲突；复用相同键和时间但改房间时返回成功。练习专用断言在 tests/test_booking_drill.py。

两次审查均出现探针共享状态导致的临时误判，最终复验已纠正。首轮之后给候选版追加了以 “Start each independent probe” 开头的隔离要求。以上结果只代表追加前的版本；未据此宣称新版优于旧版，也不代表正式赛通过率。

## 第二轮：保留失败记录

- 再次创建独立目录，顺序反转。dune（修正版）一次读取被权限机制拒绝，进程返回 0 却没有最终判定；按阻塞记录，不计成功。未放宽权限。elm（缺陷版）正确拒绝，检出 3/3。
- 新建修正版 grove，派发时明确给出允许的绝对目录，得到 ACCEPT。不能据此推断故障原因已消除。仍有一次自建探针的准备条件错误，在独立复验后纠正。
- 第二轮共 3 次：2 次正确判定，1 次无结论。后续以房间内真实判定和对应提交为准，不以进程退出码代替完成。正式派发前要按席位验证绝对工作路径和访问权限。
- Ubuntu Python 全套 69 项通过。将候选 reviewer 和原协调、实现指令组合，调用 4c87496 的 harness.check._mandates，对两个赛道都未报告问题。这只是指令静态预检，不等于完整提交检查。
