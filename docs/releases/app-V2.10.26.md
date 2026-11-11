# App 2.10.26

日期：2026-11-11
类型：PATCH

## 主题

DGTF 异步生产任务与 App 面板。

## 改动

- 新增 DGTF 后台生产任务 submit/status API。
- 新增 dgtf_engine_submit / dgtf_engine_status 工具。
- App DGTF 面板支持提交深度任务与查看任务状态。
- DGTF 任务产物路径回写。

## 验证

- DGTF 异步任务 rc=0 PASS
- App 全量检查 PASS
- Super Agent E2E PASS
- v2main UI E2E PASS
