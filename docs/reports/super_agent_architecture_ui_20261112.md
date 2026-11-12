# Super Agent 架构卡片与计划预览

时间：2026-11-12 19:00 CST

## 架构契约

    治理决策 → 子会话并行执行 → 收集结果 → 统一输出 → 学习回写 → 恢复主会话

后端：dgtf_super_agent / local · parallel

## 新增

- `orchestration.architecture()` 架构契约；
- `GET /api/agent/orchestration/architecture`；
- `GET /api/agent/orchestration/plan?task=...`；
- 配置面板「Super Agent 架构」卡片；
- 任务派发行「预览」按钮：

      计划：3 子会话 · govern → dispatch_parallel → collect → unify → learn → restore_main

## 验证

    架构节点：治理决策 → 子会话并行执行 → 收集结果 → 统一输出 → 学习回写 → 恢复主会话
    计划预览：3 子会话 / 6 步
    orchestration tests：3/3 PASS

截图：docs/ui_super_agent_architecture_20261112.png