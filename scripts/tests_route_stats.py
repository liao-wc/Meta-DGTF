# -*- coding: utf-8 -*-
"""阶段四判据：路由统计与建议（纯数据层）。

重点验「不编排名」这条纪律：样本不足必须 ready=False。
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "dgtf_engine" / "sa"))
import route_stats as R  # noqa: E402
import orchestration_stats as O  # noqa: E402

FAILED = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (" | " + detail if detail else ""))
    if not cond:
        FAILED.append(name)


def main():
    td = Path(tempfile.mkdtemp(prefix="route_stats_"))
    try:
        # 1) 空库：不编排名
        rec = R.recommend(td, "action")
        check("空库 not ready", rec.get("ready") is False,
              str(rec.get("reason")))
        check("空库样本为 0", rec.get("samples") == 0)

        # 2) 关键纪律：3 条样本仍不足以给建议
        for i in range(3):
            R.record_route(td, "action", "model-a", ok=(i != 0),
                           elapsed_ms=100.0 + i, rounds=1)
        rec = R.recommend(td, "action")
        check("3 条样本仍 not ready", rec.get("ready") is False,
              "samples=%s" % rec.get("samples"))
        check("未编出 best", "best" not in rec)

        # 3) 凑满 5 条：ready
        for i in range(3):
            R.record_route(td, "action", "model-a", ok=True,
                           elapsed_ms=120.0, rounds=1)
        rec = R.recommend(td, "action")
        check("5 条样本 ready", rec.get("ready") is True, str(rec.get("reason")))
        check("best 是 model-a", rec["best"]["model"] == "model-a",
              str(rec["best"]))

        # 4) 两条模型对比：失败率低的排前
        #   model-a 共 6 条全成功（fail_rate 0）；model-b 6 条中 1 败（0.167）。
        for i in range(3):
            R.record_route(td, "action", "model-a", ok=True,
                           elapsed_ms=120.0, rounds=1)
        for i in range(6):
            R.record_route(td, "action", "model-b", ok=(i != 0),
                           elapsed_ms=50.0, rounds=1)
        rec = R.recommend(td, "action")
        models = [r["model"] for r in rec["ranking"]]
        check("按失败率排序 model-a 在前", models[0] == "model-a", str(models))
        check("model-b 也在榜内", "model-b" in models, str(models))
        a = [r for r in rec["ranking"] if r["model"] == "model-a"][0]
        b = [r for r in rec["ranking"] if r["model"] == "model-b"][0]
        check("失败率正确", a["fail_rate"] < b["fail_rate"],
              "%.3f vs %.3f" % (a["fail_rate"], b["fail_rate"]))

        # 5) 平均轮数参与排序
        for i in range(6):
            R.record_route(td, "research", "slow-rounds", ok=True, rounds=4)
        for i in range(6):
            R.record_route(td, "research", "fast-rounds", ok=True, rounds=1)
        rec = R.recommend(td, "research")
        check("同失败率时轮数少的在前",
              rec["ranking"][0]["model"] == "fast-rounds",
              str([r["model"] for r in rec["ranking"]]))

        # 6) 任务类型隔离
        rec_other = R.recommend(td, "answer")
        check("任务类型隔离", rec_other.get("ready") is False,
              str(rec_other.get("samples")))

        # 7) 数据文件损坏 → 视同空库，不抛异常
        p = R._path(td)
        good = p.read_text(encoding="utf-8")
        p.write_text("{ not json", encoding="utf-8")
        rec = R.recommend(td, "action")
        check("损坏文件不崩且 not ready", rec.get("ready") is False)
        p.write_text(good, encoding="utf-8")

        # 8) 接线：orchestration_stats.record 会顺带写 route_stats
        td2 = Path(tempfile.mkdtemp(prefix="route_wire_"))
        O.record(td2, {"mode": "native", "layers": ["1", "all"],
                       "task_class": "action", "backends": ["deepseek"]},
                 150.0, True, tokens=800)
        snap = R.aggregate(td2, "action")
        check("record 顺带写 route", snap.get("total_samples") == 1,
              str(snap.get("total_samples")))
        row = (snap.get("rows") or [{}])[0]
        check("捕获到模型名", row.get("model") == "deepseek",
              str(row.get("model")))
        check("identity_kind=model", row.get("identity_kind") == "model",
              str(row.get("identity_kind")))
        shutil.rmtree(td2, ignore_errors=True)

        # 9) 无 backends 时退化为执行形态，而不是全挤进 unset
        td3 = Path(tempfile.mkdtemp(prefix="route_shape_"))
        O.record(td3, {"mode": "native", "layers": ["1", "all"],
                       "task_class": "action", "backends": []},
                 200.0, True, tokens=100)
        O.record(td3, {"mode": "fast_tool", "layers": ["1"],
                       "task_class": "action", "backends": []},
                 80.0, True, tokens=10)
        agg3 = R.aggregate(td3, "action")
        ids = sorted(str(r.get("model")) for r in (agg3.get("rows") or []))
        check("无 backends 时用形态区分（不再全 unset）",
              len(ids) == 2 and all(i != "unset" for i in ids), str(ids))
        kinds = {str(r.get("identity_kind")) for r in (agg3.get("rows") or [])}
        check("identity_kind 标记为 shape", kinds == {"shape"}, str(kinds))
        shutil.rmtree(td3, ignore_errors=True)

        # 10) resolve_identity 三种情形
        check("identity: 有模型名优先", R.resolve_identity("m1", "native|1")==("m1","model"),
              str(R.resolve_identity("m1", "native|1")))
        check("identity: 空模型退形态", R.resolve_identity("", "native|1")==("native|1","shape"),
              str(R.resolve_identity("", "native|1")))
        check("identity: 都空为 unset", R.resolve_identity("", "")==("unset","unset"),
              str(R.resolve_identity("", "")))
        check("identity: 字面 unset 当作空", R.resolve_identity("unset", "x|1")==("x|1","shape"),
              str(R.resolve_identity("unset", "x|1")))

        print("\nTOTAL %d · FAIL %d" % (26, len(FAILED)))
        return 1 if FAILED else 0
    finally:
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
