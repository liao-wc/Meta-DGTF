# -*- coding: utf-8 -*-
"""I5 元数据补全（构造性）：真实产物去掉 decision_trace 的 rounds/stop，
必须触发 I5；fill_missing_view_metadata 后 I5 消失，且 rounds/stop 被补回。"""
import json
import sys
from pathlib import Path

ROOT = Path(".").resolve()
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2.view_metadata import fill_missing_view_metadata  # noqa: E402
from dgtf_v2.formal.dgtf_core import validate_pack  # noqa: E402

d = json.loads((ROOT / "_audit_tmp/evidence/20261106_065639_规则如何影响创新.packed.json")
               .read_text(encoding="utf-8"))
layers = (d.get("decision_trace") or {}).get("layers") or {}
stripped = 0
for row in layers.values():
    if isinstance(row, dict) and row.get("entered"):
        row["rounds"] = 0
        row["stop"] = ""
        stripped += 1
assert stripped >= 1, layers
before = validate_pack(d)
assert "I5" in before["hard_failures"], before
out = fill_missing_view_metadata(d)
after = validate_pack(out)
assert "I5" not in after["hard_failures"], after
row0 = out["decision_trace"]["layers"].get("0") or {}
assert int(row0.get("rounds") or 0) >= 1, row0
assert str(row0.get("stop") or "").strip(), row0
print("TOTAL 0 FAIL decision_trace fill removes I5 from real pack (constructed)")

