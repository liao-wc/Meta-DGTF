# App V2.16.128（2026-11-28）

主题：统一 Meta-DGTF 命名 —— WorkBuddy 只保留真实 WorkBuddy 工具，内部混合链/生态/守护全部改名。

## 本版改动

- `workbuddy_ecosystem.py` → `hybrid_ecosystem.py`；API `/api/self/hybrid_ecosystem`（旧 `/api/self/workbuddy_ecosystem` 404）。
- `wb_chain_supervisor.py` → `hybrid_chain_supervisor.py`；`workbuddy_chain_watchdog.py` → `hybrid_chain_watchdog.py`。
- `workbuddy_deploy.py` → `hybrid_deploy.py`；`workbuddy_chain_up.cmd` → `hybrid_chain_up.cmd`。
- 状态/日志：`hybrid_chain_mode.json`、`hybrid_chain_watchdog_state.json`、`hybrid_chain_watchdog.log`、`hybrid_chain_supervisor.log`。
- 环境变量：`DGTF_HYBRID_MODE_FILE` / `DGTF_HYBRID_DEPLOY`；旧 `DGTF_WORKBUDDY_*` 仍兼容读取。
- schema 改为 `hybrid_ecosystem_*` / `hybrid_chain_mode_v1`。
- 测试同步改名：`test_hybrid_ecosystem.py`、`test_hybrid_chain_watchdog.py`、
  `test_hybrid_chain_supervisor.py`、`test_hybrid_deploy_mode.py`。
- **保留 WorkBuddy 真工具/登录**：`workbuddy_skills`、`workbuddy_web/chat/tools`、`probe_wb_login`、UI 登录态。

## 迁移

- 已把旧 `workbuddy_chain_mode.json` / `workbuddy_chain_watchdog_state.json` 复制为 hybrid 新文件。
- App/新 watchdog 已切新路径；旧路由 404、新路由 200。

## 验证

- 改名后套件全 PASS：hybrid ecosystem/watchdog/supervisor/deploy/local-only/hybrid chain。
- `hybrid_global_compat_check` 16/16 PASS。
- 四行冒烟 4/4；基础模型 8/8；FINAL ACCEPTANCE 5 步 PASS。

## 兼容性

- App 2.16.127 → 2.16.128。
- 真实 WorkBuddy 工具命名/登录态不变。
