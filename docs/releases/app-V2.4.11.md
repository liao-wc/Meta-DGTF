# App 2.4.11（2026-11-10，PATCH · 交互式 MCP Elicitation）

## 主题

MCP elicitation 从「自动拒绝提示」升级为 App 内可提交/拒绝。

## 改动

- App 显示 elicitation_required 表单输入。
- 提交 action=accept + content 回 runner stdin。
- 拒绝 action=decline。
- runner 仅在 DGTF_ELICIT_INTERACTIVE=1 时等待交互；CLI 仍自动拒绝。
- 真实 elicitation 交互 E2E：3 次 accept，status=done，tokens=35951。

## 验证

- App 版本一致性 PASS
- App 全量检查 PASS
- App Agent 9 PASS
- Super Agent E2E 8/8 PASS
- 真实 elicitation 交互 E2E PASS

## 回滚

- 移除交互表单，回退自动拒绝；缓存串回退 2.4.10。
