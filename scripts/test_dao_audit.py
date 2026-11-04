# -*- coding: utf-8 -*-
"""道审 v0 自测（零云）：真实产物不误否决，注入 dao_score 必须否决。"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
sys.path.insert(0, str(ROOT / "dgtf_engine" / "dgtf_v2"))

from dgtf_v2.charter import load as charter_load  # noqa: E402
from dgtf_v2.ontology import build_report  # noqa: E402
sys.path.insert(0, str(ROOT / "scripts"))
from dao_veto import add as veto_add, active_packs, clear as veto_clear  # noqa: E402

fails = []


def ck(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (("  " + str(detail)) if (not cond and detail) else ""))
    if not cond:
        fails.append(name)


def main() -> int:
    from scripts.dao_audit import _hard_violations, _semantic_signals  # type: ignore
    fs = sorted(glob.glob(str(ROOT / "outputs" / "*.packed.json")),
                key=lambda p: Path(p).stat().st_mtime, reverse=True)
    ck("有真实产物", bool(fs), len(fs))
    if fs:
        d = json.loads(Path(fs[0]).read_text(encoding="utf-8", errors="replace"))
        r = build_report(d)
        ck("真实产物不触发硬否", _hard_violations(r, charter_load()) == [],
           _hard_violations(r, charter_load()))
        bad = json.loads(json.dumps(r))
        bad["dao"]["score"] = 0.87
        ck("道被写成分数必须硬否", bool(_hard_violations(bad, charter_load())))
        bad2 = json.loads(json.dumps(r))
        bad2["charter_version"] = "0.0"
        ck("charter_version 不一致必须硬否", bool(_hard_violations(bad2, charter_load())))
    tmp = ROOT / "_audit_tmp" / "veto_unit_test.json"
    if tmp.is_file():
        tmp.unlink()
    v = veto_add("unit-demo.packed.json", "unit test", "test", tmp)
    ck("veto 可登记", v.get("active") is True and "unit-demo.packed.json" in active_packs(tmp))
    ck("veto 可解除", veto_clear(v["id"], tmp) and "unit-demo.packed.json" not in active_packs(tmp))
    pack = {"views": {"both": {"entered": True, "threads": [{"desc": "t"}],
                                "adjudications": []}},
            "all_closure": {"decision": "done", "actions": [{"a": 1}],
                            "residual_risks": [], "not_do": []}}
    sem = _semantic_signals(pack)
    ck("语义告警：过早 all", "premature_all_candidate" in sem["signals"])
    ck("语义告警：张力压平", "tension_flattened_candidate" in sem["signals"])
    clean = {"views": {"both": {"entered": True, "threads": [{"desc": "t"}],
                                 "adjudications": []}},
             "all_closure": {"decision": "done", "actions": [{"a": 1}],
                             "residual_risks": ["r"], "not_do": []}}
    ck("有残余风险不告警过早 all", "premature_all_candidate" not in _semantic_signals(clean)["signals"])
    print("TOTAL", len(fails), "FAIL")
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())

