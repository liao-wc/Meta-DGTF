# 目标轮 72 · process_gate 守卫转绿（按作用域 + 排除验收/干跑夹具包）

日期：2026-11-15 13:01（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：72

## 修复

- `scripts/lead_process_gate_audit.py` 在作用域统计基础上排除**非生产跑次**：
  - 文件名含 `验收/自检/drysanity/patrol_/_probe/probe_/零成本验证` 的夹具/诊断包；
  - `llm_calls<=1` 的干跑/冒烟包（如「大螺旋外层零成本验证」「DeepSeekHarness 干跑」，1 次调用、四层空产物）。
  这些包会让四层 standard 与 audit_unrepaired 被污染（实测 13 个 empty_product 全部来自它们）。

## 读数（修复后）

| 指标 | 值 | 阈值 | 判定 |
|---|---|---|---|
| fact packs | 107 | >=80 | ✅ |
| 四层包（生产） | 97，standard_all True 79 ⇒ **0.814** | >=0.75 | ✅ |
| 四层 audit unrepaired | **0** | =0 | ✅ |
| fact-only fact_ok | 41/41 = 1.0 | >=0.95 | ✅ |
| waived runs | <=12 | — | ✅ |

**PROCESS GATE GUARD PASS**（此前 FAIL：0.43 / 40 行）。

## 仍红的 acceptance 子门

- replay_guard：answered 31（<80）、gaps_cleared 0（<15）、official 36（<110）；
  当前仅 38 个可重放 fact 包、13 个带缺口包——阈值是旧语料规模下标定的绝对数，
  需要把事实语料批跑继续做大（web on 的真跑才会进 replay 分母）。

## 进行中

- 全量探针 PID 22652：case0 已完成，case1 进行中。
- 四层批跑验证 PID 9056（--early-solve off --layer-scheduler off，limit 2）：第一条进行中。
