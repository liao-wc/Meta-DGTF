#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Real App UI send: SA mode + type + desktop Enter + safe tab cleanup."""
from __future__ import annotations
import argparse, json, re, ssl, sys, time, urllib.request, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import browser_mcp  # noqa: E402
from dgtf_super_agent.src import sa_desktop_mcp as dm  # noqa: E402

BASE = "https://127.0.0.1:8765"
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context()

def api_sessions():
    with urllib.request.urlopen(BASE + "/api/sa/sessions?t=" + TOKEN,
                                context=CTX, timeout=20) as r:
        return json.loads(r.read().decode("utf-8", "replace")).get("items") or []

def focus_edge():
    wins = (dm.DISPATCH["desktop_context"]({}).get("windows") or [])
    edge = next((w for w in wins if "Edge" in str(w.get("title") or "")
                 or "Meta-DGTF" in str(w.get("title") or "")), None)
    if not edge:
        return ""
    dm.DISPATCH["desktop_focus"]({"title": edge["title"]})
    time.sleep(0.35)
    return str((dm.DISPATCH["desktop_context"]({}).get("foreground") or {}
                ).get("title") or "")

def cleanup():
    out = {"closed": False, "reason": ""}
    try:
        t = focus_edge()
        if "SA_UITEST_READY" not in t:
            out["reason"] = "active_tab_not_marker:" + t[:80]
            return out
        dm.DISPATCH["desktop_hotkey"]({"keys": ["ctrl", "w"]})
        out["closed"] = True
        time.sleep(0.4)
    except Exception as exc:  # noqa: BLE001
        out["reason"] = type(exc).__name__ + ": " + str(exc)[:160]
    return out

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--question", default="请用一句话说明本机 SA 在线状态")
    ap.add_argument("--timeout", type=float, default=30.0)
    ap.add_argument("--confirm-paid", action="store_true",
                    help="显式允许点击付费确认；默认关闭，避免误花钱")
    ap.add_argument("--report", default="")
    a = ap.parse_args()
    marker = "UI_REAL_" + uuid.uuid4().hex[:8]
    q = marker + " " + a.question
    started = time.time()
    res = {"schema": "meta_dgtf.app_real_ui_send.v1", "marker": marker,
           "question": q, "stage": "start"}
    try:
        g = browser_mcp.goto(BASE + "/?t=" + TOKEN
                             + "&sa_uitest=1&sa_budget_mode=local_only")
        res["goto_ok"] = bool(g.get("ok"))
        tab = (g.get("result") or {}).get("tab_id")
        if not g.get("ok"):
            res["error"] = "goto_failed"
            return 1
        time.sleep(2.5)
        # SA 首页先真实点击 Super Agent 展开输入区
        focus_edge()
        dm.DISPATCH["desktop_click"]({"x": 545, "y": 644})
        time.sleep(1.2)
        node = ""
        for _try in range(8):
            d = browser_mcp.dom()
            snap = str(((d.get("result") or {}) if isinstance(d.get("result"),
                                                              dict) else {}
                        ).get("snapshot") or "")
            m = re.search(r'<textarea node_id=(\d+)[^>]*placeholder="(?:发给Meta-DGTF|Super Agent：)',
                          snap)
            if m:
                node = m.group(1)
                break
            time.sleep(0.8)
        if not node:
            res["error"] = "textarea_not_found"
            return 1
        browser_mcp.click(node)
        time.sleep(0.25)
        res["stage"] = "type"
        browser_mcp.type_text(q)
        time.sleep(0.4)
        res["stage"] = "send"
        t = focus_edge()
        res["active_title"] = t
        browser_mcp.click(node)
        time.sleep(0.25)
        # 真实鼠标点击“开始深究/发送”箭头（SA 输入框右侧）
        res["send_click"] = dm.DISPATCH["desktop_click"]({"x": 1430,
                                                         "y": 630})
        time.sleep(1.2)
        if a.confirm_paid:
            # 显式 --confirm-paid 才点“确定”；默认不碰，避免真实付费运行。
            res["confirm_click"] = dm.DISPATCH["desktop_click"]({"x": 1123,
                                                                  "y": 272})
        else:
            res["confirm_skipped"] = "paid_confirmation_not_accepted"
        res["stage"] = "verify"
        deadline = time.time() + max(5.0, a.timeout)
        found = {}
        while time.time() < deadline and not found:
            time.sleep(1.0)
            for it in api_sessions():
                text = (str(it.get("last_task") or "") + " "
                        + str(it.get("title") or ""))
                if marker in text and float(it.get("updated_at") or 0) >= started - 5:
                    found = it
                    break
        res["session"] = found
        res["ok"] = bool(found)
        res["stage"] = "done" if found else "session_not_found"
        res["tab_id"] = tab
        return 0 if found else 1
    except Exception as exc:  # noqa: BLE001
        res["stage"] = "exception"
        res["error"] = type(exc).__name__ + ": " + str(exc)[:300]
        return 1
    finally:
        res["cleanup"] = cleanup()
        res["elapsed_ms"] = int((time.time() - started) * 1000)
        if a.report:
            p = Path(a.report)
            if not p.is_absolute():
                p = ROOT / p
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(res, ensure_ascii=False, indent=1),
                         encoding="utf-8")
        print(json.dumps({"ok": res.get("ok"), "stage": res.get("stage"),
                          "elapsed_ms": res.get("elapsed_ms"),
                          "cleanup": res.get("cleanup"), "report": a.report},
                         ensure_ascii=False))

if __name__ == "__main__":
    raise SystemExit(main())
