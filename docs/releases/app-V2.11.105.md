# App V2.11.105 发布说明

日期：2026-11-13
主题：Super Agent 统一路由决策器

## 改动

- 所有 Super Agent 任务先经过统一路由：
  - _super_agent_route_unified
- 统一决策对象：
  - intent
  - executor
  - source
  - reason
  - confidence
  - api_key_used
  - api_key_available
  - llm_error
- 融合原旁路：
  - quick_answer → executor=answer
  - app_action → executor=app_action
  - team / v2 / local → executor=team/v2/local
- 显式 mode 直接作为 executor，不再散落判断；
- auto 任务：
  - 保留 heuristic/local-model 路由；
  - 长任务调用 Super Agent 自己的 API key 做 LLM 语义路由；
- API key 来源：
  Super_Agent_API_KEY → DGTF_API_KEY → DEEPSEEK_API_KEY；
- key 不写入 route_decision，只返回 available/masked/env；
- LLM 决策缓存 60 秒，失败回退 heuristic；
- 新增接口：
  - POST /api/super_agent/route/preview
  - GET/POST /api/super_agent/route/config
- 新增验收：
  - scripts/super_agent_router_check.py
  - 全量验收从 9 套扩展为 10 套。
- 版本号 2.11.104 → 2.11.105，缓存标记 2.11.105-unified-router。

## 验证结果

统一路由验收：

- 寒暄 → answer / deterministic
- 打开工作台 → app_action
- 显式 local → local / explicit
- 显式 team → team / explicit
- Ticket route_decision 正确写入
- 长任务实测：
  - source=llm
  - api_key_used=true
  - executor=team 或 v2
- 全量验收：

passed = 10
total = 10
ok = true

## 注意

- LLM 路由会引入最多约 6 秒延迟，已有 60 秒缓存；可通过 route/config 关闭 llm_enabled。
- API key 仅从 .env / 环境变量读取，不在路由结果中返回。
