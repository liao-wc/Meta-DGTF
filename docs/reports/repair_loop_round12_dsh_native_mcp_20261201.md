# 续作第12轮：DSH 原生链路与 MCP 直证边界

## 原生调用

- backend=DSH 真实调用：
  MS=9323，ok=true，answer=DSH_NATIVE_OK，cost=2。
- 说明 DSH 原生执行链路可用。

## 新 GUI 会话

- /api/dsh/sessions/new 仍返回 502 dsh_rpc_busy（当前会话占用）。

## 隔离 DSH 会话直证

- 会话：session-c1671a44-02cd-4647-a278-1d223f1e5061。
- mode=headless-cli-fallback。
- zstd 解码：6 帧，35,271 字节。
- 工具名 25 个（harness 工具）。
- 搜索 sa_status / mcp-sa / mcp__sa：全部未命中。

## 结论

- backend_native_available=12/12 表示执行链路可用。
- 不等于 DSH 会话加载了 sa_* MCP 工具；MCP 直证仍缺失。
- dsh_mcp 门保持外部/直证缺口，不虚报。