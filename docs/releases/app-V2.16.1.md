# App V2.16.1（2026-11-20）

## 全局性能优化 Round 39（/api/autonomy/goals 增量瘦身）
- `/api/autonomy/goals` 响应 1.4MB，其中 `result`（历史执行结果）字段占 ~80%；
  UI 只渲染 id/title/status ⇒ 新增 `?slim=1` 白名单投影（13 个轻字段）。
- 自主循环面板改用 `?slim=1`；全量默认保留（排障/自动化仍可取完整数据）。
- 预期 1.4MB → ~35KB（-97%），远程 gzip 后 <10KB。

## 验证
- 重启后对比 full/slim 响应体积；跑 fast_gate/app_full_check/系统检查/perf 门。
