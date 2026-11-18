# Coordination Plane · M2-M6 实施报告（2026-11-18）

目标：完成多节点 auto canary、native 只读 ToolBroker、App 编排可视化、20 类场景、EML 能力反馈。

## M2 多节点 auto
- Planner 对“研究/决策 + 复杂度≥3 + 无副作用”生成两节点：
  - n1：研究引擎（默认 native）
  - n2：backend_chain 综合交付，依赖 n1
- Coordinator 把前序节点答案注入后续节点 instruction；
- pipeline orchestration=auto 且多节点时执行 coordinator；
- shadow 仍只记录计划，不改变执行；
- 离线 auto 实测：2 节点、engine=orchestration、全部 ok。
- 证据：新增 test_pipeline_auto_runs_two_nodes。

## M3 native 只读 ToolBroker
- 新增 dgtf_native/tool_broker.py：
  - workspace_search / read_file / 只读 evidence 收集；
  - 路径必须位于 root 内；
  - 拒绝 .env/.git/.ssh/node_modules/__pycache__/secrets/id_rsa 等；
  - 文件后缀白名单，输出有界；
- native 引擎在 native_tools=true 且无外部 evidence 时注入 workspace 证据；
- native 永远没有写/命令工具；写/执行仍只走 agent_loop。
- 证据：test_native_tool_broker_readonly（.env 拒绝、越界拒绝）。

## M4 App 编排可视化
- 架构卡新增“编排：mode · N 节点 [engine -> engine] · 失败/跳过”；
- 数据来自 arch.orchestration.plan/nodes/failed/skipped；
- 未改变现有 App 接口。

## M5 20 类场景
- scripts/scenario_matrix.py 从 13 扩到 20：
  - 新增 task_profile / capability_ranking / planner_dag /
    coordinator_failure_skip / orchestration_shadow_plan /
    orchestration_auto_two_nodes / native_tool_broker；
- 离线矩阵 **20/20 PASS**。

## M6 能力反馈
- 新增 coordination/feedback.py：
  - 节点/任务结束写 JSONL：task_type/engine/ok/ms/quality（不含正文）；
  - priors 聚合最近 800 条；
  - 样本≥3 时给能力评分 ±0.3 的数值调整；
  - 文件读失败/损坏全部 fail-safe 返回 0。
- pipeline 在 engine 结果后记录反馈；capabilities 评分读取。

## 验证

- coordination 单测 **10/10 PASS**
- 场景矩阵 **20/20 PASS**
- SA 全量单测 **290/290 PASS（skipped=1）**
- fast_gate **37/37 PASS**
- 纯对话 golden **32/32 PASS**
- App 自测 **495/0 PASS**

## 当前默认

orchestration=shadow：记录计划、不改变线上执行。
auto 需要显式开启，已通过离线双节点验证；下一步是真实只读任务 canary。

## 真实 canary 尝试

- App HTTP orchestration=auto 触发两节点计划；
- n1 native 运行 42.9s 后 budget_insufficient，n2 被跳过；
- 已加失败降级：coordinator 在无可用答案时自动走 fallback_engine，
  并补了 fallback 单测；native 编排节点预算也提升到 60k tokens/12 calls/240s/¥1；
- 但 App 异步队列在重启后出现 run 长期 queued，真实 HTTP canary 未拿到干净成功样本；
- 因此不能宣称真实服务 auto 已灰度完成。

## 仍差

- 真实服务 auto canary 未完成（App worker/队列需排查）；
- auto 尚未默认开启；
- 写/执行多节点未真实压测；
- App 只有一行摘要，节点图/时间线未做；
- 能力反馈样本少，暂不主导路由。
