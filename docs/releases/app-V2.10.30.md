# App 2.10.30

日期：2026-11-11
类型：PATCH

## 主题

目标级完全自主任务。

## 改动

- 新增持久化 mission 任务。
- 新增 mission_worker 后台执行器。
- 目标创建后自动启动 Worker。
- 失败自动重试，最多 max_attempts。
- App 新增自主任务输入、状态列表、刷新。
- 新增 /api/agent/missions API。

## 验证

- 目标“1+1等于几”自动创建、自动执行、自动完成。
- 结果：1 + 1 = 2。
- App 全量检查 PASS。
