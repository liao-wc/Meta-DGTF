# 目标内两步执行（2026-11-28）

## 背景

目标要求“替换并确认”，但 planner 首步只选 file_read，
DNT 正确拦截为 pending（缺 L5），没有假完成。

## 修复

- action_governor 接管关键词补充：替换 / 替换为 / 改为 / 改成。
- 新增 _needs_followup：首步只读且任务要求写/改/运行时，允许第二步。
- 续步指令要求：优先 file_patch/shell，不用 file_write 整文件覆盖。

## 端到端

```text
目标：将 tmp/planner_goal.txt 里的 A 替换为 B，并确认替换后内容。
status：done
attempts：1
answer：已执行 shell：B
file：B
dnt_ok：true
observed：0,1,2,3,4,5,6,7,8,9,10（11/11）
```

## 之前

```text
首轮 file_read 只读 A
DNT pending，critical_missing=[5]
没有假完成
```

## 回归

```text
followup after read for replace  PASS
no followup for pure read        PASS
```