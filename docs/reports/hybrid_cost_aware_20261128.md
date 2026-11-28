# 成本感知混合选路（2026-11-28）

## 规则

```text
cloud 未配置            → 排除
prefer_cheap / 省钱模式 → 排除 cloud
max_tokens < 1000       → 排除 cloud
```

## 单测

```text
test_cheap_mode_blocks_cloud       PASS
test_low_token_budget_blocks_cloud PASS
hybrid tests：10 passed
```

## 真实 App 目标（省钱模式）

```text
目标：帮我读取 tmp/hybrid_local.txt 并说明内容
status：done
attempts：1
arms：engine, local, deterministic
budget：prefer_cheap=true，cloud_blocked=prefer_cheap
planner_arm：local
elapsed_ms：25180
```

## 意义

混合打法现在能按成本预算排除云端臂，
本地/确定性优先，成本可控。