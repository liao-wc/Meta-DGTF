# App 2.10.40

日期：2026-11-11
类型：PATCH 批量发布

## 主题

自主任务闭环、并行 Worker、自学习与 DSH 接管开关。

## 改动

- Mission 持久化、多阶段拆解、阶段进度、跨重试恢复。
- 优先级、阶段间抢占、并行 Worker、动态扩容、空闲回收。
- 最终验收：require_terms / require_files / require_file_contains / require_regex。
- 验收失败 replan、确定性算术修复、可信修复。
- Worker 所有者/心跳、死亡恢复、生命周期审计。
- 失败退避、自学习记录/API/面板、自适应重试、失败模式建议。
- DSH 入口级接管 API/面板与 dsh_takeover 开关。
- mission owner_pid/heartbeat、leader 锁、并行领取锁。

## 验证

- 多阶段：1+1 / 2+2 / 3+3 → 2 / 4 / 6
- 3 Worker 并行：PASS
- 阶段间抢占并恢复：PASS
- 自学习：arithmetic 成功率 0.5 → max_attempts 1→2
- 最终验收通过/失败：PASS
- App 全量检查、Super Agent E2E、v2main UI E2E：PASS
- 单元测试：6/6
