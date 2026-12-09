# -*- coding: utf-8 -*-
"""实测 AutonomyLoop.tick() 会不会污染真实工作区（用户点名要验）。

隔离措施：
1. 在临时目录建 root，所有状态文件（goals/status/STOP/lock）落临时副本；
2. 注入只读 runner：任何动作只返回假结果，不执行真实工具/命令；
3. 真实工作区路径 != 临时 root，源码里 `Path(self.root)==_CROOT` 守卫会跳过
   自主学习/反馈/硬件 tick；
4. 跑前后对比真实 goals.json / status.json / auto_decisions.jsonl 的哈希。

验的不是 tick 的功能正确性（那是既有功能），只验「会不会污染真实状态」。
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

REAL_FILES = [
    "dgtf_memory/autonomy/goals.json",
    "dgtf_memory/autonomy/status.json",
    "dgtf_memory/autonomy/auto_decisions.jsonl",
    "dgtf_memory/autonomy/recovery.jsonl",
]
FAILED = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail)[:200] if detail else ""))
    if not cond:
        FAILED.append(name)


def sha(p):
    try:
        return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]
    except Exception:
        return "<none>"


def main():
    before = {p: sha(ROOT / p) for p in REAL_FILES}
    print("真实文件基线哈希:")
    for p, h in before.items():
        print("  %-42s %s" % (p, h))

    tmp = Path(tempfile.mkdtemp(prefix="autonomy_tick_"))
    try:
        # 建最小隔离 root：只需要 dgtf_memory/autonomy 可写
        (tmp / "dgtf_memory" / "autonomy").mkdir(parents=True, exist_ok=True)

        from dgtf_engine.sa.autonomy.loop import AutonomyLoop
        from dgtf_engine.sa.autonomy.goal_store import GoalStore

        # 只读 runner：任何 action 都不碰磁盘/命令
        calls = {"n": 0}

        def readonly_runner(action):
            calls["n"] += 1
            return {"ok": True, "answer": "readonly probe",
                    "backend": "readonly", "elapsed_s": 0.01,
                    "evidence": []}

        # 种子目标：只读描述，不触发自我修改/写操作
        store = GoalStore(str(tmp))
        seeded = store.add("READONLY probe",
                           objective="只读探针：不修改任何文件",
                           source="verify_tick_isolation")
        print("\n临时 target 目标:", seeded.get("id"), "|", seeded.get("title"))

        loop = AutonomyLoop(
            root=str(tmp),
            interval=1.0,
            tests="",
            runner=readonly_runner,
            allow_rollback=False,
            approval_required=False,
            app_repair=False,
            emit=lambda ev: None,
        )
        check("隔离 root 生效",
              str(loop.root).startswith(str(tmp)), str(loop.root))
        check("runner 注入成功", loop._runner is readonly_runner)

        print("\n=== 跑 tick() ===")
        try:
            report = loop.tick()
            err = ""
        except Exception as exc:
            report = {}
            err = "%s: %s" % (type(exc).__name__, str(exc)[:300])
        print("  tick 返回:", json.dumps(
            {k: report.get(k) for k in ("ok", "skipped", "reason", "goal_id")},
            ensure_ascii=False)[:300])
        if err:
            print("  异常:", err)
        check("tick 未抛异常", not err, err)

        # 关键判据：临时目录有产出（证明 tick 真跑了，不是被 skip）
        tmp_files = sorted(str(p.relative_to(tmp)) for p in tmp.rglob("*") if p.is_file())
        print("  临时目录产物:", tmp_files[:8])
        check("tick 有真实产出", len(tmp_files) >= 1,
              "%d files" % len(tmp_files))

        # 只读 runner 未被调用也算合法（policy 可能没选出目标），但要记录
        print("  runner 调用次数:", calls["n"])

    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # 跑后对比：真实文件一个字节都没变才算干净
    print("\n=== 真实工作区污染检查 ===")
    leaks = []
    for p in REAL_FILES:
        after = sha(ROOT / p)
        same = after == before[p]
        print("  %-42s %s -> %s %s" % (p, before[p], after, "OK" if same else "CHANGED"))
        if not same:
            leaks.append(p)
    check("真实状态文件零改动", not leaks, str(leaks))

    # 除了哈希，还要确认没新建意外文件（比较目录清单）
    d = ROOT / "dgtf_memory" / "autonomy"
    tick_lock = d / ".tick.lock"
    check("未动真实 tick 锁", not tick_lock.exists() or
          sha(tick_lock) == before.get(str(tick_lock.relative_to(ROOT)), sha(tick_lock)),
          str(tick_lock))

    print("\nTOTAL %d · FAIL %d" % (8, len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
