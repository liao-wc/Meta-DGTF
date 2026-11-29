# 空转目标快速拒绝（Round 21，2026-11-29）

## 问题

```text
目标：验证证据先行重试（无具体动作）
planner 将其扩写成 shell git status 并执行，
goal 被误判 done，造成空转证据污染。
```

## 修复

```text
1. action_governor 增加 is_air_spin_text：
   含 证据先行重试/补证提示/重试提示/重试策略
   且没有运行/读取/写入/调用等动作词 → 空转。
2. autonomy loop 在 start 前用原始 title+objective 判定：
   空转目标直接 start + finish(failed, air_spin_rejected)，
   不交给 planner。
```

## 验证

```text
单测：test_air_spin_detection PASS
action_governor：14 passed

实机目标：空转拒绝验证2
status：failed
attempts：1
last_error：air_spin_rejected
```

## 意义
```text
重试提示不再被 planner 扩写成无关命令，
evidence_first 的低质量样本会快速失败而非污染 done 统计。
```