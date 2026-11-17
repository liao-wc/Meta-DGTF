# DGTF 1:1 原生架构 · Round 38 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优，并做真实场景迭代。

## 1. 最终验收清零（关键里程碑）

新增两个真正的护栏自检，关闭历史遗留 2 个 FAIL：

- _mk_guard_fix_selftest.py：临时损坏 dgtf_app/server.py 的 guard 标记，
  断言 file_integrity 判红；恢复后断言判绿。
- _mk_fresh_selftest.py：临时篡改 docs/file_integrity_latest.json sha256，
  断言 --check-fresh 判红；恢复后断言判绿。

一键验收（--skip-service，47 steps）：

**FINAL ACCEPTANCE: PASS 38 / SKIP 9 / FAIL 0**

- 9 个 SKIP 全部带原因（服务型步骤 --skip-service / 历史包缺失）
- V2 tests PASS、fast_gate 37/37、SA 全链路 PASS、sa_perf/dgtf_native PASS
- 证据：docs/acceptance_latest.json
- README 与项目状态快照已同步为 PASS 38 / SKIP 9 / FAIL 0

## 2. 验证

- 最终验收：**38 PASS / 9 SKIP / 0 FAIL**
- fast_gate：**37/37 PASS**（同步 README 数字后复跑）
- SA 全量单测：280/280 PASS（skipped=1）
- native 单测 25/25、gate 4/4
- App 自测 495/0
- 纯对话 golden 32/32

## 3. 当前能力收口

- native 三平面/默认 auto/工具路由保护/缓存/预算/熔断/并发闸/审计反馈均已落地；
- App HTTP full_power native、只读工具 agent_loop、5 路并发 max2 稳定；
- 真实场景 15/15（含 1 预期负样本）、离线 13/13；
- 生产 parity 可重放 39/39 state 100%。

## 4. 仍差

| 缺口 | 现状 |
|---|---|
| 人工/双盲质量 | 模型评审位置偏差，未做人工标签 |
| 吞吐 vs 质量 | max2 可靠 95.5s；max3 更快但有审计失败 |
| native 单任务时延 | 24.7–28.6s，目标 ≤28s（边界） |
| 生产总 parity | 全量 40 包 97.5%（1 包视图空不可重放） |

目标未完成，goal 继续 active。
