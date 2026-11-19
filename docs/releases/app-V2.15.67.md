# App V2.15.67（2026-11-20）

## 源码合并审批角色
- 新增配置 sa_source_merge_approval（默认 false）。
- 开启后 merge_delivery 要求 approver/role，按 sa_approvers 校验。
- 交付面板新增审批人/角色输入，合并时提交。
- 合并记录写入 approver / approver_role。
- 单测：approval_required / role_mismatch / 正确审批合并 PASS。

## 验证
- source_delivery tests 23 PASS