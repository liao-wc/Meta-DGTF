# 目标轮 71 · process_gate 审计改为路由作用域口径；fact 批跑支持跑满四层

日期：2026-11-15 13:00（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：71

## 根因与修复

- 旧口径把 fact-only（route 0/1）包计入四层 standard_all 分母，并把它们未执行的
  both/all 层记成 empty_product 未修复行 ⇒ 批跑越多、比率越低（0.49→0.43）。
- `scripts/lead_process_gate_audit.py` 改为**按路由作用域**统计：
  - 四层包（route 含 both/all）：standard_all 比率 + audit unrepaired；
  - fact-only 包（route 0/1）：0/1 层 fact_ok 覆盖率；
  - legacy 全局字段保留仅作对照。
- `scripts/fact_corpus_batch.py` 新增 `--early-solve off` / `--layer-scheduler off`：
  批量生产质量包时让 fact 题真正跑满四层（否则 both/all 被提前停）。

## 作用域读数（实测）

| 指标 | 值 | 阈值 |
|---|---|---|
| fact packs | 107 | >=80 ✅ |
| 四层包 | 112，standard_all True 81 ⇒ **0.723** | >=0.75 ❌（差约 12 条全达标包） |
| 四层 audit unrepaired | **13**（全部 empty_product，即某层没跑出产物） | ==0 ❌ |
| fact-only 包 | 41，fact_ok 41 ⇒ **1.0** | >=0.95 ✅ |
| waived runs | <=12 ✅ | — |

## 下一步

1. 探针跑完（PID 22652）后，用新批跑参数跑 12-20 条四层事实题：
   `python scripts/fact_corpus_batch.py --limit 15 --early-solve off --layer-scheduler off`
   → standard_all 比率与 empty_product 未修复行应同时改善；
2. 复跑 acceptance / 发布门禁；
3. 探针合并证据清 probe 时序 FAIL。
