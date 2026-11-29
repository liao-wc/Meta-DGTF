# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import hybrid_dispatch  # noqa: E402
r = hybrid_dispatch.run()
print(json.dumps({"ok": r["ok"], "task_id": r["task_id"],
                  "det": r["deterministic"].get("verdict"),
                  "cloud": r["cloud"].get("verdict"),
                  "cloud_tokens": (r["cloud"].get("usage") or {}).get(
                      "total_tokens")}, ensure_ascii=False))
raise SystemExit(0 if r["ok"] else 1)
