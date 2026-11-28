# cloud 臂 token 成本读数（2026-11-28）

## 真实目标

```text
目标：帮我读取 tmp/hybrid_local.txt 并说明内容
status：done，attempts：1
planner_arm：cloud
planner_model：deepseek-chat
elapsed_ms：1558
```

## token 用量

```text
prompt_tokens：973
completion_tokens：48
total_tokens：1021
prompt_cache_hit_tokens：768
prompt_cache_miss_tokens：205
```

## planner 臂统计

```text
deterministic：runs 13，done 12，tokens 0
local：runs 1，done 1，tokens 0（本地无 token 计费）
cloud：runs 2，done 2，tokens 1021，avg_tokens 510.5
```

## 意义

混合系统成本现在可量化：确定性/本地为0 token，云端按真实 usage 计费。