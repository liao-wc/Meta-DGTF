# DGTF 1:1 原生架构 · Round 19-20 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优，并做真实场景迭代。

## 1. 默认 auto 接管（重大变更）

- native_policy 默认从 shadow 切到 **auto**：
  - 只读/研究任务优先 dgtf_native；
  - 写任务、带图、dry_run、显式 engine/prefer 仍不被劫持；
  - 熔断打开自动回退 kernel/backend；
  - DGTF_SA_NATIVE_POLICY=shadow/off 可一键回滚。
- 同步更新 full_power 与 engine takeover 门禁：deep 默认断言改为 dgtf_native。

## 2. 场景矩阵（离线 8/8）

新增 scripts/scenario_matrix.py：

| 场景 | 结果 |
|---|---|
| pure_chat 逐字 | PASS |
| write_not_native | PASS（engine=backend_chain） |
| shadow_no_exec | PASS（backend_chain + native_shadow） |
| auto_native | PASS（engine=dgtf_native） |
| ambiguous_publish | PASS（native + audit pass） |
| budget_blocked | PASS（budget_exhausted） |
| cache_hit | PASS（第二次 cached） |
| breaker_fallback | PASS（engine=kernel_engine） |

证据：docs/reports/scenario_matrix_r19.json
（脚本同时清理了 shadow 误入 kernel 引擎、ambiguous 触发 full_power 真实 LLM 的问题；8/8 全部无 API。）

## 3. 验证

- native 单测 21/21 PASS
- native 门禁 17/17 PASS
- SA 全量单测 272/272 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测 495/0（前轮）

注：默认 auto 后全量单测耗时从 ~60s 升到 ~109s（部分 deep 用例走 native/真实路径），仍需继续压缩/隔离 API 调用。

## 4. 仍差

| 缺口 | 现状 |
|---|---|
| 生产 parity | state 97.5%，1 包视图为空不可重放；jump_count 元数据 |
| 人工/双盲质量 | 模型评审位置偏差，不能替代人工 |
| 队列并发/App 本地路径 | 未做 |
| 真实场景矩阵 | 离线 8 类；真实 API 场景未扩到 12 类 |
| 性能 | 默认 auto 后需重新采样 P50/P95/费用 |

目标未完成，goal 继续 active。下一轮：生产 parity 可重放口径、真实场景 12 类扩样、队列并发。
