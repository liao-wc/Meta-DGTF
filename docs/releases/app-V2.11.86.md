# App V2.11.86 发布说明

日期：2026-11-13
主题：Super Agent UI 契约自动化

## 改动

- 新增 scripts/super_agent_ui_contract_check.py；
- 校验：
  - 关键 DOM id 存在；
  - 无重复 id；
  - 配置页统一执行控件已移除；
  - 配置页三类视图已隐藏；
  - app.js 关键函数存在；
  - CSS 关键类存在；
  - runlog 头部恢复规则未被隐藏 CSS 覆盖；
  - health/status/tickets/mandates/metrics/outbox/channels/sources 接口可用。
- 版本号 2.11.85 → 2.11.86，缓存标记 2.11.86-ui-contract。

## 验证

super_agent_ui_contract_check.py 全部 PASS：

- dom.required_ids
- dom.no_duplicate_ids
- config.unified_execution_removed
- config.views_hidden
- js.required_functions
- css.required_classes
- css.header_restored
- api.endpoints（8 个接口全部 ok）
