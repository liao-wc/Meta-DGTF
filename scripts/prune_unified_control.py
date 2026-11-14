# -*- coding: utf-8 -*-
"""收敛 Super Agent 统一控制文件：超大历史会拖慢所有 run/status 请求。"""
import json, shutil, sys, time
from pathlib import Path
ROOT = Path(r"D:\\Meta-DGTF-道生三阶模型")
p = ROOT/"dgtf_memory"/"agent_console"/"super_agent_unified_control.json"
print("before_mb", round(p.stat().st_size/1e6, 1), flush=True)
backup = p.with_suffix(".json.bak_before_prune")
try:
    shutil.copy2(p, backup)
    print("backup", backup.name, flush=True)
except Exception as e:
    print("backup_failed", e, flush=True)
t0 = time.time()
data = json.loads(p.read_text(encoding="utf-8"))
latest = data.get("latest") or {}
runs = list(data.get("runs") or [])
print("loaded", len(runs), "runs in", round(time.time()-t0,1), "s", flush=True)
# 只保留最近 80 条，且去掉每条里可能巨大的内嵌字段
keep = []
DROP = ("recent_runs", "worker_dir", "route_decision", "components", "four_loop", "mandate", "source_context")
for r in runs[-80:]:
    if not isinstance(r, dict):
        continue
    r2 = {k: v for k, v in r.items() if k not in DROP}
    txt = json.dumps(r2, ensure_ascii=False)
    if len(txt) > 4000:
        r2.pop("final", None)
        r2["final"] = "[truncated]"
    keep.append(r2)
out = {"latest": latest, "runs": keep}
p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("after_mb", round(p.stat().st_size/1e6, 1), "kept", len(keep), "elapsed", round(time.time()-t0,1), flush=True)