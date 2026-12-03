#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Live P2 proof: modify the repo in an isolated worktree, test, commit, merge.

This is the deterministic self-modification actuator used by the autonomy
subsystem when a change is small and evidence-producing.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa.autonomy.worktree import WorktreeManager


def run_tests(path: Path) -> dict:
    r = subprocess.run(["python", "-m", "unittest",
                        "dgtf_super_agent.tests.test_autonomy.TestAutonomyP0."
                        "test_p2_self_modify_worktree_merge", "-q"],
                       cwd=str(path), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120)
    return {"ok": r.returncode == 0,
            "output": ((r.stdout or "") + "\n" + (r.stderr or ""))[-2000:]}


def main() -> int:
    manager = WorktreeManager(ROOT)
    wt = manager.create("p2-live-selfmod")
    if not wt.get("ok"):
        print(json.dumps(wt, ensure_ascii=True))
        return 1
    work = Path(wt["path"])
    note = work / "docs" / "reports" / "autonomy_p2_selfmod_live.md"
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text(
        "# P2 live 自我修改证据\n\n"
        "时间：" + time.strftime("%Y-%m-%d %H:%M:%S") + "\n"
        "流程：worktree 创建 -> 修改文件 -> 单测 -> commit -> merge。\n"
        "worktree=" + wt["path"] + "\n", encoding="utf-8")
    tests = run_tests(work)
    commit = manager.commit(wt, "autonomy: P2 live self-modify evidence")
    result = {"worktree": wt, "tests": tests, "commit": commit}
    if not commit.get("ok"):
        manager.discard(wt)
        result["merged"] = {"ok": False, "error": "commit_failed"}
        print(json.dumps(result, ensure_ascii=True)[:4000])
        return 1
    merged = manager.merge(wt, "autonomy: P2 live self-modify evidence")
    result["merged"] = merged
    present = (ROOT / "docs" / "reports" / "autonomy_p2_selfmod_live.md").is_file()
    result["main_has_file"] = present
    manager.discard(wt)
    out = ROOT / "docs" / "reports" / "autonomy_p2_selfmod_live.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(json.dumps({"ok": bool(merged.get("ok") and present),
                      "tests_ok": tests.get("ok"),
                      "main_has_file": present}, ensure_ascii=True))
    return 0 if (merged.get("ok") and present) else 1


if __name__ == "__main__":
    raise SystemExit(main())
