# 执行计划与预览同源

时间：2026-11-12 19:05 CST

## 改动

- 队列执行前调用 `orchestration.plan()`；
- 计划写入队列行与结果；
- 调度台元信息显示 `plan 6步`；
- 预览与真实执行使用同一架构契约。

## 实测

    queue_id: dshq-3579718b74b3
    status: done
    plan.schema: meta_dgtf.super_agent.orchestration.v1
    plan.parallel: true
    plan.steps:
      govern
      dispatch_parallel
      collect
      unify
      learn
      restore_main
    children: 子1 / 子2 / 子3
    elapsed_s: 34.0

## 门禁

orchestration tests：3/3 PASS
app_version_check：PASS
app_full_check：PASS
file_integrity_check：bad=0