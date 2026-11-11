# App 2.10.27

日期：2026-11-11
类型：PATCH

## 主题

任务队列自动 Worker。

## 改动

- 入队后自动启动 agent_queue_worker。
- 队列 API 返回 worker 状态。
- 修复项目根 dgtf_super_agent 导入路径。
- 队列卡住任务自动恢复继续生效。

## 验证

- 入队 1+1 自动完成 PASS
- 历史 queued 任务自动完成 PASS
- App 全量检查 PASS
