# App V2.11.100 发布说明

日期：2026-11-13
主题：多本地任务 Ticket 隔离修复

## 问题

多个本地任务共享 super-agent-main 时，状态轮询只取会话最后一条历史：

- 旧 ticket 的 final 被新任务覆盖；
- unified latest 可能回退到旧 id；
- ticket/outbox 与真实任务不一致。

## 修复

- 本地 history entry 增加 ticket_id；
- queued/running/最终记录均携带 ticket_id；
- _agent_local_chat_status 支持 ticket_id/task 精确匹配；
- unified status 按 latest ticket 读取对应 entry；
- recover 也按 ticket/task 匹配。

## 验收

super_agent_local_run_check.py 扩展为双任务：

- 任务 A：读取 README 并总结；
- 任务 B：执行 Write-Output 'multi-task-ok'；
- 检查：
  - 两个任务均 done；
  - latest 归属任务 B；
  - A/B ticket final 不同、互不覆盖；
  - worker_dir/result.json/outbox 正常。

## 验证结果

- 第一任务 10.9s 完成；
- 第二任务正常完成；
- latest = sa-9f85b815c2（任务 B）；
- multi_task.ticket_isolation = PASS；
- super_agent_runtime_check.py = PASS；
- super_agent_ui_contract_check.py = PASS；
- app_version_check.py：PASS（2.11.100）。
