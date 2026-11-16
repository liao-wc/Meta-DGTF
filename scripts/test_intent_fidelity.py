# -*- coding: utf-8 -*-
"""IntentBench v1 自测：真实用例 + 负向对照（强制违规必须判红）。"""
from __future__ import annotations
import copy, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2.formal.dgtf_core import build_trace, validate_pack, validate_trace  # noqa: E402

CASES = json.loads((ROOT / "artifacts/benchmarks/intent_fidelity_v1/cases.json").read_text(encoding="utf-8"))
packs = sorted((ROOT / "outputs").glob("*.packed.json"),
               key=lambda p: p.stat().st_mtime, reverse=True)

def pick(match):
    for p in packs:
        if match in p.name:
            return p
    return None

fails = []
def ck(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)) if not ok else ""))
    if not ok: fails.append(name)

# 1) 每个真实用例都能匹配到产物
for c in CASES["cases"]:
    ck("用例可匹配产物：" + c["id"], pick(c["pack_match"]) is not None, c["pack_match"])

# 2) 负向对照：把 0 层越权，0-hold 用例必须判红
p0 = pick("医药健康新规")
pack = json.loads(p0.read_text(encoding="utf-8", errors="replace"))
bad = copy.deepcopy(pack); bad.setdefault("zero_contract", {})["no_actions"] = False
r = validate_trace(build_trace(bad))
ck("负向：0 层 action ⇒ I0 FAIL", "I0" in r["hard_failures"], r["hard_failures"])

# 3) 负向：删掉 both 的 defeated ⇒ I2 FAIL
bad = copy.deepcopy(pack); bad.setdefault("both_argument", {}).setdefault("argument_graph", {}).pop("defeated", None)
r = validate_trace(build_trace(bad))
ck("负向：删败方 ⇒ I2 FAIL", "I2" in r["hard_failures"], r["hard_failures"])

# 4) 负向：all 缺残余风险 ⇒ I3 FAIL
bad = copy.deepcopy(pack); bad.setdefault("all_closure", {}).pop("residual_risks", None)
r = validate_trace(build_trace(bad))
ck("负向：all 缺残余风险 ⇒ I3 FAIL", "I3" in r["hard_failures"], r["hard_failures"])

# 5) 负向：进入层 0 圈 ⇒ I5 FAIL
bad = copy.deepcopy(pack); dt = bad.setdefault("decision_trace", {})
lay = dt.setdefault("layers", {}).setdefault("0", {})
lay["entered"] = True; lay["rounds"] = 0; lay["stop"] = ""
r = validate_trace(build_trace(bad))
ck("负向：递归圈数 0 ⇒ I5 FAIL", "I5" in r["hard_failures"], r["hard_failures"])

print("TOTAL", len(fails), "FAIL")
raise SystemExit(1 if fails else 0)

