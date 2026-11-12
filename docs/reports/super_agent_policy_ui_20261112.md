# Super Agent 运行策略展示

时间：2026-11-12 18:50 CST

## 新增

- 调度台新增运行策略行：

      策略：并行 3 子会话 · 超时 120s · 重试 2 · 主会话恢复 · dsh-multi-child-session

- `/api/agent/closed_loop/state` 返回 policy；
- 与治理行、四者角色行一起实时刷新。

## 验证

    gov: engine-local-first + dsh-for-execution · local · multi-child-session
    policy: 并行 3 子会话 · 超时 120s · 重试 2 · 主会话恢复

截图：docs/ui_super_agent_policy_20261112.png

## 门禁

app_version_check：PASS
app_full_check：PASS
file_integrity_check：bad=0