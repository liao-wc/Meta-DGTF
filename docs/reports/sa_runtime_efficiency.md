# SA 运行效率优化（2026-11-18）

## 目标

在不改变 11 层固定控制面的前提下，降低 Super Agent 每轮运行的额外开销，
尤其是“每次任务都先调用一次规划模型”的重复 LLM 往返。

## 优化点

1. 简单任务规划快路径
   - 文件：dgtf_super_agent/src/dgtf_arch/dynamic_orchestrator.py
   - answer 类（闲聊/日期/状态问答）直接走 deterministic answer fallback。
   - 简单只读（读取/查看/打开/read/list）直接走 deterministic fast_tool fallback。
   - 不再为这些任务额外调用规划模型；原文 reason/source 标记
     fast_path:deterministic、no_planner_simple_task，可审计。
2. 复杂任务计划缓存
   - action/research/qa 仍由模型规划，但同 root + task_class + cap + task 前缀
     的模型计划 TTL 300s 内复用，最多缓存 128 条。
   - 第二次同任务命中 model+cache，不重复付费。
3. 保留运行时优化器
   - optimize 仍会按 task_class/预算/在线统计修正计划，模型简单任务路径与
     原 optimizer 语义一致。

## 微基准

脚本：scripts/bench_sa_runtime.py（50ms 固定延迟假 LLM，放大一次模型往返）

结果文件：docs/reports/sa_runtime_efficiency.json

- 旧行为（简单任务强制一次规划模型）：额外约 50ms/次
- 现行为（answer 快路径）：规划调用 0 次，每任务仅 1 次回答调用
  - p50 71.94ms，p95 79.08ms
  - 若把旧规划往返计入：估算约 121.9ms p50 → 71.9ms，约 -41%
- 复杂任务计划缓存：
  - 第一次 51.13ms
  - 同任务第二次 0.05ms（model+cache）
  - 模型调用次数 1（两次 plan 合计）

## 验证

- test_dynamic_orchestrator_fastpath：3/3 PASS
- test_sa_core：4/4 PASS
- 全量 SA 单测：322/322 PASS（skipped=1）
- 六项 gap 聚合：8/8 PASS
- App 版本仍 2.15.4；fast_gate 37/0 待本轮最终复核

## 边界

- 微基准使用假 LLM 固定延迟，用于消除模型网络抖动；真实模型单次规划
  通常为数秒级，收益更大但仍受模型/网络影响。
- 复杂任务首次仍需模型规划；缓存只对 300s 内重复/同前缀任务生效，避免
  策略永久过期。
