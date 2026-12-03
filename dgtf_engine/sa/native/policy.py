# -*- coding: utf-8 -*-
"""Native takeover policy guard: mode/eligibility/circuit breaker.

Default mode is off. takeover is only allowed for read-only/research paths;
after repeated native failures the breaker opens and falls back to the
previous engine. State is a small JSON file (no secrets/content).
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

DEFAULT_MAX_FAILURES = 2
DEFAULT_COOLDOWN_S = 300.0


def mode(ctx=None) -> str:
    c = dict(ctx or {})
    raw = str(c.get("native_policy")
              or os.getenv("DGTF_SA_NATIVE_POLICY", "auto")).strip().lower()
    if raw in ("takeover", "on", "true", "1"):
        return "takeover"
    if raw in ("auto", "canary"):
        return "auto"
    if raw in ("shadow", "observe"):
        return "shadow"
    return "off"


def state_path(root=None) -> Path:
    override = str(os.getenv("DGTF_SA_NATIVE_STATE", "") or "").strip()
    if override:
        return Path(override)
    return Path(root or ".") / "dgtf_memory" / "native" / "policy_state.json"


def load_state(root=None) -> dict:
    p = state_path(root)
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save_state(d: dict, root=None) -> None:
    p = state_path(root)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        os.replace(tmp, p)
    except Exception:
        pass


def _max_failures() -> int:
    try:
        return max(1, int(os.getenv("DGTF_SA_NATIVE_MAX_FAILURES", "2") or 2))
    except Exception:
        return DEFAULT_MAX_FAILURES


def _cooldown_s() -> float:
    try:
        return max(1.0, float(os.getenv("DGTF_SA_NATIVE_COOLDOWN_S", "300") or 300))
    except Exception:
        return DEFAULT_COOLDOWN_S


def breaker_open(root=None, now: float | None = None) -> bool:
    st = load_state(root)
    until = float(st.get("cooldown_until") or 0)
    return until > float(now if now is not None else time.time())


def eligible(question: str, request: dict = None, ctx: dict = None,
             root=None) -> tuple:
    """Return (ok, why) for native takeover eligibility."""
    m = mode(ctx)
    if m == "off":
        return False, "native_policy=off"
    req = dict(request or {})
    c = dict(ctx or {})
    task = str(question or req.get("task") or "")
    low = task.lower()
    if c.get("dry_run"):
        return False, "dry_run"
    if req.get("images") or c.get("images"):
        return False, "images"
    if str(req.get("permission") or c.get("permission") or "") != "read-only" \
            and not any(w in low for w in (
                "完整研究", "深度研究", "深度分析", "全面调研", "整跑引擎",
                "生产链", "四层推理", "full research", "deep research")):
        return False, "not_readonly_or_research"
    if str(c.get("engine") or "").strip():
        return False, "explicit_engine"
    if breaker_open(root):
        return False, "native_breaker_open"
    return True, "readonly_research"


def record_result(ok: bool, root=None, elapsed_s: float = 0.0,
                  error: str = "") -> dict:
    st = load_state(root)
    now = time.time()
    st["runs"] = int(st.get("runs") or 0) + 1
    if ok:
        st["failures"] = 0
        st["cooldown_until"] = 0.0
        st["last_ok_at"] = now
        st["last_error"] = ""
    else:
        st["failures"] = int(st.get("failures") or 0) + 1
        st["last_error"] = str(error or "native_failed")[:300]
        if st["failures"] >= _max_failures():
            st["cooldown_until"] = now + _cooldown_s()
    st["last_result_at"] = now
    st["last_elapsed_s"] = round(float(elapsed_s or 0), 3)
    save_state(st, root)
    return dict(st)


def snapshot(root=None) -> dict:
    return {"mode": mode(), "state_path": str(state_path(root)),
            "breaker_open": breaker_open(root), "state": load_state(root)}
