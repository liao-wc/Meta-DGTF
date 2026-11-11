# App 2.10.31

日期：2026-11-11
类型：PATCH

## 主题

Supervisor 自动守护队列/自主任务 Worker。

## 改动

- App 启动 Supervisor 后台线程。
- 队列有 pending 时自动拉起 queue worker。
- 自主任务 queued/running 时自动拉起 mission worker。
- Worker 被杀死后可自动恢复。
- App 任务/自主任务面板继续可用。

## 验证

- 杀死 mission worker 后创建 queued 任务。
- Supervisor 自动重启 Worker。
- 任务自动执行完成：1+1=2。
- App 全量检查 PASS。
