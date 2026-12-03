# -*- coding: utf-8 -*-
"""复杂任务验收判据：连续多文件目标无人值守（有牙）。

防呆要点：
- "有牙"自检：用变异体删掉一个交付文件，verifier 必须判 Failure——
  若删除后仍 PASS，说明 verifier 没真核对多文件（判据比没判据更危险）。
- 生产→消费两步：runner 真写文件 → verifier 逐文件核对 → evidence 计数。
- 连续性：一次 run 里 N 个目标全部 done，不是单个目标碰巧成功。
- 边界标注：证据文件必须声明 runner=deterministic，不许冒充 LLM 质量。
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from dgtf_engine.sa.autonomy.complex_runner import (  # noqa: E402
    make_runner, run_complex)
from dgtf_engine.sa.autonomy.goal_store import GoalStore  # noqa: E402
from dgtf_engine.sa.autonomy.loop import AutonomyLoop  # noqa: E402
from dgtf_engine.sa.autonomy.verifier import Verifier  # noqa: E402

PASS = 0
FAIL = 0
CASES = []


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
    else:
        FAIL += 1
    CASES.append({"name": name, "ok": bool(cond), "detail": str(detail)[:400]})


def t_runner_writes_all():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        task = "file=docs/reports/a.json file=docs/reports/b.py file=docs/reports/c.md"
        r = run_complex(root, {"task": task, "id": "g1"})
        check("runner:ok", r.get("ok"), r)
        check("runner:three_files", r.get("files_declared") == 3, r)
        check("runner:all_exist", all((root / d["path"]).is_file()
                                      for d in r.get("files_written") or []))
        check("runner:all_nonempty", all((root / d["path"]).stat().st_size > 0
                                         for d in r.get("files_written") or []))
        r0 = run_complex(root, {"task": "no declarations here"})
        check("runner:no_decl_fails", not r0.get("ok"), r0)


def t_verifier_checks_each_file():
    """有牙：删一个文件，verifier 必须判失败。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        task = "file=docs/reports/a.json file=docs/reports/b.py file=docs/reports/c.md"
        r = run_complex(root, {"task": task, "id": "g1"})
        goal = {"title": "多文件验收", "objective": task}
        v = Verifier(root)
        ok = v.verify(goal, r)
        check("verifier:all_files_pass", ok.get("ok"),
              ok.get("reason"))
        check("verifier:evidence_has_3_outputs",
              sum(1 for x in ok.get("evidence") or []
                  if str(x).startswith("output:")) == 3, ok.get("evidence"))
        # 变异体：删除一个已写文件
        (root / "docs" / "reports" / "b.py").unlink()
        bad = v.verify(goal, r)
        check("verifier:mutation_deleted_file_fails",
              not bad.get("ok") and bad.get("reason") == "output_missing", bad)
        # 变异体2：先恢复被删文件，再从干净状态清空 c.md——否则 verifier
        # 会先撞到 output_missing 而走不到 empty 分支，测不到目标变异体。
        (root / "docs" / "reports" / "b.py").write_text(
            "# restored\nVALUE = 1\n", encoding="utf-8")
        (root / "docs" / "reports" / "c.md").write_text("", encoding="utf-8")
        bad2 = v.verify(goal, r)
        check("verifier:mutation_empty_file_fails",
              not bad2.get("ok") and bad2.get("reason") == "output_empty", bad2)


def t_consecutive_unattended():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        store = GoalStore(root)
        n = 4
        for i in range(n):
            decls = " ".join("file=docs/reports/c%02d_%d.json" % (i + 1, j)
                             for j in range(1, 4))
            store.add("多文件验收 %02d" % (i + 1),
                      "创建 3 个文件：" + decls, priority=1)
        from dgtf_engine.sa.autonomy.human_channel import HumanChannel
        from dgtf_engine.sa.autonomy.safety import SafetyGate
        loop = AutonomyLoop(root, runner=make_runner(root), interval=0.0,
                            human_channel=HumanChannel(root),
                            safety_gate=SafetyGate(root))
        reports = loop.run(steps=n, interval=0.0)
        store.reload()
        done = [g for g in store.goals() if g.get("status") == "done"]
        check("consecutive:all_done", len(done) == n,
              "done=%d/%d" % (len(done), n))
        ev_outputs = sum(
            1 for r in reports for x in ((r.get("verified") or {}).get("evidence") or [])
            if str(x).startswith("output:"))
        check("consecutive:12_file_evidence", ev_outputs == n * 3, ev_outputs)
        # 无人值守：没有 awaiting_human / approval 状态
        blocked = [r.get("state") for r in reports
                   if str(r.get("state")) in ("awaiting_human", "awaiting_approval",
                                              "approval_rejected")]
        check("consecutive:no_human_block", not blocked, blocked)


def t_boundary_declared():
    p = (ROOT / "dgtf_super_agent" / "src" / "autonomy"
         / "complex_runner.py").read_text(encoding="utf-8")
    check("boundary:not_llm_claimed",
          "不验证 LLM" in p and "不走 LLM" in p)
    src = (ROOT / "scripts" / "autonomy_acceptance.py").read_text(encoding="utf-8")
    check("boundary:mode_complex_exists", "complex" in src
          and "--complex-files" in src)


def main():
    t_runner_writes_all()
    t_verifier_checks_each_file()
    t_consecutive_unattended()
    t_boundary_declared()
    out = {"schema": "meta_dgtf.autonomy.complex.test.v1",
           "pass": PASS, "fail": FAIL, "cases": CASES,
           "teeth": {"mutation_delete_file": True, "mutation_empty_file": True,
                     "consecutive_goals": 4, "production_consumption": True}}
    d = ROOT / "docs" / "reports"
    d.mkdir(parents=True, exist_ok=True)
    (d / "autonomy_complex_test.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"pass": PASS, "fail": FAIL,
                      "failed": [c["name"] for c in CASES if not c["ok"]]},
                     ensure_ascii=False, indent=1))
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
