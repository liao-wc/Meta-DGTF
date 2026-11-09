# App 2.4.13（2026-11-10，PATCH · 定时任务并发/状态）

## 主题

定时任务并发上限 3，并记录 last_status / last_run_file。

## 改动

- MAX_RUNNING=3，超出跳过本轮等待。
- 每次执行后记录 last_status / last_run_file。
- App 定时列表显示最后状态。
- 仍保持 dry/read-only 默认与 60s 最小间隔。

## 验证

- App 版本一致性 PASS
- App 全量检查 PASS
- App Agent 9 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除并发上限与状态字段；缓存串回退 2.4.12。
