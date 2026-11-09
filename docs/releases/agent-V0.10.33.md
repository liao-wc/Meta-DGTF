# Agent V0.10.33（2026-11-10）

## 主题

Agent V0.10.33：MCP Sampling/Elicitation、只读工具裁剪、质量门禁修复。

## 改动

- MCP Sampling：服务端 sampling/createMessage → LLM 回调 → 返回 assistant 文本。
- MCP Elicitation：服务端 elicitation/create → 回调或安全拒绝。
- Runner 接入真实 MCP sampling/elicitation 回调。
- 只读模式裁剪 20 个写/执行工具 spec（78→58）。
- 写门禁只对写意图任务生效。
- 复核门禁改为明确负向结论判定。
- 浏览器 wait/select/upload/download/html。
- 下载 changed 记录 size/mime，App 显示图标/预览/复制路径。

## 验证

- Agent 97 PASS
- 真实 v2 质量评测 5/5
- 真实 MCP Sampling/Elicitation 服务端 E2E PASS
- 确定性评测 22/22
- App E2E 8/8、审批 4/4、回放 3/3
- 512 会话并发 PASS
- 只读 spec 裁剪 token -22.5%

## 回滚

按 V0.10.32 tag 回退；MCP sampling/elicitation 可通过不传回调降级为明确错误/安全拒绝。
