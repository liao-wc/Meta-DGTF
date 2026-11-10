# App 2.4.74（2026-11-10，PATCH · 统一状态机）

## 主题

App/Agent/主链共用一套 UnifiedSuperAgentStateMachine。

## 改动

- dgtf_v2/unified_state_machine.py
- ExecutionState + LayerScheduler 单对象
- GET /api/agent/fullchain/unified?id=
- App「统一状态」改为统一状态机视图

## 验证

- tests_unified_state_machine 1 PASS
- unified API PASS
- App 版本一致性 PASS
- E2E 8/8 PASS

## 回滚

- 移除 unified 模块/路由；缓存串回退 2.4.73。
