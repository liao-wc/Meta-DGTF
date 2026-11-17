# DGTF 1:1 原生架构 · Round 34 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优，并做真实场景迭代。

## 1. 修复 native 劫持只读工具任务

- 原 oracle 对 want_tools + permission=read-only 也判 native eligible，
  但 native 层执行器没有工具调用能力，会“假装读文件”。
- 现 native eligible 只允许：
  - deep 关键词任务；
  - 或显式 ctx.native_tools=true 的只读工具任务。
- 只读工具任务改走 agent_loop（有真实工具）或 backend。
- App /unified/run 增加 permission 透传，前端/调用方可以真正指定 read-only。

## 2. 真实只读工具场景

App HTTP 任务：查看项目 README 和目录结构，列出关键文件（permission=read-only）：

| 项 | 结果 |
|---|---|
| engine | **agent_loop** |
| backend | remote |
| tools | **17 次工具事件** |
| answer | 1164 字 |
| audit / published | warn / true |
| 耗时 | 53.1s |
| native | 未劫持（why: native_policy guard not_readonly_or_research） |

证据：docs/reports/app_tool_readonly_r34.json

## 3. 真实场景矩阵 14/14

新增只读工具真实样本后：

- 真实样本：**14/14 符合预期**
- 离线场景：**13/13 PASS**
- 证据：docs/reports/real_scenario_matrix_r34.json

## 4. 验证

- native 单测 25/25 PASS
- native 门禁 17/17 PASS
- oracle 单测 12/12 PASS（新增只读工具不劫持）
- SA 全量单测 280/280 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测 495/0 PASS

## 5. 仍差

| 缺口 | 现状 |
|---|---|
| audit 反馈真实触发 | 仍缺真实 audit fail 样本 |
| 并发波动 | 5 路 wall 36.6–99.4s |
| native 单任务时延 | 24.7–28.6s，目标 ≤28s |
| 人工/双盲质量 | 模型评审位置偏差 |

目标未完成，goal 继续 active。
