# 云端答案回退（Round 29，2026-11-29）

## 已实现

```text
1. sa_core._cloud_answer_result：
   用 .env DEEPSEEK_API_KEY 回答总结/问答任务；
   任务带真实文件路径时，把正文片段（≤12000 字）一并送云端。
2. sa_core.run_core 在无主 LLM 时调用该回退。
3. autonomy runner：总结/分析类目标直接走云端答案（未完成实机验证）。
```

## 单测/探针

```text
任务：总结 docs/reports/SA_FINAL_ACCEPTANCE_20261129.md 的三条主线
结果：ok=true，backend=cloud_answer，model=deepseek-chat
答案：三条主线（本地接管与 MCP、……）
```

## 未闭环

```text
自主目标 R29总结报告 / R29总结报告2 仍卡 active，
未在生产 tick 中跑通；本轮已清理卡住样本。
下一步需要定位 autonomy runner 的实际执行路径与阻塞点。
```

## 边界
```text
云端答案回退只在无主 LLM 时启用；
不替代 action planner。
```