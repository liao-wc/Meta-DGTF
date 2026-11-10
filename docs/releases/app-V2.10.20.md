# App 2.10.20

日期：2026-11-11
类型：PATCH

## 主题

Super Agent 自主调度与 DSH 当前会话后端。

## 改动

- Super Agent 自动选择 direct / workspace / local / remote / advanced / production / dsh_current 执行器。
- 新增自主调度决策面板与 /api/agent/autonomy。
- 新增 dsh_current 后端：App 任务交给当前 DSH 会话并轮询结果。
- 本地模型地址/模型下拉；远程 API 回落。
- 错误自动重试：MALFORMED_RESPONSE、timeout、invalid JSON 等。
- 保留长期记忆、自反馈、任务队列、DGTF 引擎复用。

## 验证

- App 全量检查 PASS
- Super Agent 对话框 E2E PASS
- v2main UI E2E PASS
- App 版本一致性 PASS

## 边界

- 生产引擎仍仅按需整跑。
- 高风险写/命令仍受权限门控。
