# Super Agent 仿真台（P1）

不依赖 DeepSeek Harness、不花钱、不看系统时钟，把 SA 的决策与策略层跑成可重放的批。

## 为什么要有它

现状（2026-11-16 实测）：

- `route_kernel.py` 有 6 个进程级缓存 dict，`cost_dashboard.py` 1 个 —— 同一进程里跑两个场景，
  第二个会读到第一个的缓存，**仿真结果不可信**；
- 出口都是模块级函数（`dsh_client.available`）或函数内 import
  （`from .llm import OpenAICompatibleClient`），没有接口可换；
- 现有 172 条用例里，2 条 `test_route_kernel` 因为打桩点失效变成 false-red，
  说明「判据与实现脱节」这件事已经发生过一次。

## 结构

| 文件 | 职责 |
|---|---|
| `clock.py` | `VirtualClock`：`sleep()` 只推进虚拟时间；`ClockShim` 顶替 SA 模块里的 `time` |
| `llm.py` | `ScriptedLLM` / `LLMFactory`：按剧本返回 ok / malformed / empty / raise |
| `dsh.py` | `FakeDSH`：starting→up→down 的有限状态机，可注入 unreachable / timeout / malformed |
| `ports.py` | `bind(llm, dsh, clock)`：进上下文换端口 + 清 SA 缓存，退出逐项还原 |
| `trace.py` | 决策轨迹 + 稳定哈希（不含墙钟，只含决策事实） |
| `scenario.py` | 场景、矩阵、独立契约 oracle、A/B 两层执行 |
| `runner.py` | CLI：`--selftest` / `--matrix` / `--json-out` |
| `tests_sim.py` | 仿真台自己的 6 条判据 |

## 两层覆盖

- **A 层 · 决策谓词**：直接调 SA 的 `_needs_fallback` / `_fixed_subroute_reason`，
  对照**独立手写的契约 oracle**（照文档语义写，不抄实现）。10 种快照形态 × 8 种变异 × N 个种子。
- **B 层 · 策略端到端**：`AnswerPolicy` 真跑，LLM 走脚本替身、DSH 走假状态机。
  断言：能收敛成答案、坏 JSON 不被当答案、问答路径**不向 DSH 提交**、LLM 端口确实被调用。

## 用法

```bash
python -m dgtf_super_agent.sim.runner --selftest
python -m dgtf_super_agent.sim.runner --matrix --seeds 1,2,3,4 \
  --json-out docs/sim_report_latest.json
python -m unittest dgtf_super_agent.sim.tests_sim -v
```

## 判据（带牙的部分）

1. **确定性**：同 seed 跑两轮，逐案比较轨迹哈希必须完全相同；
2. **隔离**：每个场景结束，`_ANSWER_CACHE` / `_FP_CACHE` 必须为空；
3. **变异体自检**：把 `_needs_fallback` 改成恒 False，矩阵必须变红（实测 24 例杀 12 例）；
4. **不越界**：问答路径不得出现 `dsh.submit` 调用；
5. **端口可还原**：`bind` 退出后 `dsh_client.available` / `OpenAICompatibleClient` 必须回到原对象。

## 边界（P1 没覆盖的）

- `autonomous.py`（3,472 行）的工具层、审批流、`subprocess` 执行**未纳入**仿真 —— 它需要
  先抽出 `ExecutorPort`，属于 P2；
- 引擎桥（`dgtf_engine_bridge`）与真实 DSH 会话协议仍是真跑才能验；
- 场景的"任务形态"目前是 10 种手写快照，不是从真实 run 里抽样 —— P0 的黄金轨迹导入还没做。

## 时间线（实测）

| 批 | 用例 | 耗时 |
|---|---|---|
| A+B 全量（4 seeds） | 336 | 0.29 s |
| A+B 全量（8 seeds） | 656 | ~0.6 s |
| 单次 `AnswerPolicy` | 1 | ~17 ms |

对比：真实跑一次 `AnswerPolicy` 需要一次 API 往返（数百 ms～数秒）+ 计费。
