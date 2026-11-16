# -*- coding: utf-8 -*-
"""追加第二十三批工作记录（append-only）。"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent
P = ROOT / ".workbuddy" / "memory" / "2026-11-16.md"

NOTE = """

## 第二十三批：登录自动生效 + 首屏收敛（App 2.11.279）

- App 启动预热线程改为常驻：每 5 分钟 force 重探 WorkBuddy 登录态，登录后两后端自动进候选，无需重启；新增 `GET /api/agent/backends/refresh` 和面板「刷新后端」按钮，前端 60s 轮询显示。
- ★ 手动刷新在后台探测中时原实现立刻返回旧缓存（"点了没反应"）→ force 时等待探测结束（最多 45s）；判据 +1。
- 按用户要求**删掉首屏输入框的 DSH Agent 模式按钮**（`#pill-dsh`）；JS `toggleDshMode()` 保留给历史会话恢复等内部路径且有空值容错。实机刷新页面确认首屏只剩 Super Agent。
- ★ 实机点击验收（用户授权直接操控浏览器）：点 Super Agent pill → 点输入框 → 输入"请只回复 CLICK_E2E" → Enter → 状态接口确认 `status=done / backend=deepseek_web / timeline 4 条`（dispatch_plan → claim → sent → dispatch_attempt）。
- ★ 实机发现回答带"已思考（用时 1 秒）…"前缀：DeepSeek 网页版的深度思考输出被一并提取，不是超时或提取错位；属内容质量边界，未在本轮处理。
- 判据：SA **209/209**、`fast_gate` 32/0、README 数字与版本账全绿。App 重启至 2.11.279（pid 24608）。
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
