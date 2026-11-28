# App V2.16.130（2026-11-28）

## 启动性能修复
- 根因：main() 在 argparse/serve 前同步执行 session_bridge.sync_from_history()，数据增长后耗时 6.8s。
- 改为后台线程 session-bindings-warm（延迟 2s），HTTP 先可用。
- 启动实测从 8.9–14.5s 降到 3.46s，重新低于 10s 预算。