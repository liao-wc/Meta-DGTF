# App V2.16.129（2026-11-28）

主题：三车道 hybrid —— 本地 + 外部工具 + 云 API 全部参与，本地优先；local-only 改为显式模式。

## 本版改动

- 默认 hybrid **不再强制 local-only**：本地 LLM/SA、外部工具（WorkBuddy/DSH/网页）、云 API 三车道并存。
- 新增部署字段：`cloud_enabled` / `external_enabled` / `local_only` / `llm_lane`。
- 新增环境开关：`DGTF_DISABLE_CLOUD` / `DGTF_DISABLE_EXTERNAL` / `DGTF_LLM_LANE` / `DGTF_LOCAL_ONLY`。
- SA registry：hybrid 下默认注册 `local_hybrid` + `remote` + `dsh` + `workbuddy_*` + `deepseek_web`；
  本地 `LocalHybridBackend` 质量档 4，优先承接 chat。
- 云车道：`DGTF_LLM_LANE=cloud` 时 `llm_credentials` 返回 `remote_base_url` / `deepseek-chat`。
- 纯本地硬门：`DGTF_LOCAL_ONLY=1` 仍只注册本地后端（可复现）。
- 全局兼容自检 `local_only_guard` → `three_lane_hybrid`（16 项保持）。

## 验证

- `test_hybrid_all_lanes.py`：PASS（三车道共存、云/外部开关、cloud lane、local_hybrid answer=2）
- `test_local_only_guard.py`：PASS（显式 local-only 仍可用）
- SA chat golden 32 / engine takeover / hybrid ecosystem / deploy：PASS
- `hybrid_global_compat_check`：PASS 16/16
- 基础模型 8/8、四行冒烟 4/4、FINAL ACCEPTANCE 5 步 PASS（待最终复跑）

## 兼容性

- App 2.16.128 → 2.16.129。
- 真实 WorkBuddy 工具/登录命名不变。
- legacy 行为不变；hybrid 默认从 local-only 改为三车道。
