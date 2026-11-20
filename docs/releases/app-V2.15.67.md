# App V2.15.67（2026-11-20）

## 源码合并审批角色
- 新增配置 sa_source_merge_approval（默认 false）。
- 开启后 merge_delivery 要求 approver/role，按 sa_approvers 校验。
- 交付面板新增审批人/角色输入，合并时提交。
- 合并记录写入 approver / approver_role。
- 单测：approval_required / role_mismatch / 正确审批合并 PASS。

## 验证
- source_delivery tests 23 PASS
## 源码合并审批角色实机（补充）
- 临时配置 sa_source_merge_approval=true，sa_approvers={alice: owner}。
- 无审批人 → approval_required。
- 角色错误 → role_mismatch。
- alice/owner → merged=True，主文件存在，交付记录 approver=alice / role=owner。
- 配置已恢复。
- 证据：docs/reports/merge_approval_20261120.json

## 128 步 30 分钟级 Soak + supervisor 保护（补充）
- 首次 128 步执行到 step 34 时 App 被外部 supervisor 重启，任务中断。
- 根因：健康探测失败 18 tick 后 supervisor 杀 App，长任务线程随之丢失。
- 修复：长任务进度 180s 内有更新时，supervisor 不杀 App，defer kill。
- 单测探针：active_now=True / active_stale=False / active_done=False。
- 重启 supervisor 后，从 step 34 续跑至 128/128 done，1373.5s（22.9min）。
- 证据：docs/reports/long_task_soak_128_resumed_20261120.json

## LLM 安全规划器（补充）
- 新增「智能规划长任务」：LLM 生成 steps JSON，严格校验后执行。
- 校验：最多 8 步；op 白名单；路径白名单；禁止 .. / 密钥；test target 白名单；write 仅 tmp/docs。
- 非法计划拒绝执行（plan_invalid / invalid_steps）。
- 实机：LLM 规划 3 步 → 长任务完成 3/3，文件 PLAN_DIALOG_OK。
- 单测：validator 拒绝 shell/越界路径/越界 test；合法计划通过。
- 证据：docs/reports/dialog_llm_planner_20261120.json、docs/ui_dialog_llm_planner.png
