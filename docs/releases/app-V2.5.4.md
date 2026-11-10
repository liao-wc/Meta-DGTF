# App 2.5.4（2026-11-10，PATCH · 质量路由）

## 主题

Super-Agent 简单任务本地、复杂任务远程。

## 改动

- _needs_remote_llm：长任务/关键词走 DeepSeek
- 简单任务继续本地，API 费用 0
- 复杂任务无 Key 时回落本地
- llm_source: local_simple / deepseek_complex / local_complex

## 验证

- App 测试 10 PASS
- 全检 / v2main UI E2E
- 版本一致性
