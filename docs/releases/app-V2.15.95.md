# App V2.15.95（2026-11-20）

## Round 23（低频只读接口启动预热 + 验收慢因分析）
- 启动预热**最前面**追加：`_git_status()`（git status 大仓 ~0.5-1.1s）、
  `_latest_hierarchy_payload()`（扫 200 个 packed ~0.5s）、`_backup_list_payload()`
  （sha256 列表 ~0.1s）；git status 展示缓存 3s → 15s（覆盖预热→用户打开窗口）。
  实测首查：git/status **13.6ms**、hierarchy **15.8ms**、backup/list **16.1ms**。
- 全量验收第二次尝试因 `e2e_app_local` 实跑引擎等待 LLM（10min 内引擎进程仅 10s CPU，
  基本在排队）而中止；两个历史红项（app_selftest / sa_arch_e2e）已在 Round 21/22
  定向验证为 PASS。

## 验证
- 重启后实测 git/status、hierarchy、backup 首查延迟；收尾跑 App 全检/门禁。
