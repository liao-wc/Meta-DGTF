# auto/balanced 本地失败转云端（2026-11-29）

## 环境

```text
App 进程：DGTF_HYBRID_COST_POLICY=auto
API Key：.env / DEEPSEEK_API_KEY
```

## 目标

读取 docs/reports/SA_FINAL_ACCEPTANCE_20261129.md 并总结三条主线

## 结果

```text
status：done
attempts：1
planner_arm：cloud
planner_model：deepseek-chat
mode：local_first
resolved_policy：balanced
hybrid_elapsed_ms：23927
usage：prompt 1350 / completion 71 / total 1421
cache：prompt_cache_hit_tokens 1152
```

## 意义
```text
auto/balanced 下本地 planner 失败后，
同一目标自动回退云端并成功完成，
不再长时间卡死；成本约 1.4k tokens。
```