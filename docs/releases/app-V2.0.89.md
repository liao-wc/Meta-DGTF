# App V2.0.89 发布说明（2026-11-01）

> 类型：PATCH（参数标签补齐）。引擎 V2.2.121 同发；零云 API。

## 变更

- dgtf_config.yaml 同步最优设置后新增的配置键，App 参数面板补齐中文标签：
  - api.local_llm.max_new_tokens / judge_max_new_tokens
  - api.circuit_breaker.enabled / fail_threshold / cooldown_sec
  - spiral.min_rounds_judgeable / _target / _layers
- 否则 App selftest「参数标签统一成 键（中文说明）」会判红（本轮实测捕获并修复）。

## 验收

App selftest 459/0；一键验收；e2e 18/18；app_version_check PASS。
