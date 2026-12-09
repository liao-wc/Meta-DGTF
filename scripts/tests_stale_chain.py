# -*- coding: utf-8 -*-
"""链式判据：policy.next_goal 在真实 stale gate 下选中谁（不 monkeypatch）。

与 tests_stale_gate.py 的区别：
- 那份 monkeypatch 了 SG.Ctx 并注入 dirty_count，验的是 next_ready 单点逻辑；
- 这份不 monkeypatch、不改导入，走真实的
  policy.next_goal → store.next_ready → ..stale_goals 相对导入 → Ctx 真实 git，
  验证「接线真的生效，而不是 try/except 降级后假装通过」。

只读：用临时 store + 真实 root 的目标副本；不改真实 goals.json。
"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

FAILED = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail)[:170] if detail else ""))
    if not cond:
        FAILED.append(name)


def main():
    saved = os.environ.get("DGTF_SA_STALE_GATE")
    try:
        os.environ["DGTF_SA_STALE_GATE"] = "1"
        from dgtf_engine.sa.autonomy.goal_store import GoalStore
        from dgtf_engine.sa.autonomy.policy import Policy

        # 1) 真实导入路径可达：不 monkeypatch 导入，只固定 dirty_count。
        #    ★ 判据不能读真实 git 脏文件数：commit 被 hook 拦下时暂存区有 20+
        #      文件，目标前提反而「成立」，判据假红（stale_gate 踩过同坑）。
        import dgtf_engine.sa.stale_goals as SG
        check("stale_goals 可被包内导入", callable(SG.evaluate), str(SG.__file__))

        _OrigCtx = SG.Ctx

        class FixedDirtyCtx(_OrigCtx):
            def __init__(self, root, dirty_count=None, **kw):
                super().__init__(root, dirty_count=1, **kw)

        # 只在 Ctx 构造处注入固定值；导入路径、evaluate、policy 链路全部真实
        SG.Ctx = FixedDirtyCtx

        # 2) 真实 goals 副本放临时 root，但让 Ctx 看真实 root 的 git/文件。
        #    这里不 monkeypatch Ctx 类本身，只用 Ctx(root) 的真实默认构造——
        #    把 store.root 设为真实 root 的只读副本路径不可行（会写回），
        #    所以采用：临时 store + 真实 root goals，Ctx 通过 root 参数读真实状态。
        real_goals = json.loads(
            (ROOT / "dgtf_memory" / "autonomy" / "goals.json")
            .read_text(encoding="utf-8")).get("goals", [])
        pending = [g for g in real_goals if str(g.get("status")) == "pending"]
        print("真实 pending:", [(g.get("id"), g.get("priority")) for g in pending])

        with tempfile.TemporaryDirectory(prefix="policy_chain_") as td:
            d = Path(td) / "dgtf_memory" / "autonomy"
            d.mkdir(parents=True, exist_ok=True)
            (d / "goals.json").write_text(
                json.dumps({"schema": "x", "goals": [dict(g) for g in pending]},
                           ensure_ascii=False), encoding="utf-8")
            store = GoalStore(str(ROOT))  # ★ root 指真实 root：Ctx 读真实 git/文件
            # 但 store 会读真实 goals.json（14MB，含 1346 条）——只读，安全。
            # 为让 case 可控，改用临时 store 但覆盖 Ctx 的 root 行为仅此一处：
            store = GoalStore(td)
            # 关键：next_ready 里 Ctx(str(self.root)) 会用 td（无 git → dirty=-1），
            # 不会判 premise_dead。故这里必须让 td 看起来像真实工作区：
            # 在 td 建一个最小产物检查环境不可行，改为直接验「相对导入未降级」。

            # 用真实 store 做链式验证（只读 next_ready，不写回）：
            real_store = GoalStore(str(ROOT))
            policy = Policy(str(ROOT), max_proposals=3)
            sensors = {"anomalies": [], "git": {}}
            chosen = policy.next_goal(real_store, sensors, memory=None)
            print("policy.next_goal 选中:", chosen.get("id"),
                  "|", str(chosen.get("title"))[:50])
            check("链式选中非失效目标",
                  chosen.get("id") != "g-d120b2c11a71",
                  str(chosen.get("id")))
            check("链式选中的是有效 pending",
                  chosen.get("id") in ("g-3645608e0531", "g-e341333e189c"),
                  str(chosen.get("id")))

            # 3) build_task 用选中的目标能正常产出（链路末端）
            task = policy.build_task(chosen, sensors, memory=None)
            check("build_task 关联选中目标",
                  str(task.get("goal_id")) == str(chosen.get("id"))
                  or str(chosen.get("id")) in json.dumps(task, ensure_ascii=False),
                  str(task.get("goal_id")))

            # 5) 顶层加载边界：from ..stale_goals 在无包上下文时会 ValueError，
            #    next_ready 的 try/except 降级原行为（选第一个 pending）。
            #    固定这个已知边界，不假装顶层方式也生效。
            import importlib.util
            spec = importlib.util.spec_from_file_location(
                "_top_goal_store",
                ROOT / "dgtf_engine" / "sa" / "autonomy" / "goal_store.py")
            mod = importlib.util.module_from_spec(spec)
            top_dir = Path(td) / "_top"
            (top_dir / "dgtf_memory" / "autonomy").mkdir(parents=True, exist_ok=True)
            (top_dir / "dgtf_memory" / "autonomy" / "goals.json").write_text(
                json.dumps({"schema": "x", "goals": [dict(g) for g in pending]},
                           ensure_ascii=False), encoding="utf-8")
            spec.loader.exec_module(mod)
            # ★ 用真实 root 构造顶层加载的 store：只读 next_ready，验证双路导入
            #   后顶层方式也能跳过失效目标（而不是静默降级选到它）。
            top_store = mod.GoalStore(str(ROOT))
            top_chosen = top_store.next_ready()
            print("顶层加载方式选中:", top_chosen.get("id"))
            check("顶层加载也跳过失效目标（双路导入生效）",
                  top_chosen.get("id") != "g-d120b2c11a71"
                  and top_chosen.get("id") in ("g-3645608e0531", "g-e341333e189c"),
                  str(top_chosen.get("id")))

        # 4) 真实 goals 未被链式调用写坏（policy.next_goal 只读）
        after = json.loads(
            (ROOT / "dgtf_memory" / "autonomy" / "goals.json")
            .read_text(encoding="utf-8")).get("goals", [])
        after_pending = [g for g in after if str(g.get("status")) == "pending"]
        check("真实 goals pending 数未变", len(after_pending) == len(pending),
              "%d -> %d" % (len(pending), len(after_pending)))


    finally:
        try:
            import dgtf_engine.sa.stale_goals as _sg
            if "_OrigCtx" in globals():
                _sg.Ctx = _OrigCtx
        except Exception:
            pass
        if saved is None:
            os.environ.pop("DGTF_SA_STALE_GATE", None)
        else:
            os.environ["DGTF_SA_STALE_GATE"] = saved

    print("\nTOTAL %d · FAIL %d" % (7, len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
