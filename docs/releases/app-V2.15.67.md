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
