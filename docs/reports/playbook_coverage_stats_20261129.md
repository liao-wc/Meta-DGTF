# 手册覆盖与预检统计（Round 69，2026-11-29）

## 覆盖
```text
playbook 条目：31
desktop MCP 工具：20
missing：[]
duplicates：[]
empty purpose/examples：[]
覆盖测试：1 passed
```

## 预检审计统计
```text
preflight_total：41
ok：40
rejected：1
reject_rate：2.44%
```

## 新增
```text
scripts/tool_playbook_check.py：强制检查每个桌面工具都有手册条目
scripts/audit_playbook_stats.py：统计预检次数/拒绝率/规则使用
dgtf_super_agent/tests/test_tool_playbook_coverage.py：pytest 覆盖门
```

## 意义
```text
手册不再靠自觉维护；
漏掉工具或空条目会直接测试失败；
预检拒绝率可观测，能发现规划器乱造参数。
```