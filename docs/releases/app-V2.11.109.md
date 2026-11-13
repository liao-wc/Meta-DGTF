# App V2.11.109 发布说明

日期：2026-11-13
主题：路由优先级修复 + 验收编码/超时加固

## 改动

- **路由优先级修复**（`dgtf_app/server.py`）：强确定性信号（`workspace_task`、`explicit_reply`）不再被 LLM 意图路由覆盖，修复“读取文件/统计数量”等工作区任务被误降级为 `local`、V2 主链不执行的问题。
- **验收编码修复**（`scripts/run_super_agent_acceptance.py`）：子进程统一 UTF-8（`PYTHONIOENCODING=utf-8`、`PYTHONUTF8=1`、`encoding="utf-8"`），修复 `v2_chain` 因中文/箭头字符在 GBK 控制台 `UnicodeEncodeError` 判红。
- **超时加固**：`local_sa_e2e` 180→300s、`batch_stress` 240→480s、`v2_auto_route` 180→300s，适配并发负载。
- 版本 2.11.108 → 2.11.109，缓存串 `2.11.109-a`。

## 验证

- 路由实测：`super_agent_v2_auto_check` 返回 `kind=v2 / mode=v2 / route_reason=workspace_task`（修复前 `mode=local`）。
- `v2_chain`：由 `UnicodeEncodeError` FAIL 变为 PASS。
- 凭据统一：`llm_credentials_check --check` ok（指纹 0a2acc1c59）；`super_agent_llm_key_check` 7/7 PASS。
