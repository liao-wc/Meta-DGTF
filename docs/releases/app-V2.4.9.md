# App 2.4.9（2026-11-10，PATCH · MCP Elicitation 提示）

## 主题

MCP 服务端请求输入时，App 显示请求内容与自动拒绝状态。

## 改动

- 新增 elicitation 事件渲染。
- 浏览器通知 + runlog 提示「已自动拒绝」。
- 为后续交互式批准/表单留出事件入口。

## 验证

- App 版本一致性 PASS
- App 全量检查 PASS
- App Agent 9 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除 elicitation 提示；缓存串回退 2.4.8。
