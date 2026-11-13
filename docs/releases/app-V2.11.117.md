# App V2.11.117 发布说明

日期：2026-11-13
主题：全量 13 套验收稳定通过

## 改动

- super_agent_full_check.py 新增：
  - 每个验收前等待 App 就绪；
  - 连接重置、端口拒绝、空输出等瞬时故障自动重试最多两次；
  - 重试前后等待服务恢复；
  - 保留原有 13 套顺序与超时。
- 保留 2.11.116 的本地历史写锁与 Ticket 队列隔离。

## 验证结果

全量验收：

passed = 13
total = 13
ok = true

其中：

- 本地任务：37.8s / 独立第二任务完成；
- V2：workspace_evidence + grounded；
- 团队：children_done=3，统一输出“团队生产验收通过”；
- worktree：patch / cleanup / apply 全 PASS；
- 浏览器、路由、密钥、Source、Outbox、GitHub、飞书全部 PASS。

版本号 2.11.116 → 2.11.117，缓存标记 2.11.117-full-suite。
