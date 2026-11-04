# -*- coding: utf-8 -*-
"""IntentBench 对抗测试：逐条不变量注入违规，检查必定判红。零云。"""
from __future__ import annotations
import copy, glob, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2.formal.dgtf_core import build_trace, validate_trace  # noqa: E402

packs = sorted(glob.glob(str(ROOT / "outputs/*.packed.json")),
               key=lambda p: Path(p).stat().st_mtime, reverse=True)
pack = json.loads(Path(packs[0]).read_text(encoding="utf-8", errors="replace"))
fails = []
def ck(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)) if not ok else ""))
    if not ok: fails.append(name)

def mutate(fn):
    d = copy.deepcopy(pack)
    fn(d)
    return validate_trace(build_trace(d))

ck("I0：0 层 action 判红", "I0" in mutate(lambda d: d.setdefault("zero_contract", {}).update({"no_actions": False}))["hard_failures"])
ck("I1：1 层 action 判红", "I1" in mutate(lambda d: d.setdefault("one_contract", {}).update({"no_actions": False}))["hard_failures"])
ck("I2：删败方判红", "I2" in mutate(lambda d: d.setdefault("both_argument", {}).setdefault("argument_graph", {}).pop("defeated", None))["hard_failures"])
ck("I3：all 缺残余风险判红", "I3" in mutate(lambda d: d.setdefault("all_closure", {}).pop("residual_risks", None))["hard_failures"])
ck("I4：provenance 缺 git_sha 判红", "I4" in mutate(lambda d: d.setdefault("provenance", {}).update({"git_sha": ""}))["hard_failures"])
ck("I5：进入层 0 圈判红", "I5" in mutate(lambda d: d.setdefault("decision_trace", {}).setdefault("layers", {}).setdefault("0", {}).update({"entered": True, "rounds": 0, "stop": ""}))["hard_failures"])
print("TOTAL", len(fails), "FAIL")
raise SystemExit(1 if fails else 0)

