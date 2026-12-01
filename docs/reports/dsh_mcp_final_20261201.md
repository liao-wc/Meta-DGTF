# DSH/MCP 直证闭环 — 最终验收

时间：2026-12-01 18:12（Asia/Shanghai）

## 根因

1. desktop/headless 的 mcp-client 版本为 0.0.1-rc.1 / 0.2.2-rc.1，与 dsh 0.2.2-rc.5 不匹配。
2. profile patch 用普通 `- id: mcp-sa`，DSH 只按 id 覆盖已有条目，不会插入新插件，报 `entry mcp-sa not found`。

## 修复

- headless profile 安装 @deepseek-ai/dsh-mcp-client@0.2.2-rc.5。
- 改用正确 patch 语法：`- insert: - id: mcp-sa ...`。
- desktop patch 同步改为 insert 语法（备份保留）。
- mcp-sa stdio server：python -m dgtf_super_agent.src.sa_mcp_server。

## 直证证据

- headless 会话工具列表出现 mcp__sa__sa_status 等 MCP 工具。
- headless 实际调用：
  session-fb51e741…，tool/call seq18，tool/result seq19；
  isError=false，ok=true，facts_count=247。
- 当前 desktop GUI 会话直接调用：
  mcp__sa__sa_status 成功；mcp__sa__sa_next_actions 成功。
- gate：verified，direct_tool_proof=true。
- next_actions dsh_mcp_restart：done。
- 项目覆盖：21/21，external_blocked=[]，actionable_ratio=1.0。

## 附带修复

- sa_status 硬编码版本 2.16.71 → 动态读取 APP_VERSION（当前 2.16.295）。
- 新增 pending_actions / next_actions 字段。
- 单测 test_sa_mcp_status.py：1 passed。
- 说明：运行中的 MCP server 进程需下次 DSH 重启才会加载该修复；直证本身已成立。

## 系统验收

- App 2.16.295，health warnings=[]，余额 ¥16.47。
- 全量审计：65 项，0 fail。
- effective=12/12，native=12，active=12，all_owned_by_sa=true。
- pending=0，人工门=1，外部门=2。

## 结论

DSH/MCP 工具直证缺口已闭合，目标完成。