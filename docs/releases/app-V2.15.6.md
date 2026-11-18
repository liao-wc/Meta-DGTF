# App V2.15.6（2026-11-18）

## 外围自主层负责 11 层 + App
- sensors 新增 architecture：扫描最近 12 个 super_agent_runs，检测层错误、
  审计失败、发布阻断、验收失败。
- 新增 autonomy/guard.py：App 掉线按冷却无头重启；11 层异常升级为修复目标。
- App 内线程 app_repair=False，避免重复拉起 App；独立 daemon 负责重启。
- /api/autonomy/status 暴露 architecture 与 guard 状态。

## 验证
- SA 全量单测 336/336 PASS（skipped=1）
- fast_gate 37/0
- App 2.15.6
