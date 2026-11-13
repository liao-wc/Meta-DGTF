# App V2.11.103 发布说明

日期：2026-11-13
主题：Super Agent 全量验收门禁

## 新增

scripts/super_agent_full_check.py

顺序执行 8 套验收：

1. UI 契约
2. 运行时 API / Ticket / Outbox / Mandate / Metrics
3. 真实本地 DSH 任务 + 多任务隔离
4. Source webhook 安全
5. Outbox Webhook 端到端
6. GitHub 出站评论
7. 飞书入站与出站
8. 真实浏览器点击回归

## 验收结果

passed = 8
total = 8
ok = true

覆盖：

- 首屏点击 Super Agent 不立即切换；
- 发送后统一视图展开、两轮对话保留；
- 真实本地任务 10–20s 完成；
- Ticket/Worker/Outbox/Mandate/Metrics；
- GitHub/飞书/通用 webhook；
- 命令沙箱与审批重放；
- 浏览器截图。

版本号 2.11.102 → 2.11.103，缓存标记 2.11.103-full-acceptance。

## 使用

python scripts/super_agent_full_check.py

返回码 0 表示全量通过。
