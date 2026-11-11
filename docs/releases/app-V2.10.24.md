# App 2.10.24

日期：2026-11-11
类型：PATCH

## 主题

DGTF 引擎工具与状态面板。

## 改动

- Super Agent 新增 dgtf_status / dgtf_artifact 工具。
- App 新增 /api/agent/dgtf/status。
- Super Agent 配置页新增 DGTF 引擎状态面板。
- DSH 新增 dsh_status / dsh_cancel 工具。
- 工具循环可读取 DGTF 引擎状态和产物库文件。

## 验证

- DGTF 状态 API PASS
- App 全量检查 PASS
- Super Agent E2E PASS
- v2main UI E2E PASS
