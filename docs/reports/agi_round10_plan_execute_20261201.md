# AGI 能力矩阵 — 第10轮：目标分解与 DAG 计划执行

## 前沿调研

- Saddle：constrained DAG planning + proof-gated workers，不信任未验证基础。
- 长时程任务：任务分解 + 结构校验 + 依赖执行 + 失败恢复。
- 采用：自然语言目标 → LLM 生成 DAG → 结构校验 → team_dispatch 执行。

## 真实失败与修复

- 第1次 LLM 计划：C 任务使用不存在的 security_check.sh → blocked。
  → 校验新增 run_script 脚本存在性。
- 第2次：3 任务全部独立，忽略目标中的“然后”依赖 → dag=false。
  → 提示强化：先后词必须用 blocked_by_keys 表达依赖。
- 第3次 LLM 计划：A/B 独立，C 依赖 A+B。
  → done=3，blocked=0，waves=2，dag_used=true。

## 实现

- scripts/plan_execute.py：
  plan() / validate_plan()（key 唯一、worker 白名单、args 必需、脚本存在、依赖存在、无环）。
  run_goal() → team_dispatch 执行并写 receipt。
- 失败自动回退确定性计划。
- 测试 test_plan_execute.py：4 passed。

## 真实结果

- plan_source=llm，used_fallback=false。
- planned=3，done=3，blocked=0，waves=2。
- 任务：统计 .py / 统计 reports / 安全检查脚本。

## 矩阵增量

- planning 0.90 → 1.00。
- total 0.978 → 0.986。
- 当前最弱：perception 0.95 / multi_agent 0.95 / reasoning 0.958。