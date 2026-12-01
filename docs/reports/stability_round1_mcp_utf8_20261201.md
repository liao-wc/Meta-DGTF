# 稳定性闭环 — 第1轮：MCP stdio UTF-8

## 真实问题

- 当前会话调用 mcp__sa__sa_memory_search 中文 query 时，服务端 tokens/results 乱码。
- 根因：sa_mcp_server 使用 sys.stdin/stdout 默认系统编码；
  MCP stdio JSON-RPC 规范要求 UTF-8。

## 修复

- main() 启动时对 stdin/stdout/stderr reconfigure(encoding='utf-8', errors='replace')。
- 仅改协议层，不动业务逻辑。

## 验证

- 修复前：test_mcp_stdio_utf8 失败。
- 修复后：1 passed。
- 子进程协议往返：
  query 原样保留；
  tokens 含“内存”；
  top result = hardware.memory，score=51。
- 教训 lesson-968cf4afc83d40e0 → validated。
- 技能 skill-7f157d4d9c → active。

## 系统状态

- App 2.16.295，health warnings=[]。
- 能力矩阵 12/12 = 1.000。
- 余额 ¥11.72。

## 待处理

- 运行中的 MCP server 进程仍是旧代码，需下次 DSH 重启后加载 UTF-8 修复；
  子进程协议测试已证明新代码正确。