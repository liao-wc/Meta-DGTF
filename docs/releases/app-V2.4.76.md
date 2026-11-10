# App 2.4.76（2026-11-10，PATCH · 统一状态回放）

## 主题

统一状态机优先读取 sessions/<sid>.unified.json 回放；过期则重建。

## 改动

- /api/agent/fullchain/unified 返回 playback=true/false。
- trace 比 unified.json 新时重建并落盘。
- App 显示「模式：回放/实时」。

## 验证

- 回放 API PASS
- App 版本一致性 PASS
- E2E 8/8 PASS

## 回滚

- 恢复仅重建；缓存串回退 2.4.75。
