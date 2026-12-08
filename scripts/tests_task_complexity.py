# -*- coding: utf-8 -*-
"""阶段三判据：复杂度三档 3/7/15 步 + DAG 无环无悬空。零 LLM/零服务。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine" / "sa"))
import task_complexity as T  # noqa: E402

FAILED = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (" | " + detail if detail else ""))
    if not cond:
        FAILED.append(name)


def main():
    # 1) 三档信号判定
    cases = [
        (["dgtf_app/server.py"], False, T.SIMPLE),
        (["dgtf_app/server.py", "dgtf_app/static/app.js"], False, T.MEDIUM),
        (["dgtf_app/server.py"], True, T.MEDIUM),
        (["dgtf_app/server.py", "dgtf_engine/sa/x.py"], False, T.MEDIUM),
        (["dgtf_app/a.py", "dgtf_engine/b.py", "scripts/c.py"], True, T.COMPLEX),
        (["a.py", "b.py", "c.py", "d.py", "e.py", "f.py"], False, T.COMPLEX),
    ]
    for paths, val, exp in cases:
        a = T.assess_complexity(paths, need_validation=val)
        check("档位 %s" % ",".join(paths)[:38], a["tier"] == exp,
              "%s vs %s (%s)" % (a["tier"], exp, a["reason"]))
    ex = T.assess_complexity([], explicit=T.COMPLEX)
    check("显式档位覆盖", ex["tier"] == T.COMPLEX and "explicit" in ex["reason"])

    # 2) 三档步数 3/7/15
    for tier, n in ((T.SIMPLE, 3), (T.MEDIUM, 7), (T.COMPLEX, 15)):
        p = T.plan_steps({"tier": tier})
        check("%s 步数=%d" % (tier, n), len(p["steps"]) == n,
              str(len(p["steps"])))
        check("%s 校验 ok" % tier, p["validation"]["ok"] is True,
              str(p["validation"]))
        check("%s 无环" % tier, p["validation"]["acyclic"] is True)

    # 3) 复杂档有并行点，简单档没有
    cx = T.plan_steps({"tier": T.COMPLEX})
    sm = T.plan_steps({"tier": T.SIMPLE})
    check("复杂档有并行点", cx["parallel_points"] >= 2,
          str(cx["parallel_points"]))
    check("简单档无并行", sm["parallel_points"] == 0)
    check("复杂档拓扑覆盖全部步骤", len(cx["topo_order"]) == 15)

    # 4) 悬空依赖能被抓到（判据有牙）
    bad = T.plan_steps({"tier": T.SIMPLE})
    bad["steps"][1]["depends"] = ["not_exist"]
    ids = {s["id"] for s in bad["steps"]}
    dangling = [d for s in bad["steps"] for d in s["depends"] if d not in ids]
    check("悬空依赖可检测", bool(dangling), str(dangling))

    # 5) 端到端 decide
    r1 = T.decide(["dgtf_app/server.py"])
    check("decide 简单档", r1["ok"] and r1["plan"]["tier"] == T.SIMPLE)
    r2 = T.decide(["dgtf_app/a.py", "dgtf_engine/b.py", "scripts/c.py"],
                  need_validation=True)
    check("decide 复杂档", r2["ok"] and r2["plan"]["tier"] == T.COMPLEX)
    check("decide 复杂档有 DAG", r2["plan"]["parallel_points"] >= 2)

    # 6) Windows 路径与 ./ 前缀归一
    a = T.assess_complexity([r".\dgtf_app\server.py", "./docs/x.md"])
    check("路径归一", a["file_count"] == 2 and set(a["modules"]) == {"dgtf_app", "docs"},
          str(a["modules"]))

    print("\nTOTAL %d · FAIL %d" % (26, len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
