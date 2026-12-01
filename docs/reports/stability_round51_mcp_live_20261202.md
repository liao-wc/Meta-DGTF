# 第51轮：MCP 直证恢复（不重启 DSH）

## 问题

- DSH 当前 MCP 仍是旧进程：
  sa_status 中文乱码、sa_facts 报 GBK 编码错误。
- 源码 ensure_ascii + configs/mcp_sa.json UTF-8 已修复，但旧进程未加载。

## 根因与修复

- 根因：MCP 子进程 PID1984 是旧环境启动（无 UTF-8 env）。
- 处理：仅终止旧 MCP 子进程；DSH 自动重生新子进程 PID24380。
- 未重启 DSH、未重启 App。

## 真实验证

- sa_status：中文路径正常显示（无 GBK 替换）。
- sa_facts：返回 ok=true 与完整 facts（不再 GBK 报错）。
- verify_sa_mcp_gate.py：
  {"ok":true,"status":"verified","direct_tool_proof":true}
- 回执：dgtf_memory/dsh_mcp_restart_verified.json。

## 状态

- App 2.16.358，health warnings=[]，余额 ¥12.68。
- pending_proposals=0；guard project_ok=True（仅 app_flapping 低风险）。