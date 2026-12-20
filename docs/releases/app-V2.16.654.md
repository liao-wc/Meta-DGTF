# App V2.16.654

## 修复：fast_local 快车道丢失 source_context，导致 github/feishu outbox 不交付

### 发现

抽跑 outbox 专项检查（`super_agent_github_outbound_check` / `super_agent_feishu_outbound_check`）：
- 任务改用确定性 `1+1=?` 后，`source.context` 为空 `{}`，github/feishu 通道收不到外发，
  `outbox.sent` 为 null；
- 根因：两条 fast_local 快车道（`_super_agent_unified_run_impl` 与 HTTP 入口内联快车道）
  构造 run 时没带 `source_context`（也没有 `source/actor`），而 outbox 交付依赖
  `source_context.repo / chat_id`。

### 修复

- `dgtf_app/server.py`：两处 fast_local run 统一补 `source`、`actor`、
  `source_context`（从 payload 原样带出，脱敏依赖既有 outbox 逻辑）；
  `_super_agent_unified_run_impl` 快车道与 HTTP 快车道一样走
  `_sa_bind_mandate + _total_store_sync_run`（webhook 走 _impl，之前完全不入 outbox）；
  `_total_store_sync_run` 入队后调用 `_outbox_ensure()`，重启后无需等 watchdog/health
  首次触发就能立即投递（专项检查曾见 pending 30s）。
- `scripts/super_agent_outbox_webhook_check.py` / `github_outbound_check.py` /
  `feishu_outbound_check.py`：验收任务从「你好」改为确定性 `1+1=?`，不再依赖自由文本模型。
- 清理被崩溃的 feishu 检查遗留的 `sources.json` 测试源（已恢复 `{"sources": []}`）。

### 验证

- outbox webhook / github / feishu 三项专项检查全绿；
- `fast_gate` 61/61；`selftest` 627/627；eval 10/10；
  SA runtime 29/30（唯一失败仍是外部 `GITHUB_TOKEN` 401 的 outbox.preflight）。

### 影响面 / 回滚

- 只给 fast_local run 补上下文字段，不改路由/答案；回滚需还原两处 run 构造与检查任务文本。
