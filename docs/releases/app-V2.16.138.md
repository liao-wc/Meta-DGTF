# App V2.16.138（2026-11-28）

## DNT 控制面接口
- 新增 POST /api/dnt/plan：纯函数返回 DNT trace / state / support / phase prompt。
- SA 可把任务+证据交给 DNT 做可核验判定，不调用 LLM、不写状态。
- 为 autonomy 验证/规划/新颖性停机提供统一入口。