# App V2.15.3（2026-11-18）

## 变更

- SA 运行时动态编排：
  - 模型选择 mode/layers/tools/backends
  - 任务类优化：answer/read/action/research
  - 候选计划评分 est_ms/quality/score
  - 小预算降级
- DAG 独立就绪节点并行执行，记录 parallel_batches/parallel_nodes。
- App 自主面板显示运行时统计（mode/n/ok/fail/avg_ms）。
- 修复 browser download 测试抖动。

## 验证

- SA 单测 322/322 PASS（skipped=1）
- App 自测 495/0 PASS
- fast_gate 37/37 PASS

## 静态资源

缓存标签 v2.15.3。
