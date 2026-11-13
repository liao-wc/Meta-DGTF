# App V2.11.156 发布说明

日期：2026-11-14
主题：按 run_id 轮询与团队来源确认

## 问题

统一视图轮询全局 latest：

- 并发任务出现时，当前轮次不再更新；
- 团队 sources/children_done 无法稳定展示。

## 修复

- 统一视图轮询改为：

  /api/super_agent/unified/status?run_id=<当前轮>

- 团队成功行保存 sources/children_done，状态接口返回真实数据。

## 验证

团队来源任务：

children_done = 1
sources = [{session_name: 子70, session_id: session-be3aa...}]
fallback = null
answer = 团队来源确认通过

浏览器真实验收：

turn2.preserved = PASS（turns=3, replies=2）
screenshot.saved = PASS（77012B）

版本号 2.11.155 → 2.11.156，缓存标记 2.11.156-run-poll-sources。
