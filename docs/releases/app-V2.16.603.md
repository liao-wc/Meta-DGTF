# Meta-DGTF App V2.16.603

## 内容

- 外部投递双入口修复：顶部 `agent-outbox-open` 与自主面板 `sa-autonomy-outbox` 现在都接到 `openSheet('view-outbox')`（此前面板按钮无绑定，点了没反应）；
- App 自检判据重锚（`dgtf_app/selftest.py`）：
  - 4 个状态容器（`sa-jobs-status` / `sa-wf-jobs` / `sa-dsh-reuse-status` / `dgtf-agent-dsh-takeover-toggle`）在 28f2f32c（2.16.593「remove 9 redundant blocks」）从 html 删除，后端接口与前端取数仍在 ⇒ 断言改为守「接口 + 前端取数」，不再要求已删 DOM；
  - 侧栏「状态同步：HH:MM」提示已在 cd17774b 移除 ⇒ 断言只守「事件刷新」语义；
  - `backend_router` 证据门夹具不再写死 `2026-11-02`（跑到第 31 天自己变红），改为「昨天」动态生成；
  - 生效值判据补齐引擎侧 `USER_CFG` 注入：合并单源已迁到 `dgtf_engine.sa.params.engine_flat`，只改 App 侧变量会读到真用户配置 ⇒ 假红。
- 结果：app_selftest **627/627**（此前 620/7）。

## 门禁

- `fast_gate.py` 43/43；`scripts/run_v2_tests.py` 79/79。

## 遗留（未改判据、待决定）

- 上述 4 个状态显示块是否要在新版 SA 页面恢复（当前只有接口与取数，无 DOM 展示）。
