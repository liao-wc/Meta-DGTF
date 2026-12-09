# -*- coding: utf-8 -*-
"""pending 目标 stale 检测（只读诊断，不接 policy、不改 goals.json）。

为什么需要
----------
policy.next_ready() 只看 status=pending，按 (priority, created_at) 取第一个。
但它不检查目标的前提是否还成立。实测：1346 个目标里 3 个 pending，
policy 选中的 #1 写于 2026-12-03，前提是「30+ 脏文件待收敛」，而当前
工作区只剩个位数——让它跑会空转一轮。

本模块提供通用判定（不硬编码目标 ID）：
- 前提信号：从 title/objective 提取「收敛脏状态」等关键词；
- 产物信号：从 success_criteria 提取期望的 docs/... 路径；
- verdict：
    done       期望产物已存在
    premise_dead  前提已消失（如脏状态目标但工作区已干净）
    pending    前提仍在、产物未生成（正常待办）

依赖可注入（ctx.file_exists / ctx.dirty_count），纯函数可单测。
**只读诊断，不改变任何目标状态，也不被 policy 调用。**
"""
from __future__ import annotations

import re
from pathlib import Path

# 产物路径：从验收标准里抽出 docs/... 或 scripts/... 的 json/py/md
_ARTIFACT_RE = re.compile(
    r"(?:docs|scripts|dgtf_app)/[A-Za-z0-9_./-]+\.(?:json|py|md)")

# 前提关键词 → 前提检查器名字
_PREMISE_RULES = (
    # 「收敛」类：前提是有脏状态可收敛
    (("收敛脏状态", "收敛工作区", "脏状态收敛", "30+ 脏文件"), "dirty_workspace"),
    # ★ 只用「恢复 App」这种动作词，不用「App 服务」这类名词——
    #   后者会误伤「建立 App 健康检查脚本」这种前提与 App 存活无关的目标。
    (("恢复 App", "恢复 App 服务", "app_down"), "app_service"),
)


class Ctx:
    """默认上下文：用真实文件系统与 git 状态。判据里可替换。"""

    def __init__(self, root=".", dirty_count=None):
        self.root = Path(root).resolve()
        self._dirty = dirty_count

    def file_exists(self, rel: str) -> bool:
        return (self.root / rel).is_file()

    def dirty_count(self) -> int:
        if self._dirty is not None:
            return int(self._dirty)
        import subprocess
        try:
            out = subprocess.run(
                ["git", "status", "--porcelain"], cwd=str(self.root),
                capture_output=True, text=True, timeout=20).stdout
            return len([ln for ln in out.splitlines() if ln.strip()])
        except Exception:
            return -1

    def app_alive(self) -> bool:
        import socket
        try:
            with socket.create_connection(("127.0.0.1", 8765), timeout=1):
                return True
        except Exception:
            return False


def goal_text(goal: dict) -> str:
    g = goal or {}
    parts = [str(g.get("title") or ""), str(g.get("objective") or "")]
    parts.extend(str(c) for c in (g.get("success_criteria") or []))
    return " ".join(parts)


def artifact_paths(goal: dict) -> list:
    """从目标文本里提取期望产物路径（去重保序）。"""
    return list(dict.fromkeys(_ARTIFACT_RE.findall(goal_text(goal))))


def premise_signals(goal: dict) -> list:
    """识别目标前提需要的检查项。"""
    text = goal_text(goal)
    out = []
    for keywords, signal in _PREMISE_RULES:
        if any(k in text for k in keywords):
            out.append(signal)
    return out


def evaluate(goal: dict, ctx=None) -> dict:
    """判定单个目标的 stale 状态。"""
    ctx = ctx or Ctx()
    paths = artifact_paths(goal)
    signals = premise_signals(goal)

    # 期望产物存在 → done（产物是最硬的完成信号）
    existing = [p for p in paths if ctx.file_exists(p)]
    if paths and len(existing) == len(paths):
        return {"id": goal.get("id"), "verdict": "done",
                "reason": "all_artifacts_present", "artifacts": paths,
                "existing": existing}

    # 前提检查
    dead = []
    if "dirty_workspace" in signals:
        n = ctx.dirty_count()
        # 目标是「收敛 30+ 脏文件」；个位数即前提实质消失
        if 0 <= n < 10:
            dead.append("dirty_workspace:%d" % n)
    if "app_service" in signals and not ctx.app_alive():
        dead.append("app_service:down")

    if dead:
        return {"id": goal.get("id"), "verdict": "premise_dead",
                "reason": ",".join(dead), "artifacts": paths,
                "missing": [p for p in paths if p not in existing]}

    return {"id": goal.get("id"), "verdict": "pending",
            "reason": "artifacts_missing" if paths else "no_artifact_signal",
            "artifacts": paths,
            "missing": [p for p in paths if p not in existing]}


def scan(goals, ctx=None) -> dict:
    """扫描 pending 目标，返回 stale 汇总（不改任何数据）。"""
    ctx = ctx or Ctx()
    rows = [evaluate(g, ctx) for g in (goals or [])
            if str(g.get("status")) == "pending"]
    counts = {}
    for r in rows:
        counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
    return {"rows": rows, "counts": counts,
            "stale": [r for r in rows if r["verdict"] == "premise_dead"]}


def main(argv=None):
    """CLI：只读诊断真实 goals.json。"""
    import json
    import sys
    root = Path(__file__).resolve().parent.parent.parent
    goals = json.loads((root / "dgtf_memory" / "autonomy" / "goals.json")
                       .read_text(encoding="utf-8")).get("goals", [])
    out = scan(goals, Ctx(str(root)))
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
