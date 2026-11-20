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
