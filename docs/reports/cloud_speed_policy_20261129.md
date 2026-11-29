# speed 成本策略云端臂实测（2026-11-29）

## 环境

```text
App 进程环境：DGTF_HYBRID_COST_POLICY=speed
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
resolved_policy：speed
cost_policy：speed
hybrid_elapsed_ms：1627
usage：prompt 1193 / completion 58 / total 1251
cache：prompt_cache_hit_tokens 1024
```

## 意义
```text
speed 策略下，非快规划任务直接使用云端规划器，
一次成功、约 1.6s、命中缓存 1024 tokens；
证明 .env Key 与混合成本策略联动生效。
```