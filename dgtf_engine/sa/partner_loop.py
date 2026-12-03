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



def _deliver_daily_brief(root, today, st, dfile, out):
    """每天只推一次：把当日日报摘要放进 SA 消息（完整文件已落盘）。"""
    try:
        if dfile.is_file() and st.get("daily_brief_delivered") != today:
            body = dfile.read_text(encoding="utf-8", errors="replace")
            head = [ln for ln in body.splitlines() if ln.strip()][:7]
            from dgtf_engine.sa import self_messages as _sm
            _sm.push_sa(
                "SA 日报 " + today + " 已生成：\n" + "\n".join(head)
                + "\n\n完整报告：docs/reports/" + dfile.name
                + "\n回复「SA 日报」可查看全文。",
                kind="SA日报", refs=["docs/reports/" + dfile.name])
            st["daily_brief_delivered"] = today
            out["daily_brief_delivered"] = True
    except Exception as exc:
        out["daily_brief_push_error"] = "%s: %s" % (
            type(exc).__name__, str(exc)[:160])
    return out


def deliver_daily_brief(root=None):
    """供手动/测试触发一次当日日报汇报（不执行提案）。"""
    root = Path(root or ROOT)
    today = time.strftime("%Y-%m-%d")
    state_p = root / "dgtf_memory" / "autonomy" / "partner_loop.json"
    st = _json(state_p, {})
    out = {"ok": True, "date": today, "daily_brief_delivered": False}
    dfile = root / "docs" / "reports" / ("sa_daily_" + today.replace("-", "") + ".md")
    _deliver_daily_brief(root, today, st, dfile, out)
    try:
        st.setdefault("last_tick", time.strftime("%Y-%m-%dT%H:%M:%S"))
        state_p.parent.mkdir(parents=True, exist_ok=True)
        state_p.write_text(json.dumps(st, ensure_ascii=False, indent=1) + "\n",
                           encoding="utf-8")
    except Exception:
        pass
    return out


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
    _deliver_daily_brief(root, today, st, dfile, out)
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
        from dgtf_engine.sa import project_memory as pm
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
