# -*- coding: utf-8 -*-
"""判据：next_ready 前提校验（跳过失效 / 只读不写回 / 可关 / 降级）。

★ 2026-12-11 重写：不再依赖真实 goals.json。
  原因：agent_daemon 每 60s 消费一次真实目标，pending 数随时变——
  判据锚在活数据上必然间歇性假红（实测「3 pending」变成 1）。
  改为自建夹具 + 注入 Ctx，判据只依赖自己构造的状态。
"""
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


# 夹具：dead 目标前提是「收敛脏状态」且产物缺失；ok 目标只是产物缺失
G_DEAD = {"id": "dead", "status": "pending", "priority": 1,
          "created_at": "2026-12-03T00:00:00",
          "title": "将工作区脏状态收敛为按主题分组的可审计提交",
          "objective": "对 30+ 脏文件分组",
          "success_criteria": ["生成 docs/reports/dirty_commit_plan_latest.json"]}
G_OK = {"id": "ok", "status": "pending", "priority": 2,
        "created_at": "2026-12-04T00:00:00",
        "title": "建立一键回归脚本",
        "success_criteria": ["生成 docs/reports/whatever_latest.json"]}


class FixedCtx:
    """dirty_count 固定为 1（前提失效阈值内），不读真实 git。"""

    def __init__(self, root, dirty_count=1, **kw):
        self.root = Path(root)
        self._d = dirty_count

    def file_exists(self, rel):
        return (self.root / rel).is_file()

    def dirty_count(self):
        return self._d

    def app_alive(self):
        return True


def main():
    saved = os.environ.get("DGTF_SA_STALE_GATE")
    import dgtf_engine.sa.stale_goals as SG
    orig_ctx = SG.Ctx
    try:
        os.environ["DGTF_SA_STALE_GATE"] = "1"
        SG.Ctx = FixedCtx

        # 1) 跳过 premise_dead，选中正常目标
        with tempfile.TemporaryDirectory(prefix="sg1_") as td:
            store = make_store(td, [dict(G_DEAD), dict(G_OK)])
            chosen = store.next_ready()
            print("  选中:", chosen.get("id"))
            check("跳过 premise_dead 目标", chosen.get("id") == "ok", str(chosen.get("id")))
            check("选中正常 pending 目标", chosen.get("id") == "ok")

            # 2) 只读不写回
            after = json.loads((Path(td) / "dgtf_memory" / "autonomy" / "goals.json")
                               .read_text(encoding="utf-8"))
            dead = [g for g in after["goals"] if g.get("id") == "dead"]
            check("失效目标仍保持 pending",
                  bool(dead) and dead[0].get("status") == "pending",
                  str(dead[0].get("status") if dead else "missing"))
            check("未写回 stale 标记", not any("stale" in g for g in after["goals"]))

        # 3) 开关关闭 → 退回旧行为（选 priority 最高的 dead）
        os.environ["DGTF_SA_STALE_GATE"] = "0"
        with tempfile.TemporaryDirectory(prefix="sg2_") as td:
            store = make_store(td, [dict(G_DEAD), dict(G_OK)])
            got = store.next_ready().get("id")
            check("开关关闭退回旧行为", got == "dead", str(got))

        # 4) 判定异常降级
        os.environ["DGTF_SA_STALE_GATE"] = "1"
        with tempfile.TemporaryDirectory(prefix="sg3_") as td:
            store = make_store(td, [dict(G_DEAD), dict(G_OK)])

            class BoomCtx:
                def __init__(self, root, **kw):
                    raise RuntimeError("ctx boom")
            SG.Ctx = BoomCtx
            try:
                got = store.next_ready().get("id")
                check("判定异常降级不崩溃", got == "dead", str(got))
            finally:
                SG.Ctx = FixedCtx

        # 5) 全部 premise_dead → 返回空（不空转）
        with tempfile.TemporaryDirectory(prefix="sg4_") as td:
            store = make_store(td, [dict(G_DEAD)])
            check("全部失效返回空", store.next_ready() == {},
                  str(store.next_ready()))

        # 6) 只有正常目标时照常返回（不被饿死）
        with tempfile.TemporaryDirectory(prefix="sg5_") as td:
            store = make_store(td, [dict(G_OK)])
            got = store.next_ready().get("id")
            check("正常目标不被饿死", got == "ok", str(got))

        # 7) done 目标不参与
        with tempfile.TemporaryDirectory(prefix="sg6_") as td:
            done = dict(G_OK)
            done["status"] = "done"
            store = make_store(td, [done, dict(G_OK)])
            got = store.next_ready().get("id")
            check("done 目标不参与选择", got == "ok", str(got))

    finally:
        SG.Ctx = orig_ctx
        if saved is None:
            os.environ.pop("DGTF_SA_STALE_GATE", None)
        else:
            os.environ["DGTF_SA_STALE_GATE"] = saved

    print("\nTOTAL %d · FAIL %d" % (9, len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
