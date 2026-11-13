# 目标轮 42 · both 失败根因：900s 超时；探针默认超时提高到 1800s

日期：2026-11-13 23:16（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：42

## 本轮定位

- 并行会话的四层探针（PID 24060，rounds=1，--timeout 900）跑到 case both 时记录：
  **not_run "case both 引擎退出码 None"**。查 `run_case` 实现：`rc=None` 只来自
  `subprocess.TimeoutExpired` ⇒ **不是崩溃，是 both case 超过 900s 被判超时**。
- 我们此前的 full 跑里 both 也是 1080.7s、退出码 4294967295（-1，被终止）→ 同源问题：
  both/all 在并发负载下需要 900-1200s+，900s 超时过紧，会把合法 case 记成没跑。

## 修复

- `scripts/local_model/probe_layer_goals.py`：`--timeout` 默认值 900 → **1800**，
  并在注释里记录实测原因（both/all 慢 case 被 900s 误判 not_run）。

## 当前证据

- worker 探针 partial：cases_done=3、pass 47 / fail 0；
  case 0（603.9s）、case 1（554.1s）绿，both 超时 not_run，all 正在跑（同样 900s 限制）。
- 我们需要的 0/1 证据与 worker 一致；补跑 both/all 时用 1800s 即可。

## 剩余（下一轮）

1. 用 `--only both --timeout 1800` 与 `--only all --timeout 1800` 分别补跑；
2. `merge_probe_evidence.py` 合并（partial 0/1 + both + all）→ latest；
3. `check_probe_evidence.py` → sync README → 发布门禁（预期 PASS 30+ / FAIL ≤2）；
4. 复跑 final_acceptance；语料战役；打标签。
