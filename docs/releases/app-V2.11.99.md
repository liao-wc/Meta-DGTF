# App V2.11.99 发布说明

日期：2026-11-13
主题：真实本地 DSH 执行端到端验收

## 问题

状态轮询把本地 run 显示为 done，但没有回写 unified_control：

- ticket 仍停留 running；
- result.json 有结果；
- Outbox 没有 result 记录；
- UI 与内部状态不一致。

## 修复

- /api/super_agent/unified/status 在检测到本地终态时：
  - 回写 unified_control；
  - 更新 ticket_stage（done/failed）；
  - 触发 ticket 终态与 Outbox result。

## 新增验收

- scripts/super_agent_local_run_check.py
- 提交真实任务：
  “请读取 README.md 并用一句话总结项目用途”
- 验证：
  - kind=local
  - status=done
  - final 非空
  - worker_dir 存在
  - result.json 存在
  - outbox status=sent

## 验证结果

local run check 全部 PASS：

- 耗时 16.1s
- final 正常
- worker_dir:
  dgtf_memory\super_agent_workers\sa-7f8ca46913
- result.json 存在
- outbox sent attempts=1

super_agent_runtime_check.py 继续 PASS
super_agent_ui_contract_check.py 继续 PASS
