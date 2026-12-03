# -*- coding: utf-8 -*-
"""DNT calibration constants derived from docs/DNT_交付摘要_20261127.md.

Hard experimental facts:
- Commit Head (1) failed on real data (0.471): never trust it as confidence.
- Dual Stream delta is usable for number-level evidence on weak models,
  but not a general answer-quality metric.
- Novelty stop patience 2 is cheaper than 3.
- Phase permission (soft) is safer than prohibition.
"""
from __future__ import annotations

COMMIT_HEAD_TRUSTED = False
COMMIT_SUPPORT = 0.55
PENDING_SUPPORT = 0.20
NOVELTY_PATIENCE = 2
DELTA_NUMBER_TAU = 0.87
PHASE_DEFAULT = "soft"
PHASE_WRITE_PERMISSION_ONLY = True


def calibrate(plan: dict) -> dict:
    state = str((plan or {}).get("state") or "undecided")
    support = float((plan or {}).get("support") or 0.0)
    effective = state
    note = ""
    if state == "commit" and not COMMIT_HEAD_TRUSTED:
        effective = "pending"
        note = "commit_head_untrusted: 1 原语真实数据失效，降级 pending"
    elif state == "commit" and support < COMMIT_SUPPORT:
        effective = "pending"
        note = "commit_support_below_threshold"
    phase = str((plan or {}).get("phase") or PHASE_DEFAULT)
    if phase not in ("soft", "hard"):
        phase = PHASE_DEFAULT
    return {
        "schema": "dnt_calibration_v1",
        "raw_state": state,
        "effective_state": effective,
        "support": support,
        "commit_head_trusted": COMMIT_HEAD_TRUSTED,
        "phase": phase,
        "novelty_patience": NOVELTY_PATIENCE,
        "delta_number_tau": DELTA_NUMBER_TAU,
        "phase_write_permission_only": PHASE_WRITE_PERMISSION_ONLY,
        "note": note,
    }
