# -*- coding: utf-8 -*-
"""DGTF-Core v1 自测：真实产物 + 人工违规样本。零云。"""
from __future__ import annotations
import copy, glob, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2.formal.dgtf_core import build_trace, validate_pack, validate_trace  # noqa: E402

fails = []

def ck(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)) if not ok else ""))
    if not ok:
        fails.append(name)

packs = sorted(glob.glob(str(ROOT / "outputs/*.packed.json")),
               key=lambda p: Path(p).stat().st_mtime, reverse=True)
ck("存在可检查 packed 产物", bool(packs), len(packs))
pack = json.loads(Path(packs[0]).read_text(encoding="utf-8", errors="replace"))
base = validate_pack(pack)
ck("真实产物可构建 trace 且不抛异常", isinstance(base, dict) and "invariants" in base)
ck("真实产物 fidelity 不为空", base.get("fidelity") is not None, base.get("na"))

# I0：0 层出现 action
bad = copy.deepcopy(pack)
bad.setdefault("zero_contract", {})["no_actions"] = False
r = validate_trace(build_trace(bad))
ck("I0 能判红：0 层越权 action", "I0" in r["hard_failures"], r["hard_failures"])

# I2：both 缺保留字段
bad = copy.deepcopy(pack)
bad.setdefault("both_argument", {}).setdefault("argument_graph", {}).pop("defeated", None)
r = validate_trace(build_trace(bad))
ck("I2 能判红：both 缺 defeated", "I2" in r["hard_failures"], r["hard_failures"])

# I3：all 缺风险/改写字段
bad = copy.deepcopy(pack)
bad.setdefault("all_closure", {}).pop("residual_risks", None)
r = validate_trace(build_trace(bad))
ck("I3 能判红：all 缺 residual_risks", "I3" in r["hard_failures"], r["hard_failures"])

# I5：进入层圈数为 0/无停止理由
bad = copy.deepcopy(pack)
dt = bad.setdefault("decision_trace", {})
lay = dt.setdefault("layers", {}).setdefault("0", {})
lay["entered"] = True; lay["rounds"] = 0; lay["stop"] = ""
r = validate_trace(build_trace(bad))
ck("I5 能判红：进入层圈数为 0", "I5" in r["hard_failures"], r["hard_failures"])


# I6：verified 但未 ready 且无原因 ⇒ 判红
bad = copy.deepcopy(pack)
q = bad.setdefault("quality", {})
q["answer_quality"] = "verified"; q["answer_ready"] = False; q["answer_ready_reason"] = ""
r = validate_trace(build_trace(bad))
ck("I6 能判红：verified 未 ready 且无原因", "I6" in r["hard_failures"], r["hard_failures"])

print("TOTAL", len(fails), "FAIL")
raise SystemExit(1 if fails else 0)

