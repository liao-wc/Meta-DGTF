# 稳定性闭环 — 第6轮：门禁锁自愈与快照同步修复

## 真实问题

1. fast_gate 被死进程遗留锁判 BUSY
   - 旧逻辑 120s 内一律视为持锁者存活。
   - 修复：创建>1s 后直接校验 PID 活性，死锁立即清理。
2. snapshot_numbers 永不同步
   - sync 只匹配「V2 全量」，实际快照行是「V2 测试」。
   - 修复：同时支持 V2 测试 / V2 全量 / 正文行，写 passed/files/checks/SKIP。

## 验证

- snapshot 审计：23/23 PASS，fail=0。
- file_integrity fresh：通过。
- fast_gate：42/42 PASS，failed=[]。
- health warnings=[]。
- 余额 ¥8.23。

## 进行中

- 完整 final_acceptance 已用修复后的流程重跑（后台）。
- guard 剩余 low/med：external_automation_action、旧快照 evidence_failed/stale，
  下一轮守护周期会按新证据重算。