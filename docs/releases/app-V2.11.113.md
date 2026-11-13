# App V2.11.113 发布说明

日期：2026-11-13
主题：显式口令持久化 + 本地并发槽泄漏自愈

## 改动

- 服务启动时，无论显式 --token、环境变量还是随机口令，都写入：
  dgtf_memory/.access_token
- 修复 supervisor 启动时带 --token 但 token 文件仍是旧值，导致重启后接口 401；
- watchdog 自愈：
  - 当无活跃/排队本地任务但信号量仍被占用时，重建本地并发槽；
  - 等待槽位的任务最长等待从 900s 降到 60s，避免永久卡死。
- 长任务验收等待放宽：
  - local/worktree 轮询到 90/100 轮；
  - 全量脚本 local/worktree 超时到 700s。
- 版本号 2.11.112 → 2.11.113，缓存标记 2.11.113-slots-token。

## 验证

- 服务重启后 .access_token 与进程口令一致，/api/health 返回 2.11.113；
- worktree 验收 PASS（patch/cleanup/apply）；
- V2 证据型回答 PASS（workspace_evidence + grounded）；
- 浏览器 PASS；
- 本地长任务在并发 Agent 环境下仍有时延，但槽位泄漏已可自愈；
- 全量 13 套仍受同仓库并发任务覆盖 latest 影响，需在单实例/单操作者环境复跑。
