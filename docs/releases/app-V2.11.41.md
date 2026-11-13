# App V2.11.41 发布说明

日期：2026-11-13
主题：全量子会话事件 + 调度队列摘要

## 改动

- **全部子会话事件**：统一时间线从最近 3 个子会话扩展到全部已登记子会话（最多 8 个），每个会话最近 15 条 thinking/tool/result/text，来源标记 `dsh_child`。
- **调度队列摘要**：时间线新增 `scheduler` 事件，汇总本地 running/queued、团队 pending、统一 running 数量。
- **前端统计**：统一视图时间线顶部显示“共 N 条 · 统一/本地/DSH/子会话/团队/四闭环/调度”分布。
- 版本号 2.11.40 → 2.11.41，缓存标记 `2.11.41-unified-agg5`。

## 验证

- 时间线：225 条事件；来源 unified=6 / local=68 / dsh=45 / dsh_child=82 / team=21 / four_loop=2 / scheduler=1。
- 调度摘要：`local running=0 queued=0 · team pending=0 · unified running=2`。
- 第二次调用 0.01s；时间线验收 PASS；派发去重 same run id。
