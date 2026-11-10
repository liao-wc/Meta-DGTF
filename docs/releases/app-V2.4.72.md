# App 2.4.72（2026-11-10，PATCH · 状态机写入）

## 主题

统一 ExecutionState 写入主链 LayerScheduler，并回写主链层/复核。

## 改动

- LayerScheduler.attach_execution
- ingest_agent_execution：Agent phase 写入 trace
- record_to_execution：主链层/复核回写 ExecutionState
- 统一状态 API 返回 mainchain.ingested_phases
- App 显示状态机写入阶段数

## 验证

- tests_execution_state 2 PASS
- 统一状态 API PASS
- App 版本一致性 PASS
- E2E 8/8 PASS

## 回滚

- 移除 attach/ingest/record 调用；缓存串回退 2.4.71。
