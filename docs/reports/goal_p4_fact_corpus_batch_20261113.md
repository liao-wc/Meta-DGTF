# 目标轮 4 · 事实语料批跑器与交互阻塞修复

日期：2026-11-13 14:42（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：4

## 本轮验证

1. 发布门禁：PASS 28 / FAIL 4 / N/A 3（较轮 1 起始 22/9 已明显收敛）。
   剩余 FAIL：acceptance 非全绿（两个质量子门）、probe 证据版本/时序、fidelity 证据过旧。
2. 两个质量子门缺口（离线复算，真实数据）：
   - replay_guard：answered_now=31 / gaps_cleared=0 / official_now=32（阈 80 / 15 / 110）。
   - process_gate_guard：fact=94、standard_all_true=46（需 ≥71，即 0.75）、audit_unrepaired=38（需 0）。
   - 规模推算：若新增跑次全部达标，process_gate 需约 **98 条**新增合格事实跑次才能到 0.75；
     replay_guard 需 **+49 answered / +78 official**。属于多小时级真实运行数据战役。
3. 新发现（生产自动化缺陷）：引擎 CLI 在非交互上下文中会走到
   `_ask_continue()` 的 `input()`；若 stdin 是未关闭的管道（后台任务常见），
   进程会**永久阻塞**。本轮一次引擎试跑即因此卡死 15 分钟，已定位并终止。

## 本轮改动

- 新增 `scripts/fact_corpus_batch.py`：事实题语料可恢复批跑器。
  - 候选来源：`outputs/*.packed.json` 中的 fact 题（去重、新→旧），本轮实测 94 条候选。
  - 逐题调用生产引擎（`--route all --rounds 2 --web on`），产物落 outputs/，
    状态写入 `runs/fact_corpus/state.json`（支持中断续跑、--retry-failed）。
  - ★ 关键修复：`subprocess.run(..., stdin=DEVNULL)`，避免引擎交互确认永久阻塞。
  - 支持 --list（只列候选）、--limit、--timeout、--questions、--sleep。

## 验证方式

- `python -m py_compile scripts/fact_corpus_batch.py`：通过。
- `--list --limit 8`：正常输出候选（94 条事实题）。
- 单题批跑（后台）已验证不再卡在交互输入；引擎单题耗时数分钟，本轮以超时参数兜底。

## 剩余（下一轮）

1. 引擎侧根治交互阻塞：`_ask_continue()` 在非 TTY（`not sys.stdin.isatty()`）时直接返回 False，
   避免任何非交互调用方（App/批跑/验收）卡死。
2. 用批跑器跑事实语料战役（目标 +=98 条达标跑次），并观察 standard_all/audit_unrepaired 与
   answered/official 变化；按轮次持续推进。
3. probe e2e 按 V2.4.1 重跑（需重建可复现运行器或复用历史命令）。
4. fidelity 证据刷新（并行会话正在跑）与无并发窗口下的 fast_gate 刷新。
5. 标签 app-V2.11.108 / V2.4.1。
