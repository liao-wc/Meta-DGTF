# cloud 执行臂真实调用（2026-11-28）

## 配置

```text
云端 key：DEEPSEEK_API_KEY 已存在
默认 base：https://api.deepseek.com/v1
默认模型：deepseek-chat
开关：DGTF_PLANNER_PREFER_CLOUD=1
```

## 单次直接调用

```text
elapsed：1.0s
tool：file_read
planner_arm：cloud
```

## 真实 App 自主目标

```text
目标：帮我读取 tmp/hybrid_local.txt 并说明内容
status：done，attempts：1
planner_arm：cloud
hybrid_mode：engine_first
elapsed_ms：1679
answer：file_read B + [继续第二步] shell B
```

## 统计

```text
planner_arms：deterministic 9/8，local 1/1，cloud 1/1
```

## 结论

cloud 不再只是候选臂：已有真实调用、真实延迟与成功率读数。