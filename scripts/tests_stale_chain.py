# -*- coding: utf-8 -*-
"""链式判据：policy.next_goal 真的跳过 premise_dead（不靠 monkeypatch 导入）。

与 tests_stale_gate.py 的区别：
- 那份验 next_ready 单点逻辑；
- 这份走 policy.next_goal → store.next_ready → ..stale_goals 相对导入 → Ctx，
  验证「接线真的生效，而不是 try/except 降级后假装通过」。
  唯一注入的是 Ctx.dirty_count（固定值），其余全真实。

★ 2026-12-11 重写：不再读真实 goals.json。
  原因：agent_daemon 每 60s 消费真实目标，pending 集合随时变化，
  判据曾因此假红（实测 pending 从 3 变 1）。
  改为自建夹具 store；额外用「真实 goals.json 文件哈希前后不变」证明只读。
"""
import hashlib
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


G_DEAD = {"id": "dead-goal", "status": "pending", "priority": 1,
          "created_at": "2026-12-03T00:00:00",
          "title": "将工作区脏状态收敛为按主题分组的可审计提交",
          "objective": "对 30+ 脏文件分组",
          "success_criteria": ["生成 docs/reports/dirty_commit_plan_latest.json"]}
G_OK = {"id": "ok-goal", "status": "pending", "priority": 2,
        "created_at": "2026-12-04T00:00:00",
        "title": "建立一键回归脚本",
        "success_criteria": ["生成 docs/reports/whatever_latest.json"]}


class FixedCtx:
    def __init__(self, root, dirty_count=1, **kw):
        self.root = Path(root)
        self._d = dirty_count

    def file_exists(self, rel):
        return (self.root / rel).is_file()

    def dirty_count(self):
        return self._d

    def app_alive(self):
        return True


def sha(p):
    try:
        return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]
    except Exception:
        return "<none>"


def make_store(tmp, goals):
    d = Path(tmp) / "dgtf_memory" / "autonomy"
    d.mkdir(parents=True, exist_ok=True)
    (d / "goals.json").write_text(
        json.dumps({"schema": "x", "goals": goals}, ensure_ascii=False),
        encoding="utf-8")
    from dgtf_engine.sa.autonomy.goal_store import GoalStore
    return GoalStore(str(tmp))


def main():
    saved = os.environ.get("DGTF_SA_STALE_GATE")
    import dgtf_engine.sa.stale_goals as SG
    orig_ctx = SG.Ctx
    real_goals = ROOT / "dgtf_memory" / "autonomy" / "goals.json"
    before = sha(real_goals)
    try:
        os.environ["DGTF_SA_STALE_GATE"] = "1"
        SG.Ctx = FixedCtx

        # 1) stale_goals 可被包内导入（真实导入路径）
        check("stale_goals 可被包内导入", callable(SG.evaluate), str(SG.__file__))

        from dgtf_engine.sa.autonomy.policy import Policy

        # 2) policy.next_goal 链式：跳过 dead，选中 ok
        with tempfile.TemporaryDirectory(prefix="chain1_") as td:
            store = make_store(td, [dict(G_DEAD), dict(G_OK)])
            policy = Policy(str(ROOT), max_proposals=3)
            sensors = {"anomalies": [], "git": {}}
            chosen = policy.next_goal(store, sensors, memory=None)
            print("policy.next_goal 选中:", chosen.get("id"))
            check("链式选中非失效目标", chosen.get("id") == "ok-goal",
                  str(chosen.get("id")))
            check("链式选中的是有效 pending", chosen.get("id") == "ok-goal")

            # 3) build_task 关联选中目标
            task = policy.build_task(chosen, sensors, memory=None)
            check("build_task 关联选中目标",
                  str(task.get("goal_id")) == "ok-goal"
                  or "ok-goal" in json.dumps(task, ensure_ascii=False),
                  str(task.get("goal_id")))

        # 4) 顶层加载方式也必须生效（双路导入）：不得静默降级选到 dead
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "_top_goal_store",
            ROOT / "dgtf_engine" / "sa" / "autonomy" / "goal_store.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with tempfile.TemporaryDirectory(prefix="chain2_") as td:
            d = Path(td) / "dgtf_memory" / "autonomy"
            d.mkdir(parents=True, exist_ok=True)
            (d / "goals.json").write_text(
                json.dumps({"schema": "x", "goals": [dict(G_DEAD), dict(G_OK)]},
                           ensure_ascii=False), encoding="utf-8")
            top_store = mod.GoalStore(str(td))
            top_chosen = top_store.next_ready()
            print("顶层加载方式选中:", top_chosen.get("id"))
            check("顶层加载也跳过失效目标（双路导入生效）",
                  top_chosen.get("id") == "ok-goal", str(top_chosen.get("id")))

    finally:
        SG.Ctx = orig_ctx
        if saved is None:
            os.environ.pop("DGTF_SA_STALE_GATE", None)
        else:
            os.environ["DGTF_SA_STALE_GATE"] = saved

    # 5) 全程未改真实 goals.json
    check("真实 goals.json 零改动", sha(real_goals) == before,
          "%s -> %s" % (before, sha(real_goals)))

    print("\nTOTAL %d · FAIL %d" % (7, len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
