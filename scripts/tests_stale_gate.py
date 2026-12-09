# -*- coding: utf-8 -*-
"""判据：next_ready 前提校验（跳过失效 / 只读不写回 / 可关 / 降级）。"""
import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa.autonomy.goal_store import GoalStore

FAILED = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail)[:170] if detail else ""))
    if not cond:
        FAILED.append(name)


def make_store(tmp, goals):
    d = Path(tmp) / "dgtf_memory" / "autonomy"
    d.mkdir(parents=True, exist_ok=True)
    (d / "goals.json").write_text(
        json.dumps({"schema": "x", "goals": goals}, ensure_ascii=False),
        encoding="utf-8")
    return GoalStore(str(tmp))


G_DEAD = {"id": "dead", "status": "pending", "priority": 1,
          "created_at": "2026-12-03T00:00:00",
          "title": "将工作区脏状态收敛为按主题分组的可审计提交",
          "objective": "对 30+ 脏文件分组",
          "success_criteria": ["生成 docs/reports/dirty_commit_plan_latest.json"]}
G_OK = {"id": "ok", "status": "pending", "priority": 2,
        "created_at": "2026-12-04T00:00:00",
        "title": "建立一键回归脚本",
        "success_criteria": ["生成 docs/reports/whatever_latest.json"]}


def main():
    saved = os.environ.get("DGTF_SA_STALE_GATE")
    try:
        # 用临时目录隔离：dirty_count 会跑 git status（临时目录下无 git → -1，
        # 不算 premise_dead）；为控判定，直接把两个目标放在真实 root 的 store 里
        # 但用 monkeypatch 让 Ctx 返回可控值更稳——这里用环境变量 + 真实数据验证。
        os.environ["DGTF_SA_STALE_GATE"] = "1"

        # 1) 用真实 targets 副本验证跳过逻辑（真实 root，脏文件个位数）
        real_goals = json.loads(
            (ROOT / "dgtf_memory" / "autonomy" / "goals.json")
            .read_text(encoding="utf-8")).get("goals", [])
        pending = [g for g in real_goals if str(g.get("status")) == "pending"]
        with tempfile.TemporaryDirectory(prefix="stalegate_") as td:
            store = make_store(td, [dict(g) for g in pending])

            # Store.root 是临时目录 → git status 无仓库 → dirty_count=-1 → 不判死。
            # 为验真实行为，覆盖 Ctx 让它看真实 root：
            import dgtf_engine.sa.autonomy.goal_store as GS
            import dgtf_engine.sa.stale_goals as SG

            class RealCtx(SG.Ctx):
                def __init__(self, root):
                    # ★ 固定 dirty_count=1：不读真实 git 状态。
                    #   此前依赖 worktree 实际脏文件数，commit 被 hook 拦下时
                    #   暂存区有 22 个文件 → 目标前提反而「成立」，判据假红。
                    #   判据不能锚在会变的外部状态上。
                    super().__init__(str(ROOT), dirty_count=1)

            orig_ctx = SG.Ctx
            SG.Ctx = RealCtx
            try:
                chosen = store.next_ready()
                print("  选中:", chosen.get("id"), "|", str(chosen.get("title"))[:50])
                check("跳过 premise_dead 目标",
                      chosen.get("id") != "g-d120b2c11a71",
                      str(chosen.get("id")))
                check("选中正常 pending 目标",
                      chosen.get("id") in ("g-3645608e0531", "g-e341333e189c"),
                      str(chosen.get("id")))

                # 2) 只读不写回：goal 仍 pending、无 stale 标记
                after = json.loads(
                    (Path(td) / "dgtf_memory" / "autonomy" / "goals.json")
                    .read_text(encoding="utf-8"))
                dead = [g for g in after["goals"]
                        if g.get("id") == "g-d120b2c11a71"]
                check("失效目标仍保持 pending",
                      bool(dead) and dead[0].get("status") == "pending",
                      str(dead[0].get("status") if dead else "missing"))
                check("未写回 stale 标记",
                      not any("stale" in g for g in after["goals"]))
            finally:
                SG.Ctx = orig_ctx

        # 3) 开关关闭 → 退回旧行为（选 priority 最高的 dead）
        os.environ["DGTF_SA_STALE_GATE"] = "0"
        with tempfile.TemporaryDirectory(prefix="stalegate_off_") as td:
            store = make_store(td, [dict(G_DEAD), dict(G_OK)])
            # 关掉时不调 Ctx，无需 monkeypatch
            chosen = store.next_ready()
            check("开关关闭退回旧行为", chosen.get("id") == "dead",
                  str(chosen.get("id")))

        # 4) 判定异常降级：注入抛异常的 Ctx，应退回第一个而非崩溃
        os.environ["DGTF_SA_STALE_GATE"] = "1"
        with tempfile.TemporaryDirectory(prefix="stalegate_err_") as td:
            store = make_store(td, [dict(G_DEAD), dict(G_OK)])
            import dgtf_engine.sa.stale_goals as SG2
            class BoomCtx:
                def __init__(self, root):
                    raise RuntimeError("ctx boom")
            orig = SG2.Ctx
            SG2.Ctx = BoomCtx
            try:
                chosen = store.next_ready()
                check("判定异常降级不崩溃", chosen.get("id") == "dead",
                      str(chosen.get("id")))
            finally:
                SG2.Ctx = orig

        # 5) 全部 premise_dead → 返回空（不空转）
        with tempfile.TemporaryDirectory(prefix="stalegate_all_") as td:
            store = make_store(td, [dict(G_DEAD)])
            import dgtf_engine.sa.stale_goals as SG3
            class DeadCtx(SG3.Ctx):
                def __init__(self, root):
                    super().__init__(str(ROOT))
                def file_exists(self, rel):
                    return False
                def dirty_count(self):
                    return 1
            orig = SG3.Ctx
            SG3.Ctx = DeadCtx
            try:
                chosen = store.next_ready()
                check("全部失效返回空", chosen == {}, str(chosen))
            finally:
                SG3.Ctx = orig

    finally:
        if saved is None:
            os.environ.pop("DGTF_SA_STALE_GATE", None)
        else:
            os.environ["DGTF_SA_STALE_GATE"] = saved

    print("\nTOTAL %d · FAIL %d" % (8, len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
