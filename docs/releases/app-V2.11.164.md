# App V2.11.164 发布说明

日期：2026-11-14
主题：全量锁陈旧检测、超时加固

## 问题

上一轮 detached 全量进程被强杀后，锁文件残留：

pid=14512

新全量进程持续输出：

full_check: waiting for exclusive lock

无法开始验收。

## 修复

- 锁文件保留 owner pid；
- 等待锁时检查该 PID 是否存活：
  - 进程已退出 → 立即清理陈旧锁并继续；
- 保留 3600s 寿命兜底；
- 全量套件超时按高负载放宽：
  - ui_contract 300s
  - local_run/worktree/team 900s
  - team_aggregation 1200s
- 超时也写进度 end 行。

## 验证

模拟陈旧锁：

pid=999999

结果：

acquired = True
elapsed = 0.04s
stderr: removed stale lock pid=999999

版本号 2.11.163 → 2.11.164，缓存标记 2.11.164-lock-stale。
