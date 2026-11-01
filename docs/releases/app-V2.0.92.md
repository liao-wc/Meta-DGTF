# App V2.0.92 发布说明（2026-11-01）

> 类型：PATCH（profile 预设配置继承修复）。引擎 V2.2.123 不变；零云 API。

## 问题

App 选择调度 profile/preset 时，原实现把 `configs/<preset>.yaml` 直接作为 `--config` 传给引擎；
引擎只把它深合并到 DEFAULT_CONFIG ⇒ `dgtf_config.yaml` 的最优项（api.timeout=300、失败熔断、
api.local_llm、web_search）在 profile 运行中全部丢失（道生专属模式等均受影响）。

## 修复

- 新增 `params.build_profile_config()`：preset 作为覆盖层叠到**生效主配置**（dgtf_config + user）上；
  preset 显式写的键一律保留（实验 preset 的 parallel/rounds/cost_profile 语义不变）；
  仅当 preset 缺以下基础设施键时用主配置补齐：api.timeout / max_retries / retry_backoff /
  json_repair / circuit_breaker / local_llm / web_search.enabled|backend|api_key_env。
- `engine_runner.start_task`：profile 分支改用合并后的临时配置（失败回退原 preset）。
- App selftest 新增判别：道生专属模式 preset 合并后 timeout=300（继承）且 parallel=B（preset 保留）。

## 验证

App selftest **460/0**；fast_gate 28/28；一键验收见最新证据；app_version_check PASS。
