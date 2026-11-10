# App 2.4.77（2026-11-10，PATCH · 主链统一运行）

## 主题

V2 主链参考编排器在 UnifiedSuperAgentStateMachine 下运行，并从 App 触发。

## 改动

- dgtf_v2/unified_runner.py
- GET /api/agent/fullchain/mainchain?q=
- App「主链运行」按钮显示 final/quality/layers。
- Orchestrator 可选 review_fn 与统一状态机协同。

## 验证

- tests_unified_runner 2 PASS
- mainchain run API PASS
- App 版本一致性 PASS
- E2E 8/8 PASS

## 回滚

- 移除按钮/runner；缓存串回退 2.4.76。
