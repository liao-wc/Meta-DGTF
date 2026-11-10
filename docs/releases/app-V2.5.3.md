# App 2.5.3（2026-11-10，PATCH · 整运行缓存）

## 主题

Super-Agent 相同任务整运行缓存，二次执行零模型调用。

## 改动

- RunCache(task/root/model/version)
- 缓存命中返回 cached=True
- 单任务 token 预算 DGTF_V2MAIN_BUDGET_TOKENS 默认30000
- V2成本显示整运行缓存

## 验证

- Agent 117 PASS
- App 测试/全检/UI E2E
- App 版本一致性
