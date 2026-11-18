# App V2.15.16（2026-11-19）

## 缓存命中率 + SA 控制 App
- 新增 cache_policy：稳定前缀（system → memory → 时间/用户）与前缀复用统计。
- sa_core 回答 prompt 调整：now_line 移到记忆块之后，避免时间变化击穿 prefix cache。
- GET /api/sa/cache：返回 LLM cache hit/miss/hit_rate + 本地 prefix reuse。
- 新增 app_control：SA 确定性导航/刷新 + 白名单命令执行。
- POST /api/sa/control：App 导航、刷新、执行只读白名单命令。

## 验证
- SA 全量 385/385
- 缓存/控制测试通过
