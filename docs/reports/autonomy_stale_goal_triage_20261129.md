# 自治过期目标分诊（2026-11-29）

## 背景

```text
policy/sensors 自主生成 3 个目标：
1. 修复 local_chain_degraded
2. 提交并固化工作区基线（git_dirty）
3. docs 报告一致性交叉校验
```

## 分诊依据

```text
1. local_chain：
   /api/health 显示 local_autonomy.by_design=true，
   checks.local_chain=true；
   local chain 为空是 DSH+远程设计形态，不是故障。
2. git_dirty：
   已手动 git commit 965d06b3 + b9684d9f，工作区已干净。
3. 报告交叉校验：
   多次尝试后 heartbeat 停滞、tick 卡在规划；
   清理以恢复系统稳定，记录为待改的 planner 超时问题。
```

## 结果

```text
goals：575 → 572
pending/active：0
App 已重启恢复。
```

## 后续真实问题
```text
自主目标若在 planner 阶段卡住，
会出现 active + heartbeat 不更新的悬挂状态；
需要给 planner 调用加硬超时，避免 tick 线程长期挂起。
```