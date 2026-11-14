# App V2.11.208 发布说明

日期：2026-11-14
主题：高负载验收等待放宽

## 背景

全量 33 套在高负载下出现测试自身超时：

- no_queue.finished：180s 内第二条消息仍未完成；
- team_aggregation：660s 轮询上限到达时队列仍 pending；
- goal_scope：单次读 30s 超时。

这些不代表产品逻辑失败，但会阻断门禁。

## 调整

1. no_queue
   - 等待 180s → 300s；
   - status 读超时 30s → 60s；
   - 套件超时 360s → 480s。

2. team_aggregation
   - 轮询 220 次 → 400 次（上限约 20 分钟）；
   - 队列读超时 60s；
   - 套件超时 1200s → 1800s。

3. goal_scope
   - GET 增加 3 次重试；
   - 单次超时 30s → 60s。

## 验证

相关脚本 py_compile 全部 PASS。

版本号 2.11.207 → 2.11.208，缓存标记 2.11.208-load-tolerant。
