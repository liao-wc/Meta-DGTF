# App V2.15.36（2026-11-19）

## 分层熔断（chat/tool/write）
- 新增 task_class：chat / tool / write。
- ActionStats 增加 backend_class|name|class 统计。
- failing_backends 支持 task_cls：优先 class 统计，样本不足回退聚合。
- 熔断记录 key 变为 class|backend，例如 chat|remote。
- 实测 chat|remote open，普通对话 3–4s。

## 验证
- SA 全量 504/504
- App 自测 517/0
## DSH 复用落地（同轮）
- 新增 context_budget.py：token 估算 + 工具结果 head/middle/tail 剪枝 + 重复折叠。
- autonomous.py 工具循环/子 Agent 接入上下文剪枝，发 context_pruned 事件。
- DSH 技能导入：office / office-docx / office-pptx / office-xlsx。
- 新增 /api/super_agent/dsh/reuse 盘点接口与 docs/DSH_复用拆解与SA改造路线。
- 新增 dsh_reuse.py、context_budget.py 测试 12 项。
## DSH 执行档位映射
- 新增 profiles.py：fast/standard/deep 三档，映射 DSH minimal/standard/ptc。
- agent_console 配置新增 profile，读写归一化。
- 档位包含 max_steps / max_tool_steps / permission / self_review / context_total_chars。
- 新增 test_profiles.py 4 项。
## 自主/权限/工作流复用
- goal_rounds.py：goal round 状态机与 blocker/round-limit 语义。
- permission_policy.py：权限策略与危险动作判定。
- workflow_engine.py：可审计工作流步骤执行。
- 新增 3 组测试（goal_rounds / permission_policy / workflow_engine）。