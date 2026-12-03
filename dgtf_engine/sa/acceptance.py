# -*- coding: utf-8 -*-
"""SA 阶段性验收投影：把 DSH 复用、运行数据、审批、计划、任务板聚合成一个只读报告。

不执行测试、不启动外部进程；仅读取 SA 自己生成的持久状态，供 App/运维查看。
"""
from __future__ import annotations

import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _config(root=None) -> dict:
    try:
        p = Path(root or ROOT) / "dgtf_memory" / "agent_console" / "config.json"
        if p.is_file():
            obj = json.loads(p.read_text(encoding="utf-8"))
            return obj if isinstance(obj, dict) else {}
    except Exception:
        pass
    return {}


def report(root=None) -> dict:
    base = Path(root or ROOT)
    checks = []
    dsh = {}
    try:
        from dgtf_engine.sa.dsh_reuse import inventory as _dsh_inv
        inv = _dsh_inv(base)
        matrix = inv.get("reuse_matrix") or []
        dsh = {
            "dsh_version": (inv.get("dsh") or {}).get("version"),
            "package_count": inv.get("package_count"),
            "imported_skills": [x.get("name") for x in inv.get("imported_skills") or []],
            "implemented": [x.get("id") for x in matrix if x.get("status") == "implemented"],
            "partial": [x.get("id") for x in matrix if x.get("status") == "partial"],
            "planned": [x.get("id") for x in matrix if x.get("status") == "planned"],
            "snapshot": inv.get("snapshot"),
        }
        checks.append({"name": "dsh_snapshot", "ok": bool(inv.get("package_count"))})
        checks.append({"name": "imported_skills", "ok": bool(dsh["imported_skills"])})
    except Exception as exc:  # noqa: BLE001
        checks.append({"name": "dsh_inventory", "ok": False,
                       "error": str(exc)[:200]})

    retention = {}
    try:
        from dgtf_engine.sa.retention import state as _ret_state
        retention = _ret_state(base)
        checks.append({"name": "retention",
                       "ok": retention.get("spill", {}).get("files", 0) <= 200})
    except Exception:
        pass

    approval = {}
    try:
        from dgtf_super_agent.src.approval_audit import summary as _ap_sum
        approval = _ap_sum(base)
    except Exception:
        pass

    workflow = {}
    try:
        from dgtf_engine.sa.workflow_job_store import (
            list_recent as _wf_list, reconcile as _wf_reconcile)
        stale = _wf_reconcile(600, root=base)
        workflow = {"stale": stale, "recent": _wf_list(5, root=base)}
    except Exception:
        pass

    plans = []
    try:
        from dgtf_engine.sa.autonomy_driver import plans as _plans
        plans = (_plans(10).get("plans") or [])
    except Exception:
        pass

    team = {}
    try:
        from dgtf_engine.sa.team_tasks import ls as _tt_ls, ready as _tt_ready
        team = {"list": _tt_ls(base, limit=10),
                "ready": _tt_ready(base)[:10]}
    except Exception:
        pass

    jobs = {}
    try:
        from dgtf_engine.sa.job_registry import list_jobs as _jobs_list
        jobs = _jobs_list(limit=30)
    except Exception:
        pass

    cfg = _config(base)
    return {
        "ok": all(bool(x.get("ok")) for x in checks) if checks else False,
        "generated_at": time.time(),
        "dsh": dsh,
        "features": {
            "implemented": len(dsh.get("implemented") or []),
            "partial": len(dsh.get("partial") or []),
            "planned": len(dsh.get("planned") or []),
        },
        "config": {
            "profile": cfg.get("profile") or "standard",
            "permission": cfg.get("permission") or "workspace-write",
            "permission_preset": cfg.get("permission_preset") or "",
            "model": cfg.get("model") or "",
        },
        "retention": retention,
        "approval": approval,
        "workflow_jobs": workflow,
        "plans": plans,
        "team_tasks": team,
        "jobs": jobs,
        "checks": checks,
    }
