# App V2.11.254 发布说明

日期：2026-11-16
主题：DSH 守护随 App 常开（到点缺 DSH 时按需拉起）

## 背景

2.11.252 把 DSH 改成按需拉起（端口守护默认关）。但 DSH 守护（`enabled=true`、间隔 43200s）
仍是按间隔到点派发巡检，而派发路径 `_dsh_current_prompt` 不含拉起逻辑 ——
DSH 没在跑时每轮必然 `dsh_unreachable`，只写一条 error。守护名义开着，实际空转。

## 修改

- 守护循环里新增 `dsh_down` 标记（`session/list` 失败即置真）；
- 到点派发前若 `dsh_down`：调 `_dsh_kick_autostart("guard_due")` 按需拉起 DSH，
  最多轮询 15×2s 等 `session/list` 通了再派发；
- 拉起仍受 `DGTF_DSH_KICK` / `DGTF_DSH_AUTO_START` 开关与 120s 节流约束；
- `enabled`、`interval`、巡检提示词、回执机制一律不改 —— 守护继续「App 在线就开着」。

## 行为

| 场景 | 2.11.253 | 2.11.254 |
|---|---|---|
| App 在线、DSH 关闭、巡检到点 | 派发失败，写 error | 先拉起 DSH，再派发 |
| App 在线、DSH 在跑、巡检到点 | 正常派发 | 不变 |
| 手动关掉 DSH（无巡检到点） | 保持关闭 | 保持关闭 |

## 验证

- `python -m py_compile dgtf_app/server.py` 通过；
- `fast_gate` 32/0；`app_version_check` 通过；
- 到点行为需等下一轮巡检（20:30）实际观察 `dsh_guard.json` 的 `last_result`。
