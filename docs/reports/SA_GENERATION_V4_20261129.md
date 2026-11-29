# SA 工程代际 V4（2026-11-29）

## 代际
```text
generation：4
previous_generation：3
rollback：false
steps：gap_snapshot / failure_lessons / capability_snapshot 全 ok
gate：action_governor / playbook_coverage / playbook_check / mutual_watch 通过
```

## 本次能力改进
```text
新增执行前提案自修复 _repair_proposal：
  desktop_ui_* 缺 title 时，
  先从任务文本提取窗口名，提取不到再用当前前台窗口标题；
  修复后重新过手册校验，再执行；
  写审计 proposal_repair（why/rule/ok）。

实测：
  之前被拒绝的“调用 MCP 工具 sa-desktop.desktop_ui_get_text”，
  现在自动补前台 title 后成功执行，并闭环回读验证。
```

## 缺口（gen4 快照）
```text
preflight_errors：desktop_ui_get_text 缺少 title ×2（历史）
proposal_repairs_ok：1
proposal_repairs_fail：0
closed_loop_failed：[]
failed_reasons：exec_failed 33 / recovered_stale_failed 32 /
                plan_rejected 28 / contract_rejected 3 /
                optional_backend_empty 3
guard_anomalies：selenium_automation / bge_duplicate /
                external_automation_unresolved / evidence_stale
```

## 下一步候选
```text
1. plan_rejected 28：加规划失败后的受控 repair 重试
2. recovered_stale_failed 32：与真实业务失败分开统计
3. guard 的 selenium_automation / bge_duplicate /
   external_automation_unresolved 要做根因分诊
```

## 边界
```text
自动补 title 只在前台/任务可推断时执行；
推断不到仍拒绝，不猜窗口。
```