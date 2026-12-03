"""Read-only EML playbook visibility for Super Agent."""
from __future__ import annotations

import json
import time
from pathlib import Path


def _playbook(root):
    return Path(root) / "dgtf_memory" / "playbook.jsonl"


def status(root="."):
    p = _playbook(root)
    out = {"ok": p.is_file(), "path": str(p), "total": 0,
           "active": 0, "shadow": 0, "retired": 0,
           "kinds": {}, "active_actions": [], "updated": 0}
    if not p.is_file():
        return out
    try:
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            out["total"] += 1
            st = str(row.get("status") or "")
            if st == "active":
                out["active"] += 1
                out["active_actions"].append({
                    "id": row.get("id"), "kind": row.get("kind"),
                    "action": row.get("action"), "why": str(row.get("why") or "")[:220],
                    "n": row.get("n_evidence") or 0})
            elif st == "shadow":
                out["shadow"] += 1
            elif st == "retired":
                out["retired"] += 1
            k = str(row.get("kind") or "unknown")
            out["kinds"][k] = out["kinds"].get(k, 0) + 1
            out["updated"] = max(out["updated"], float(row.get("t_written") or 0))
    except Exception as exc:
        out["ok"] = False
        out["error"] = str(exc)
    out["active_actions"] = out["active_actions"][-12:]
    return out


def hints(root=".", limit=5):
    d = status(root)
    return {"ok": d.get("ok"), "active": d.get("active"),
            "hints": d.get("active_actions", [])[:max(1, int(limit or 5))],
            "updated": d.get("updated") or time.time()}
