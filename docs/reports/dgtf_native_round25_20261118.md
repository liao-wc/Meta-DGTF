# DGTF 1:1 原生架构 · Round 25 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优，并做真实场景迭代。

## 1. native 输出 token 上限

- OpenAICompatibleClient 增加可选 self.max_tokens（只由 native 层设置，不影响旧调用）；
- LLMLayerExecutor 默认 max_output_tokens=2000（env DGTF_NATIVE_MAX_OUTPUT_TOKENS 可调），每层调用前设置；
- 目的：限制层 JSON 输出长度，降低 completion tokens/时延，不改变契约校验。

实测（默认 auto，同一递归任务）：

| 项 | 结果 |
|---|---|
| 答案 | 836 字 |
| quality | 100/A |
| audit/published | pass/true |
| 耗时 | **24.7s** |
| 费用 | **¥0.0281** |
| spent_tokens | 15607 / 5 calls |

证据：docs/reports/native_output_cap_r25.json

## 2. 性能基线刷新

- native 7 次真实运行中位：**28.6s**、878 字、**¥0.032**
- 费用目标 ≤¥0.033 已达成；时延目标 ≤28s 仍差 0.6s（噪声级）
- App dry p95 267ms（Round 24）
- 证据：docs/reports/perf_baseline_r25.json

## 3. 队列锁线程安全修复

- TaskQueue 文件锁增加进程内 threading.Lock（按 lock path 共享），修复 Windows 并发 claim 的 PermissionError；
- 10 次连续原子领取测试全部 PASS；
- 仍保留跨进程 O_CREAT|O_EXCL 文件锁。

## 4. 验证

- native 单测 22/22 PASS（新增 output cap）
- native 门禁 17/17 PASS
- SA 全量单测 274/274 PASS（skipped=1；一次 browser_download 临时文件 flake，单独重跑 PASS，全量复验 PASS）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测 495/0（Round 24）

## 5. 仍差

| 缺口 | 现状 |
|---|---|
| native 时延 | 28.6s，目标 ≤28s |
| 真实 13 类 | 8 个真实样本 |
| 人工/双盲质量 | 模型评审位置偏差 |
| App HTTP 全链路 | 服务端进程可能仍旧代码 |
| 全量稳定性 | browser_download 偶发临时文件 flake |

目标未完成，goal 继续 active。
