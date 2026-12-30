# App V2.16.666

## 主题：SA 缓存观测/清理控制

### 新增

- `GET /api/sa/cache?task_class=...`：保留原 LLM prompt 前缀缓存 `cache` 报告，
  新增 `dispatch`（dispatch 答案缓存快照；`initialized=false` 时不懒建）与
  `negative`（当前进程负缓存条数/剩余 TTL，不泄露 task 指纹）。
- `POST /api/sa/cache/clear`：`_guard(mutate=True)`（Origin/CSRF）；body
  `{"target": "dispatch" | "negative" | "both"}`；只清当前进程内存缓存，不动
  熔断台账 / ActionStats / cache_policy；返回 cleared、dispatch_cache、
  negative_cache，`scope=current_process` 说明其他进程（daemon/CLI）仍需各自清。

### 引擎

- `dgtf_engine.sa.backend_dispatch.clear_cache_targets(target, root)`：
  dispatch → `reset_dispatch_cache(None)`；negative → `reset_negative_cache()`；
  both/all 两者；bad_target 返回 400。
- SA 版本 V0.16.30。

### 说明

- App 版本 2.16.665 → **2.16.666**（缓存串 2.16.666-release）。
- 本次仅新增只读观测与当前进程清理入口；未改路由/缓存默认值（dispatch_cache
  默认仍关闭）。
