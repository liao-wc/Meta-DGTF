# DGTF 1:1 原生架构 · Round 27 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优，并做真实场景迭代。

## 1. App HTTP native 根因定位与修复

根因：App 全局预算（kernel/remote 口径）小于 native 五层所需 token，
native 跑到 5 层时 status=blocked error=budget_insufficient，随后 run_engine 降级 backend_chain。

修复：

- DGTFNativeEngine 使用独立 native 最小预算：
  - DGTF_NATIVE_MIN_TOKENS 默认 30000；
  - DGTF_NATIVE_MIN_CALLS 默认 10；
  - 显式 native_max_tokens/native_max_calls 可覆盖；
  - 不影响旧 kernel/agent_loop 预算。
- 重启 8765 App 服务到新代码后，真实 HTTP 样本：
  - engine=dgtf_native，fallback 空
  - answer 1022 字，quality 100/A
  - audit=pass，published=true
  - 27.2s，cost ¥0.036139
- 证据：docs/reports/app_native_http_r27.json
- 前一轮失败证据保留：docs/reports/app_native_http_r26.json

## 2. 测试隔离修复

- test_task_uses_llm_review_and_repair 原意测 full_power review，
  在默认 auto 下可能被 native 路由；ctx 显式 native_policy=off，保持测试目标单一。
- 新增 test_native_engine_budget_floor：ctx max_tokens=1/max_calls=1 仍走 native 并成功。

## 3. 验证

- native 单测 23/23 PASS
- native 门禁 17/17 PASS
- SA 全量单测 275/275 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测 495/0 PASS

## 4. 仍差

| 缺口 | 现状 |
|---|---|
| 真实 13 类 | 8 个真实样本 + App HTTP 1 个 |
| native 时延 | 中位 28.6s，目标 ≤28s |
| 人工/双盲质量 | 模型评审位置偏差 |
| App 全链路 | 本次 HTTP 样本 full_power=false；默认 full_power 真实样本待补 |

目标未完成，goal 继续 active。
