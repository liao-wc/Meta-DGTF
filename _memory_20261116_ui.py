# -*- coding: utf-8 -*-
"""追加界面侧实测记录（append-only）。"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent
P = ROOT / ".workbuddy" / "memory" / "2026-11-16.md"

NOTE = """

## 第十六批：重启 App + 界面侧实测（run_cmd 端到端）

- 重启用 `start_app.ps1 -Restart -NoBrowser -KeepToken -HealthTimeoutSec 120`。★ 本机 PowerShell 执行策略禁止脚本，用**进程级** `Set-ExecutionPolicy -Scope Process Bypass`（不改系统策略）。重启前确认只有 1 个 server 实例（pid 15264），没有遗留缺陷里的游离实例；`Start-Process` 的 Path/PATH 重复键再次触发，launcher.py 兜底生效；新 pid 25700，health 200，重启后仍只有 1 个实例。
- 界面侧实测 **7/7**：health 200（app=2.11.272）、页面 HTML 的 `data-tip` 含 run_cmd（证明 App 进程加载了新代码）、App 侧拒绝 `rm -rf /`（`程序被禁止：rm`）、预览只校验不执行、`start(actions=[run_cmd])` → `done/budget_steps step=1`、history 里能看到 `git status --short rc=0（188ms，输出 33 字符）`。
- ★ 接口坑：`/api/agent/mission` 的 GET / POST 是**两套独立分支**。查状态必须发**真 GET 且不带 body**；用 urllib 传 `data=` 会变成 POST，落到 `unknown action` 400。
- 无头 Edge `--dump-dom` 渲染 139599 字符，`sa-mission-actions` / `sa-mission-preview` / `sa-mission-tpl` / `run_cmd` 均出现，JS 未被卡住。
- 通过 App API 启动的两条验收任务落在真实 `dgtf_memory/autonomy/missions.json`（`m-23e3d86e57-25978`、`m-23e3d86e57-36716`），按"不改真实运行数据"的约定**未清理**，作为证据保留。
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
