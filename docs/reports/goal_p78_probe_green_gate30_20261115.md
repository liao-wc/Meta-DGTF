# 目标轮 78 · 四层探针证据转绿（7/7，66/66），发布门禁 30/3

日期：2026-11-15 14:12（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：78

## 关键进展

- 首轮全量探针 4099s：PASS 68 / FAIL 0，但 case both NOT_RUN（ascend 终点=1 时 both 被调度 skip）。
- 修复（9f30044）：case both 注入 DGTF_LAYER_SCHEDULER=off（shadow：记录 skip 但仍执行）；
  单独重跑 both：**16/16 PASS**（both valued fuse=0.0，rounds_run=3，trace 1..3）。
- 合并证据（both 新证据 + 首轮 0/1/all，清掉旧 not_run）→ `_layer_goals_probe_latest.json`：
  **4 case / pass 66 / fail 0 / not_run 空**；
- `check_probe_evidence.py`：**7 PASS / 0 FAIL**（引擎对齐 V2.4.1、无 fail、not_run 空、age=0.0h）。
- README 探针数字同步为 **66 / 66 PASS**（V2.4.1 复跑，4 case 658 calls）。

## 发布门禁

**PASS 30 / FAIL 3 / N/A 4**（此前 29/4）：
- ✅ 证据时序（probe 不再早于引擎构件）
- ✅ README ↔ probe 数字
- ❌ acceptance 证据全绿（replay_guard：answered 31<80 / gaps 0<15 / official 36<110）
- ❌ dsh_loop B（最新真跑 quality=unverified）
- ❌ dsh_loop D（pending 提案=2：git 缺失对象修复、旧 API Key 轮换）

## 判断

- replay_guard 的三个阈值是旧语料规模下的绝对数；当前仅 38 个可重放 fact 包、13 个带缺口包。
  要么继续扩大事实语料（web 真跑批处理，时长以小时计），要么评审把绝对阈值改为按语料比例口径（需用户/评审决定）。
- B/D 涉及 verified 产出路径与密钥/历史改写，属用户决策域。
