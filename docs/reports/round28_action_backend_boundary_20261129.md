# Round 28 复制类任务边界（2026-11-29）

## 样本

```text
目标：R28复制文件
objective：把 docs/reports/SA_FINAL_ACCEPTANCE_20261129.md 复制到 tmp/r28_copy.md
```

## 结果

```text
status：pending（重启后 recovered）
attempts：1
last_error：RuntimeError: optional_backend_empty
planner_arm：无
tmp/r28_copy.md：不存在
```

## 原因

```text
App 自主 runner 把复制/总结类任务路由到 native 答案后端，
未进入 action_governor；
native 后端无主 LLM 时返回 optional_backend_empty。
```

## 边界
```text
云端 action planner 只有在任务被判定为动作类且未命中 fast_plan 时才启用；
复制/总结等任务当前被 native 答案后端拦截。
要覆盖这类任务，需要把 App 自主 runner 的动作分类扩展到复制/整理/分析，
或给 native 答案后端接主 LLM。
```