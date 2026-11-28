# MCP 审批门语义修复（2026-11-29）

## 问题

```text
desktop_close / alt+f4 等破坏性动作被审批门暂停，
但 _sa 仍返回 ok=true，MCP 可能把它算成功。
```

## 修复

```text
sa_desktop_mcp._sa：
  识别 stop=approval_required / 已暂停执行 / 确认请回复
  → ok=false，并标记 approval_required=true
```

## 验证

```text
desktop_close 不存在的窗口XYZ：
  MCP 协议送达 ok=true
  工具输出 ok=false，approval_required=true，stop=approval_required

test_mcp_desktop：1 passed
```

## mcp_call 语义

```text
mcp_call 解析工具输出 JSON 的 ok
→ 审批暂停不会再被当作成功；DNT 也不会计入 substantive
```