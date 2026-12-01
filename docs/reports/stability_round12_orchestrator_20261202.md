# 第12轮：SA 总调度决策层

## 目标

有 remote 时先由模型思考路由/工具，再决定：chat 直连、local_tool 本地工具、
task 交给 DSH 执行；规则作为安全兜底。

## 实现

- 新增 dgtf_super_agent/src/sa_orchestrator.py：
  - 规则路由：local_tool / chat / task。
  - remote 规划（英文单词分类，≤10s）：成功则采用远程路由；
    失败/超时回退规则。
  - 安全约束：规则判 task 时绝不降级为 chat。
  - 决策日志 dgtf_memory/orchestrator_decisions.jsonl。
  - GET /api/agent/orchestrator/status 可查最近决策。
- App worker 前置决策层：
  - route=chat → sa_direct remote 并行；
  - route=local_tool → sa_tool/local_fs；
  - route=task → 计划注入 DSH prompt。

## 实测

- 总调度日志真实记录：
  route=task / planner=rule（remote 中文路由超时兜底）；
  route=chat / planner=rule（短对话不额外等规划）。
- 纯对话：sa_direct/remote，remote worker ~1.3s。
- 任务：「运行 python -c print(1+1) 并只回答数字」→
  executor=dsh，94.8s，结果 2（正确）。
- 本地工具：「读取 README 第一行标题」→ sa_tool/local_fs 5.4s。
- fast_gate 42/42 PASS；health warnings=[]；
- 新增 orchestrator 测试 3 passed；对话测试 9 passed；
  上一轮全套 900 passed / 0 failed。
- App 2.16.317，余额 ¥21.17。

## 已知限制

- deepseek-flash 对中文 JSON/分类指令思考 8–15s，远程路由常超时；
  当前采用规则兜底，DSH 内部仍由 remote 模型自行规划工具。
- 下一步：英文/结构化路由再优化，或改用更快的 planner 后端。