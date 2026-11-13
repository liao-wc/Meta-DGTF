# Super Agent 通用能力矩阵（通用 AGI 定位）

日期：2026-11-13
定位：Super Agent 的目标不是“只会问答/发消息”，而是**通用任务代理**——统一调度本地/DSH/App/DGTF 四环，能执行工具、写代码、读写文件、检索、做多步计划，并在故障后自愈续跑。

## 能力轴与证据

| 能力轴 | 定义 | 已有证据 | 状态 |
|---|---|---|---|
| 推理/问答 | 数学、常识、多轮追问 | `app_selftest 495/0`；验收矩阵 `local_simple` | 有证据 |
| 代码 | 写/改/运行代码、编译门禁 | `fast_gate` compile/compile_app；`v2_tests 79/79 文件 · 1248 checks` | 有证据 |
| 工具调用 | 多步工具链（文件/命令/检索） | 验收矩阵 `local_complex`（实测 1 次工具调用、15s 完成） | 有证据 |
| 文件与工作区 | 读取/统计/修改项目文件 | 路由 `workspace_task → v2`；`local_complex` 读取工作目录 | 有证据 |
| 多步计划 | 任务分解、步骤编排 | `four_loop` 编排计划（govern/dispatch_parallel/collect/unify/learn/restore_main）；`plan_pipeline_contract` | 有证据 |
| 检索/调研 | 多角度并行调研 | 验收矩阵 `team`（子会话统一输出，`four_party=true`） | 有证据 |
| 长期记忆 | 会话/任务/学习记录 | `sa_skills.jsonl`、`self_learning.json`、`closed_loop` 证据链 | 有证据 |
| 自愈与恢复 | 组件故障自检、未完成任务续跑 | 验收矩阵 `heal`/`recovery`；`restart_recovery`、`self_heal` 套件 | 有证据 |
| App 接管 | 用自然语言驱动 App 视图/操作 | 验收矩阵 `app_action_map`（7 个意图全命中） | 有证据 |
| 生产级闭环 | Ticket/Mandate/Outbox/Worker 租约/Watchdog/统一路由 | 快照“生产化要素”；`unified_control` 套件 | 有证据 |
| 视觉 | 图片输入理解 | `vision` 检查（fast_gate）；`docs/ui_*png` 截图链路 | 基础可用 |
| 通用 AGI 评测 | MMLU/GSM8K 类标准集作为门禁 | 仓库仅有 `_audit_tmp/mmlu` 数据与零散探针 | **缺口** |

## 验收口径（建议）

1. **能力门禁**：把验收矩阵 11 用例 + 全量套件作为“能力回归门禁”，每次发布必须全绿。
2. **通用评测**：新增 `scripts/super_agent_general_eval.py`（MMLU/GSM8K/代码题抽样），产出准确率与成本，作为 AGI 定位的量化指标（待实现）。
3. **长时任务**：定义一个 ≥30 分钟的多阶段任务（调研→实现→测试→报告），验证跨会话续跑与预算控制。
4. **安全边界**：危险操作（删除/外发）必须走审批或权限降级，纳入验收。

## 当前结论

- 作为“通用任务代理”，Super Agent 已具备：统一路由（执行类任务直达 V2 主链）、工具调用、复杂任务、团队并行、自愈恢复、App 接管，并有 11/11 验收矩阵与 10 套件验收证据。
- 作为“通用 AGI”，**尚缺标准化评测集与长时任务证据**；建议把评测脚本与长时任务纳入下一阶段门禁，而不是只靠隔离矩阵的 11 个用例。

## 量化补充（2026-11-13）

- MMLU 抽样评测：100 题（57 学科 dev 集跨学科抽样）→ 85/100，accuracy 0.85，85.2s（docs/super_agent_mmlu_eval_latest.json）。
- 通用任务评测：5/5，accuracy 1.0（math/code/file_tool/planning/writing，统一 Super-Agent KEY）。
- unified_control 单套件 PASS（946.9s）：App 接管、本地执行、团队并行、heal、stream_recovery、未完成任务恢复。

