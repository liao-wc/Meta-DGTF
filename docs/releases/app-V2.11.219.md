# App V2.11.219 发布说明

日期：2026-11-14
主题：显式 mode 跳过 LLM 意图路由（请求快速返回）

## 改动

- `dgtf_app/server.py` `_super_agent_unified_run`：当 payload 显式指定 `mode=local|team|v2` 时，直接采用该模式，**不再调用 LLM 意图路由**（除非 `force_route=true`）；
- 背景：`unified/run` 单请求此前固定跑一次 LLM 意图分类，负载下可达 10–40s，是 `timeline` 去重等请求超时的直接原因；
- 版本 2.11.218 → 2.11.219，缓存串 `2.11.219-a`。

## 验证

- `py_compile` 通过；待重启后复验 `mode=local` 请求返回时延（预期 <1s）。
