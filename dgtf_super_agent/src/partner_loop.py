# -*- coding: utf-8 -*-
"""Partner loop: daily brief, optional safe proposal execution, portfolio refresh."""
from __future__ import annotations
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _json(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return default if default is not None else {}


def _at_or_after(hhmm):
    try:
        h, m = [int(x) for x in str(hhmm or "00:00").split(":")[:2]]
    except Exception:
        h, m = 0, 0
    now = time.localtime()
    return (now.tm_hour, now.tm_min) >= (h, m)


def tick(root=None):
    root = Path(root or ROOT)
    today = time.strftime("%Y-%m-%d")
    state_p = root / "dgtf_memory" / "autonomy" / "partner_loop.json"
    st = _json(state_p, {})
    out = {"ok": True, "date": today, "daily_brief": False,
           "auto_execute": None, "portfolio": None}
    from dgtf_engine.sa import chat_orchestrator as co
    dfile = root / "docs" / "reports" / ("sa_daily_" + today.replace("-", "") + ".md")
    _pol0 = _json(root / "dgtf_memory" / "autonomy_policy.json", {})
    _at = str(_pol0.get("daily_brief_at") or "00:00")
    if not dfile.is_file() and _at_or_after(_at):
        try:
            r = co._sa_daily_brief_task("SA 日报")
            out["daily_brief"] = bool(r and r.get("ok"))
        except Exception as exc:
            out["daily_brief_error"] = "%s: %s" % (type(exc).__name__, str(exc)[:160])
    pol = _json(root / "dgtf_memory" / "autonomy_policy.json", {})
    if pol.get("auto_execute_low_risk"):
        try:
            e = co._proposal_execute_task("提案执行")
            out["auto_execute"] = {"ok": bool(e and e.get("ok")),
                                   "executed": len((e or {}).get("executed") or [])}
        except Exception as exc:
            out["auto_execute"] = {"ok": False,
                                   "error": "%s: %s" % (type(exc).__name__,
                                                        str(exc)[:160])}
    try:
        from dgtf_super_agent.src import project_memory as pm
        p = pm.portfolio(root)
        out["portfolio"] = {"overall": p.get("overall"), "count": p.get("count")}
    except Exception:
        pass
    st.update({"last_tick": time.strftime("%Y-%m-%dT%H:%M:%S"),
               "today": today, "last": out})
    try:
        state_p.parent.mkdir(parents=True, exist_ok=True)
        state_p.write_text(json.dumps(st, ensure_ascii=False, indent=1) + "\n",
                           encoding="utf-8")
    except Exception:
        pass
    return out
