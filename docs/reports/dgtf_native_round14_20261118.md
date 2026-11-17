# DGTF 1:1 原生架构 · Round 14 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优。

## 1. 性能第一批：native 结果缓存

- DGTFNativeEngine 增加结果缓存（复用 dgtf_arch.cache.AnswerCache）：
  - key = engine/model/task/route/control/policy/root；
  - TTL 1800s、max 300（沿用环境 DGTF_ANSWER_CACHE_TTL/MAX）；
  - 命中后返回缓存 out，meta.native.cached=true，不重复调用 LLM/检索；
  - 只缓存 ok 结果。
- 安全边界：
  - allow_web 或 native_retrieval 开启时**不缓存**（避免检索结果变化导致旧答案）；
  - ctx.native_cache=false 可强制关闭；
  - 只用于 native 引擎（oracle 正常只给只读/研究/显式 native）。
- 性能证据（SlowExecutor 每层 sleep 100ms 模拟 LLM）：
  - 首跑 550.36ms；缓存命中 1.67ms；相同答案；cache hit=1/miss=1。
  - 真实 LLM 一次约 32s，命中理论降到毫秒级（实际网络/进程开销另计）。
- 证据：docs/reports/native_cache_bench_r14.json

## 2. 验证

- native 单测 20/20 PASS（新增 cache hit）
- native 门禁 17/17 PASS
- SA 全量单测 268/268 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测 495/0（前轮）

## 3. 与目标新表述的关系

- 这是“复刻后性能优化”的第一批：重复只读请求可复用 native 结果，避免 30–40s 重跑。
- 1:1 仍差：默认接管、人工/双盲质量标签、生产样例口径、jump_count/1 份 state 差异。
- 缓存带来一致性风险（记忆/工作区变化不感知）；已用不缓存 allow_web/retrieval 和 TTL 兜底，后续需加工作区指纹。
- 更多性能项（证据缓存、队列并发、App 本地路径）待后续。

## 4. 仍差

| 缺口 | 现状 |
|---|---|
| 人工/双盲质量 | 模型评审位置偏差，不能替代人工 |
| 默认接管 | native_policy 默认 off |
| 缓存一致性 | 未纳入工作区/记忆指纹，仅 TTL |
| 生产样例口径 | answer_ready/closure 不统一 |
| jump_count/1 份 state | 未逐包解释 |
| 性能后续 | 证据缓存/并发/App 本地路径未做 |

目标未完成，goal 继续 active。
