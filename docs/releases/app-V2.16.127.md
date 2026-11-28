# App V2.16.127（2026-11-28）

主题：纯本地硬门 —— hybrid 部署默认禁止云 API 回退，SA/引擎/LLM 全部落本地。

## 本版改动

- 新增 `dgtf_app/local_only.py`：`DGTF_ALLOW_CLOUD=1` 才允许云；hybrid 部署默认本地。
- `backend_router`：hybrid 下不再因深链路/fast/证据不足回退 cloud，直接返回 hybrid/local。
- SA backend registry：local-only 时只注册 actions/dry/engine/mission/planned_actions/local_hybrid；
  不注册 remote/dsh/deepseek_web/workbuddy 云后端。
- 新增 `LocalHybridBackend`：SA chat 按任务复杂度直连 Forge 4B / wackMall 35B。
- `llm_credentials` / SA `llm.py` / `external_api` / `isolated_worker` 的兜底 URL 不再落云。
- 全局兼容自检升级到 **16 项**（新增 local_only_guard）；最终验收同步。

## 验证

- `test_local_only_guard.py`：PASS（registry 无云后端；Forge 4B 回答 "2"）
- `hybrid_global_compat_check.py`：PASS 16/16
- SA local-only 架构实跑：`dgtf_arch.run` 简单题 ok、answer=2，registry 仅本地后端
- SA chat golden 32 / engine takeover / all capabilities / workbuddy / hybrid failover：PASS

## 兼容性

- App 2.16.126 → 2.16.127。
- 显式 `DGTF_ALLOW_CLOUD=1` 仍可恢复云（人工放行）。
