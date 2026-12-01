# 第26轮：能力证据刷新 + MCP 协议 ASCII 化

## 全量能力评测（真实运行）

- self_repair_eval：875 passed / 1 skipped / 0 failed。
- perception_eval：6/6 = 1.0。
- safety_eval：10/10 = 1.0。
- reasoning_eval：8/8 = 1.0（1264ms / 292 tokens）。
- tool_router_eval：8/8 = 1.0。
- skill_retrieval_eval：8/8 = 1.0。
- agi_capability_matrix：12/12 = 1.000。

## MCP 修复

- 问题：MCP 协议响应 JSON 非 ASCII，GBK 环境 sa_facts 报编码错误。
- 修复：_reply 统一 ensure_ascii=True，协议层纯 ASCII（JSON \u 转义）。
- 配置：mcp_sa.json 增加 PYTHONUTF8=1。
- 验证：子进程 sa_facts（含 Unicode ↔）输出 ASCII、解析正常。
- 当前 DSH 内旧 MCP 进程未重启，sa_status 正常；sa_facts 需 DSH 重启后生效。

## Guard

- 只剩 app_restart_hot（本轮开发重启自造成）。
- 已停止重启，按 1h 窗口自然冷却（约 02:24 后清零）。
- 开放动作仅 ops:backup_password（人工门）。

## 状态

- App 2.16.340，health warnings=[]，余额 ¥18.15。
- 全套 926 passed / 1 skipped / 0 failed。