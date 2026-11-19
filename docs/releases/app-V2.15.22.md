# App V2.15.22（2026-11-19）

## 统一行动运行时
- 新增 ActionRuntime：LLM + 工具 + 行动 + 规则兜底统一入口。
- 精确句规则直出；模糊句 LLM tool calling；复合请求 linked 多动作。
- LLM 失败/非法工具/无候选 → 规则兜底或 fallback 普通 SA。
- 每个行动生成 trace_id，持久化 action_traces/*.json。
- ActionStats 记录 source/kind 成功率与延迟，动态参与候选评分。
- API：
  POST /api/sa/action/run
  GET  /api/sa/action/trace?trace_id=...

## 实测
- 打开SA面板 → rule / standalone
- 帮我把工作区切到SA面板那边 → llm / standalone
- 打开SA面板并刷新 → rule / linked / 2 actions

## 验证
- SA 全量 403/403
- App 自测见本轮