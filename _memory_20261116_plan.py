# -*- coding: utf-8 -*-
"""追加第十九批工作记录（append-only）。"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent
P = ROOT / ".workbuddy" / "memory" / "2026-11-16.md"

NOTE = """

## 第十九批：CLI 调用修复 + 规划后端（默认关闭）（App 2.11.275）

- ★ 自己实现的 bug：WorkBuddy 后端用 Python `subprocess` 直接跑 `codebuddy`，但它是无扩展名 Node 脚本（shebang），报 `[WinError 193]`；Bash 能跑只因 shebang。新增 `codebuddy_cmd()`：环境变量 → PATH → WorkBuddy 内置 node 版本。修后拿到**真实**状态 `Authentication required`（此前"未登录"是假象）。
- 新增 `planned_actions`：网页版规划 JSON 动作 → 同一套白名单校验 → 确定性执行。模型只提建议不拥有权限；判据覆盖"不能越权写 docs/""不能跑 format"。
- ★ 真连规划失败的根因不是超时：已登录会话历史太长，网页 **DOM 快照在单节点上截断**，规划提示词只显示到"不要代"，回复根本不在快照里；短提示词也无效（截断来自历史累积）。改为**默认关闭**，只有 `allow_planning=true` 才参与调度——否则每个自然语言任务白等 40s 再降级，是隐性体验退化。
- 任务词表补"写个文件/新建/创建文件"等，否则"写个文件"被判成对话任务，选不中能动手的后端。
- App 主链任务正例：`actions` 后端真写出 `tmp/dispatch_e2e/ok.txt = DISPATCH_TASK_OK`，验收后已清理。
- 判据：SA 套件 **204/204**；`fast_gate` 32/0；版本账/快照/README 数字全绿。App 重启至 2.11.275（pid 1752）。
- 仍阻塞：WorkBuddy CLI 登录是 TUI 内的 `/login` 命令，以 CLI 参数传入无效，非交互环境无法代劳 —— 需用户在交互式终端自行登录。
"""


def main() -> int:
    before = P.read_bytes()
    with P.open("a", encoding="utf-8", newline="") as f:
        f.write(NOTE)
    after = P.read_bytes()
    assert len(after) > len(before) and after.startswith(before), "必须是 append-only"
    print("[ok] 追加 %d 字节" % (len(after) - len(before)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
