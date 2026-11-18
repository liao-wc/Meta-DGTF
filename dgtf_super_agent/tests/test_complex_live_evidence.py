# -*- coding: utf-8 -*-
"""live 复杂重构证据的判据（零成本，不调 LLM）。

验证 docs/reports/complex_live_evidence.json 是"真证据"而非自报 passed：
1. 结构：model=hy4flash、3 目标、每目标有 file_bodies 正文；
2. 重放：用落盘的 file_bodies 重新跑 compile/unittest/verifier 三门禁
   ——这是关键，判据测的是"产出物真能过门禁"，不是信 JSON 里的布尔值；
3. 有牙变异：删一个交付文件重放，verifier 必须红（证明门禁有牙）；
4. 边界：report 必须声明小样本 + WorkBuddy 额度，不许冒充普适结论。
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from scripts.complex_live import (  # noqa: E402
    TASKS, compile_check, parse_files, unittest_check, verifier_check,
    write_files)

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


def main():
    ev = ROOT / "docs" / "reports" / "complex_live_evidence.json"
    check("evidence:file_exists", ev.is_file(), str(ev))
    if not ev.is_file():
        return _finish()
    d = json.loads(ev.read_text(encoding="utf-8"))
    check("evidence:model_hy4flash", d.get("model") == "hy4flash", d.get("model"))
    check("evidence:3_passed", d.get("passed") == 3, d.get("passed"))
    recs = d.get("records") or []
    check("evidence:3_records", len(recs) == 3, len(recs))
    check("evidence:boundary_declared",
          "小样本" in str(d.get("boundary"))
          and "WorkBuddy" in str(d.get("boundary")), d.get("boundary"))

    replay_all = True
    for i, r in enumerate(recs):
        bodies = r.get("file_bodies") or {}
        task = TASKS[int(r.get("index") or (i + 1)) - 1]
        check("record%d:has_bodies" % (i + 1), bool(bodies), list(bodies))
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_files(root, bodies, task["seed"])
            c = compile_check(root, task["compile"])
            u = unittest_check(root)
            v = verifier_check(root, task)
            check("record%d:compile_replay" % (i + 1), c.get("ok"), c)
            check("record%d:unittest_replay" % (i + 1), u.get("ok"),
                  str(u.get("output"))[-300:])
            check("record%d:verifier_replay" % (i + 1), v.get("ok"), v)
            replay_all = replay_all and c.get("ok") and u.get("ok") and v.get("ok")
            # 有牙变异：删第一个声明文件，verifier 必须红
            first = task["verify"].split()[0]
            (root / first).unlink(missing_ok=True)
            mv = verifier_check(root, task)
            check("record%d:mutation_red" % (i + 1),
                  not mv.get("ok") and mv.get("reason") == "output_missing", mv)
    check("replay:all_three_real", replay_all)
    return _finish()


def _finish():
    out = {"schema": "meta_dgtf.sa.complex_live.evidence.test.v1",
           "pass": PASS, "fail": FAIL, "cases": CASES,
           "teeth": {"replay_gates": 3, "mutation_per_record": 3,
                     "no_llm_call": True}}
    d = ROOT / "docs" / "reports"
    d.mkdir(parents=True, exist_ok=True)
    (d / "complex_live_evidence_test.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"pass": PASS, "fail": FAIL,
                      "failed": [c["name"] for c in CASES if not c["ok"]]},
                     ensure_ascii=False, indent=1))
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
