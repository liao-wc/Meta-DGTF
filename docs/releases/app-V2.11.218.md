# App V2.11.218 发布说明

日期：2026-11-14
主题：高频读接口短缓存

## 问题

全量/高负载下 ui_contract 的以下接口读超时：

- /api/super_agent/unified/status
- /api/super_agent/tickets
- /api/super_agent/metrics

这些接口被 UI 高频轮询，重复重计算会堆叠。

## 修复

- unified/status（无 run_id）缓存 2s；
- tickets 缓存 2s；
- metrics 缓存 5s；
- 有 run_id 的 status 不走缓存，保证任务状态实时。

## 验证

py_compile 通过；重启后待 ui_contract 专项复测。

版本号 2.11.217 → 2.11.218，缓存标记 2.11.218-hot-read-cache。
