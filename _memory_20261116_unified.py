# -*- coding: utf-8 -*-
"""追加第十八批工作记录（append-only）。"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent
P = ROOT / ".workbuddy" / "memory" / "2026-11-16.md"

NOTE = """

## 第十八批：统一后端调度层 + DeepSeek 网页版 + WorkBuddy 双接入（App 2.11.274）

- **先问清再做**：用户选了「网页版复用本机已登录会话」「WorkBuddy 模型+工具池两者都要」「主链统一到新调度层」「零成本与真连都做」。四条都确认后才动手。
- 新增 `backend_dispatch.py`：唯一 `BackendRegistry` + `BackendPort` + 纯函数 `plan()`（能力匹配 / 零成本→本地→外部→付费排序 / 可用性过滤 / 显式后端独占）+ `dispatch()`（试跑、降级、留痕）。替换"两处 if/else"的散落决策。
- 新增 `backend_impls.py`（8 个后端）与 `deepseek_web_backend.py`：通过 WorkBuddy browser-mcp 驱动已登录 Edge。★ **browser_id 在不同 MCP 连接里编号不同**（agent 侧 2 / 独立进程 1），只能按 `type=extension`/`family=edge`/`profile` 动态发现；不读被 Edge 独占的 Cookies 文件。
- WorkBuddy 双接入：`workbuddy_chat`（`codebuddy -p --output-format json`）、`workbuddy_tools`（加 `--mcp-config`/`--allowedTools`）。★ 当前 CLI **未登录**（`Authentication required`），run 里明确报错 + 调度层降级，真连待用户执行 `codebuddy /login`。
- App 主链 `/api/super_agent/unified/run` 加调度层前置分支，同步返回 `status/final/backend/attempts/plan`，前端轮询逻辑不用改；`dispatch=false` 可回退旧 DSH 链。前端默认 `dispatch:true`。
- ★ 两个真 bug 靠**读数**发现，不是靠判据数量：① `dry` 演练后端混进真实链且排第一 → 会用"演练：…"制造**假成功**，改成默认不可用 + `dry_run=true` 时只跑 dry；② 同一问题问两次时 `_extract` 用 `find()` 命中第一次，把整段历史当答案 → 改 `rfind()` 并加判据。
- ★ 网页等待上限 90s 与 App HTTP 客户端超时相同，超时后线程仍占住 tab → 降到 45s 且 `web_wait_s` 可配；HTTP 留余量。
- 判据：SA 套件 **196/196**；调度 14/14、后端 10/10；真连网页版 2.8s 回 `CLEAN_OK` 且 `final` 精确匹配；App 主链界面侧 7/7；`fast_gate` 32/0；`app_version_check` 0；snapshot 23/0。
- App 已重启到 2.11.274（pid 7688，单实例，health 200）。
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
