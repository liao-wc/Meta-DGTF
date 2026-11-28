# -*- coding: utf-8 -*-
"""Summarize SA memory/learning state: outcomes, arms, modes, lessons."""
from __future__ import annotations
import json, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src.autonomy.memory import MemoryStore

store = MemoryStore(ROOT)
stats = store.stats()
recent = store.tail(500)
lessons = store.lessons(200)
out = {
    "stats": stats,
    "recent": {
        "rows": len(recent),
        "outcomes": dict(Counter(str(r.get("outcome")) for r in recent)),
        "planner_arms": dict(Counter(
            str((r.get("result") or {}).get("meta", {}).get("planner_arm")
                or "") for r in recent)),
        "hybrid_modes": dict(Counter(
            str(((r.get("result") or {}).get("meta", {}) or {})
                .get("hybrid", {}).get("mode") or "") for r in recent)),
    },
    "lessons": {"count": len(lessons),
                "latest": lessons[:10]},
}
# arm cost windows if present
try:
    st = store.stats()
    out["arm_windows"] = st.get("arm_windows") or st.get("arms") or {}
except Exception:
    pass
dst = ROOT / "docs" / "reports" / "memory_learning_20261129.json"
dst.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: out[k] for k in ("stats",)}, ensure_ascii=False)[:1200])
print(json.dumps(out["recent"], ensure_ascii=False))
print("lessons", len(lessons))
