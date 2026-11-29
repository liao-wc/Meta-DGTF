# fast_plan 路径解析修复（Round 25，2026-11-29）

## 问题

```text
自主任务文本以“目标说明：读取 docs/...”开头时，
fast_plan 误把“目标说明：读取”当作文件路径，
导致 file_read 失败 exec_failed，目标重试 3 次。
```

## 根因

```text
1. 文件读取分支未校验路径形态；
2. 正则进行了双重转义，\\. 实际匹配“反斜杠+任意字符”。
```

## 修复

```text
1. 路径必须包含 / 或 \\ 或合法文件后缀；
2. 新增“读取 <path>”直接匹配（策略前缀场景）；
3. 修正 \\. → \\. 的转义为单层。
```

## 验证

```text
单测：test_fast_plan_policy_prefixed_read PASS
action_governor：15 passed

实机目标：R25读取文件2
status：done
attempts：1
planner_arm：deterministic
answer：已执行 file_read + App 2.16.146 文档内容
```