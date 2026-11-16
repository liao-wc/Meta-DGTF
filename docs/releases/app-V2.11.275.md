# App V2.11.275 发布说明

日期：2026-11-16
主题：CLI 调用修复 + 规划后端（默认关闭）

## 修了什么

**WorkBuddy CLI 调用**：`codebuddy` 是无扩展名的 Node 脚本（shebang
`#!/usr/bin/env node`）。Bash 能执行，但 Python `subprocess` 直接跑会报
`[WinError 193] %1 不是有效的 Win32 应用程序`。新增 `codebuddy_cmd()` 按
环境变量 → PATH → WorkBuddy 内置 node 版本解析解释器，两个 WorkBuddy 后端统一使用。
修复后拿到**真实**登录状态：`Authentication required`，而不是伪装成"未登录"的 WinError。

**规划后端** `planned_actions`：把自然语言任务交给已登录的 DeepSeek 网页版规划成
JSON 动作，再走与人工动作**完全相同**的白名单校验与确定性执行。模型只提建议，
不拥有权限——写 `docs/` 或跑 `format` 一律被拒。判据覆盖解析健壮性、越权拒绝、
危险命令拒绝、失败留痕。

## 为什么默认关闭

真连实测：当前已登录会话的历史太长，网页 DOM 快照在一条消息节点上截断，
规划提示词只显示到"不要代"，**模型回复根本不在快照里**，40s 等待必败。
短提示词也无效——截断来自历史累积，不是提示词长度。

如果留作工具任务首选，每个自然语言任务都会白等 40s 再降级，是明显的体验退化。
因此默认关闭，只有显式传 `allow_planning=true`（例如确认网页处于新会话时）才参与调度。

## 判据

- SA 套件 204/204（规划 7/7、后端 10/10、调度 14/14）；
- App 主链任务正例：真写出 `DISPATCH_TASK_OK`；
- `fast_gate` 32/0。

## 边界

- WorkBuddy 真连需要用户在交互式终端执行 `codebuddy /login`（`/login` 是 TUI 内命令，
  以 CLI 参数传入无效）；
- 自然语言任务目前仍需显式动作清单或模板；规划闭环作为可选项保留，待网页新会话
  或 WorkBuddy 登录后启用。
