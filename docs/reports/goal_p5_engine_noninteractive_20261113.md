# 目标轮 5 · 引擎非交互阻塞根治

日期：2026-11-13 15:00（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：5

## 本轮修复（已在 HEAD）

- `dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py`：`_ask_continue()` 在 stdin 非 TTY 时
  直接返回 False，不再调用 `input()`。
  - 背景：非交互调用（后台任务/批跑/CI）若 stdin 是未关闭的管道，`input()` 会永久阻塞
    （轮 4 实测卡死 15 分钟，父进程超时 kill 前无任何产出）。
  - 交互行为不变：TTY 下仍正常询问 y/n。
  - App 侧 `engine_runner` 与批跑器 `fact_corpus_batch.py` 已显式 `stdin=DEVNULL`；
    本次引擎守卫覆盖所有其他调用方。
- 说明：该引擎改动在并行会话高频提交期间被共享 git index 一并带入 HEAD
  （cb9bbe5 / 29f33e4），worktree 与 HEAD 已一致，无未提交残留。

## 验证

| 项目 | 结果 |
|---|---|
| 开放管道 stdin 调用（修复点复现条件） | **RC=0，ASK_RETURN False，0.0s**（修复前会永久阻塞） |
| 引擎 py_compile | 通过 |
| 提交期 fast_gate | 31/32；唯一失败项 `readme_numbers`（并行会话 2.11.109→111 连跳导致 README/快照数字漂移），audit70/compile 等均 PASS |
| App | 2.11.111 运行中，health ok |
| 批跑器单题实测 | 480s 超时（研究型题目 + 本机并发负载，非交互阻塞问题已排除） |

## 剩余（下一轮）

1. 在无并行会话改版的窗口完成一次干净的 fast_gate 全绿 + 发布门禁冲 PASS 30+。
2. 事实语料战役：用 `fact_corpus_batch.py` 逐批跑（process 门约需 98 条合格新跑次；
   replay 需 +49 answered / +78 official），按轮次累计。
3. 四层 probe 按 V2.4.1 重跑刷新（版本/时序）；fidelity 证据刷新。
4. 标签 `app-V2.11.111` / `V2.4.1`。
5. 并行会话与 Lead 共用 git index 的竞态：提交前先 `git reset` 仅暂存本会话文件，
   或由单一会话统一提交。
