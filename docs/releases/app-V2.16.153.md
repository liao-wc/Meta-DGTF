# Meta-DGTF App V2.16.153

## 修正

- hybrid 链监督线程：`wb-chain-supervisor` → `sa-chain-supervisor`
- spawn 日志：`wb_chain_watchdog_spawn.log` → `sa_chain_watchdog_spawn.log`
- 环境变量优先 `DGTF_SA_WATCHDOG_STATE` / `DGTF_SA_SUPERVISOR_LOG`，
  旧 `DGTF_WB_*` 保留兼容

## 说明

`wb` 是历史 WorkBuddy 命名残留，不是 MCP 服务名；
MCP 服务始终是 `sa-desktop` / `sa-meta-dgtf` 等。

## 兼容
```text
旧日志/旧环境变量仍可读，不改接口字段。
```