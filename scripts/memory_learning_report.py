# -*- coding: utf-8 -*-
"""Summarize SA memory/learning state: outcomes, arms, modes, lessons."""
from __future__ import annotations
import json, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa.autonomy.memory import MemoryStore

store = MemoryStore(ROOT)
stats = store.stats()
recent = store.tail(500)
lessons = store.lessons(200)
all_rows = store.tail(5000)

def _is_retry_prompt(row):
    t = str(row.get("goal_title") or "")
    return ("重试" in t or "retry" in t.lower()
            or "证据先行" in t)

def _is_empty_action(row):
    eng = row.get("engine") or {}
    ev = row.get("evidence") or []
    return (str(row.get("outcome")) != "done"
            and not ev
            and int(eng.get("n_layers") or 0) <= 1)

real = [r for r in all_rows if not _is_retry_prompt(r)]
prompts = [r for r in all_rows if _is_retry_prompt(r)]
empty = [r for r in all_rows if _is_empty_action(r)]
effective = [r for r in all_rows
             if not _is_retry_prompt(r) and not _is_empty_action(r)]

def _rate(rows, key="outcome"):
    done = sum(1 for x in rows if str(x.get(key)) == "done")
    return {"runs": len(rows), "done": done,
            "rate": round(done / len(rows), 4) if rows else 0.0}

out = {
    "stats": stats,
    "real_vs_retry": {
        "all": _rate(all_rows),
        "real": _rate(real),
        "retry_prompt": _rate(prompts),
        "empty_action": _rate(empty),
        "effective": _rate(effective),
    },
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
