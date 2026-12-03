# -*- coding: utf-8 -*-
"""Trusted local permission profile.

This records that the owner granted the SA full access to local user-accessible
resources. It does not grant Windows administrator/UAC rights and does not
disable audit/rollback. It is a state record, not an OS privilege escalation.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "dgtf_memory" / "self" / "permissions.json"
BOUNDARIES = [
    "user-level Windows access only; UAC/admin elevation is not granted",
    "critical audit, rollback and action logs remain enabled",
    "no credential exfiltration and no destructive raw-disk/BIOS operations",
    "self-modification still uses worktree/tests/review where configured",
]


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def enable() -> dict:
    d = {"schema": "meta_dgtf.local_trust.v1", "enabled": True,
         "authority": "owner (user)", "scope": "all local user-accessible resources",
         "dsh_permission": "danger-full-access",
         "autonomy_self_modify": True,
         "learning_enabled": True,
         "recorded_at": _now(),
         "boundaries": BOUNDARIES}
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return d


def status() -> dict:
    try:
        d = json.loads(PATH.read_text(encoding="utf-8"))
        if isinstance(d, dict):
            return d
    except Exception:
        pass
    return {"schema": "meta_dgtf.local_trust.v1", "enabled": False,
            "scope": "", "boundaries": BOUNDARIES,
            "recorded_at": ""}


__all__ = ["enable", "status", "BOUNDARIES"]
