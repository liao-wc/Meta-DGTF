# -*- coding: utf-8 -*-
"""追加第二十二批工作记录（append-only）。"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent
P = ROOT / ".workbuddy" / "memory" / "2026-11-16.md"

NOTE = """

## 第二十二批：WorkBuddy 一键登录 + 启动自动识别授权态（App 2.11.278）

- 项目根新增 `login_workbuddy.cmd`（纯 ASCII 内容避免 cmd 编码问题）：自动探测 node.exe 与 codebuddy CLI，支持 `DGTF_NODE_EXE` / `DGTF_CODEBUDDY_EXE` 覆盖；双击进 TUI，用户只输 `/login`。实测路径解析正确。
- ★ 明确口径：CLI 登录是**人工账号认证，无法免输**。实现的是"自动识别"：App 启动 3s 后后台跑一次最小调用探测（约 12s，不阻塞启动），缓存 5 分钟；已登录 → 两后端自动进候选；未登录 → 自动退出候选并给原因，不再选它再浪费 120s。`plan()` 只读缓存，不同步等待。
- 新增 `GET /api/agent/backends`：10 个后端的 name/kind/cost/available/why + `workbuddy_login`；配置面板显示"可用 N/10 · WorkBuddy 未登录（…）"。
- ★ 修原因重复前缀：`probe_wb_login` 的 why 已含"未登录"，available() 又套一层；判据断言出现次数 ==1。
- 判据：SA **208/208**；`fast_gate` 32/0；版本账/README 数字全绿。App 重启至 2.11.278（pid 27780）。
- 用户登录后需重启 App（或等 5 分钟缓存过期）才会重新探测。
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
