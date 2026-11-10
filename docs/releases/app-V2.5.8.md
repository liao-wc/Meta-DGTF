# App 2.5.8（2026-11-10，PATCH · 远程失败本地降级）

## 主题

远程复杂任务失败时自动降级本地模型，避免整体失败。

## 改动

- _v2main_local_retry
- llm/auto 远程失败或 workspace 回退 → 本地重试
- llm_source=local_fallback

## 验证

- 远程不可用场景：status=done / local_fallback
- App 测试/全检/UI E2E
