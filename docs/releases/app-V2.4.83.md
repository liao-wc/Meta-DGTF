# App 2.4.83（2026-11-10，PATCH · 独立 V2 主链接入）

## 主题

App 接入独立 Super-Agent V2 主链，不依赖 DGTF V2 生产引擎。

## 改动

- agent_console.v2main_run
- POST /api/agent/v2main/run
- App「V2主链」按钮
- 使用 meta_dgtf_agent.v2_chain_runner + WorkspaceTools
- 结果落盘 runs/v2main/<run_id>.json

## 验证

- 独立 V2 主链 API PASS
- App 版本一致性 PASS
- E2E 8/8 PASS

## 回滚

- 移除按钮/路由；缓存串回退 2.4.82。
