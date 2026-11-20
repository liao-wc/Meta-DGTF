# App V2.15.88（2026-11-20）

## 全局性能优化 Round 16（DSH 首快照 warming 占位）
- `/api/dsh/current/events` 无快照时不再同步等 DSH（此前 17-27s）：服务器启动
  后台构建首快照并立即返回 `warming: true`（events 为空、running=false）；
  前端收到 warming 时**保持当前视图**、下一轮轮询再取，对话页不再白屏卡 17s。
- 有快照后行为不变：命中 3s/6s 缓存或 stale 降级（第十二轮）。
- 字段：full/non-full 两种响应都补 `warming` 标记，其余字段保持兼容。

## 验证
- 首次 events 请求应 <100ms 返回 warming；随后 ≤3s 内拿到真实事件或 stale。
- 收尾跑 App 全检 / 系统检查 / fast_gate / perf gate。
