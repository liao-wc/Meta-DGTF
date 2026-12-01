# 新目标第5轮：复发自动重开

## 实现

- failure_reflection.on_recurrence：
  教训 → recurring；关联 active 技能 → candidate；写 failure_recurrences.jsonl。
- monitor_failure_lessons：
  检测到同类新失败时调用 on_recurrence，而非只改状态。
- 单测 test_recurrence_reopens_and_downgrades：
  test_failure_reflection.py 5 passed。

## 设计意图

- 防止“已 validated 的过期技能”继续被推荐。
- 复发即降级回 candidate，等待重新观察/验证。

## 当前数据

- 7 条教训 status=validated，checks=7，recurrence=0。
- skills total36 / active14 / candidate4。
- failure_recurrences.jsonl 尚无事件（无复发）。
- health warnings=[]。

## 发布

- 无 App 版本变更（脚本/模块层，autopilot 子进程自动加载）。