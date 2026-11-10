# App 2.5.1（2026-11-10，PATCH · Super-Agent 成本优化）

## 主题

Super-Agent 面板改版 + LLM 缓存成本优化。

## 改动

- 侧边栏/面板统一为 Super-Agent
- LLM 内容寻址缓存，重复请求不消耗 API
- V2成本按钮：缓存条数/命中率/预计节省 tokens
- App 默认 v2main

## 验证

- Agent 测试 116 PASS
- App 测试 / 全检 / v2main UI E2E
- App 版本一致性
