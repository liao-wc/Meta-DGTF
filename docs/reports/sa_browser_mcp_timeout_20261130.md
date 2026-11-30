# 共享浏览器 MCP 挂起排查（Round 112，2026-11-30）

## 排查
```text
1. 直接 browser_mcp.goto：秒级成功，DOM/close_tab 正常；
   说明浏览器层本身不是根因。
2. 共享 SA MCP 的 sa_browser_goto：
   本次实测 START 435ms，CALL 767ms，成功打开 Example Domain。
   之前 60s 挂起未能复现，怀疑是残留 Edge/browser MCP 会话竞争。
```

## 加固
```text
sa_mcp_server 对所有 sa_browser_* 工具加 20s 硬超时：
  超时返回 tool_timeout + 重启提示，
  不再让 MCP 客户端无限等待。
```

## 清理
```text
browser_mcp tabs_list=[]；无残留标签页；
无 Office 进程；普通模式未动。
```

## 当前
```text
App：2.16.174
warnings：[]
时间：08:20
```