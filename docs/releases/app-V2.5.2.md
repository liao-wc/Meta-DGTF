# App 2.5.2（2026-11-10，PATCH · 本地模型优先）

## 主题

Super-Agent 默认本地模型优先，API 费用降为零。

## 改动

- v2main llm/auto 优先 127.0.0.1:8773 local
- 缓存命中继续复用
- V2成本显示本地可用/本地优先
- 可用 DGTF_V2MAIN_LOCAL_FIRST=0 关闭

## 验证

- Agent 116 PASS
- App 测试 / 全检 / UI E2E
- App 版本一致性
