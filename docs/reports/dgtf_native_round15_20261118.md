# DGTF 1:1 原生架构 · Round 15 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优。

## 1. 缓存一致性（性能/正确性）

- Native 结果缓存 key 增加 workspace_fingerprint（cost_optimizer.workspace_fingerprint，最多 800 文件）：
  - 工作区文件变化 → key 变化 → 不命中旧答案；
  - 仍是 TTL 1800 + allow_web/retrieval 不缓存的边界。
- Evidence 检索缓存：
  - dgtf_native/evidence.py 使用 AnswerCache（TTL 600，max 200）；
  - 同一问题/max_results 第二次命中，status/rows 不变，cached=true；
  - 减少重复搜索 API（¥5/1000 次）与 1–3s 网络延迟。
- 测试：mock web_search，两次 retrieve 只调用 1 次；缓存命中标记正确。

## 2. 验证

- native 单测 21/21 PASS（新增 evidence cache）
- native 门禁 17/17 PASS
- SA 全量单测 269/269 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测 495/0（前轮）

## 3. 与目标新表述的关系

- “通用自主”需要缓存既快又不污染：工作区指纹 + TTL + 检索缓存是第一步。
- 1:1 仍差：默认接管、人工/双盲质量标签、生产样例口径、jump_count/1 份 state 差异。
- 性能后续：native 结果缓存已 550ms→1.67ms（模拟）；证据缓存已去重；队列并发/App 本地路径仍待。

## 4. 仍差

| 缺口 | 现状 |
|---|---|
| 人工/双盲质量 | 模型评审位置偏差，不能替代人工 |
| 默认接管 | native_policy 默认 off |
| 生产样例口径 | answer_ready/closure 不统一 |
| jump_count/1 份 state | 未逐包解释 |
| 性能后续 | 队列并发/App 本地路径未做 |

目标未完成，goal 继续 active。
