#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""App UI send acceptance.

Two modes:
  auto (default)  : navigate with sa_autotest=1 -> App startRun() -> verify session
  keypress        : focus textarea, page_type, page_keypress(Enter) -> verify session

The session API is the source of truth; no post-send screenshot is required.
Exit 0 only when every run produces a session containing the run marker.
"""
from __future__ import annotations

import argparse
import json
import ssl
import sys
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import browser_mcp  # noqa: E402

BASE = "https://127.0.0.1:8765"
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(
    encoding="utf-8").strip()
CTX = ssl._create_unverified_context()


def api_get(path: str) -> dict:
    sep = "&" if "?" in path else "?"
    with urllib.request.urlopen(BASE + path + sep + "t=" + TOKEN,
                                context=CTX, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def sessions() -> list:
    return api_get("/api/sa/sessions").get("items") or []


def find_session(marker: str, started_at: float) -> dict:
    for item in sessions():
        text = (str(item.get("last_task") or "") + " " +
                str(item.get("title") or ""))
        if marker in text and float(item.get("updated_at") or 0) >= started_at - 5:
            return item
    return {}


def first_textarea(snapshot: str) -> str:
    import re
    m = re.search(r'<textarea node_id=(\d+)[^>]*placeholder="发给Meta-DGTF',
                  snapshot)
    return m.group(1) if m else ""


def poll_session(marker: str, started: float, timeout_s: float) -> dict:
    deadline = time.time() + max(5.0, float(timeout_s))
    while time.time() < deadline:
        time.sleep(1.0)
        found = find_session(marker, started)
        if found:
            return found
    return {}


def _desktop_cleanup_autotest() -> dict:
    """Close the autotest tab only if Edge's active tab is still ours.

    Safety: never send Ctrl+W unless the foreground page title is the
    autotest marker; otherwise report cleanup_skipped.
    """
    out = {"closed": False, "skipped": True, "reason": ""}
    try:
        from dgtf_super_agent.src import sa_desktop_mcp as dm
        cx = dm.DISPATCH["desktop_context"]({})
        wins = cx.get("windows") or []
        edge = next((w for w in wins
                     if "Edge" in str(w.get("title") or "")
                     or "Meta-DGTF" in str(w.get("title") or "")), None)
        if not edge:
            out["reason"] = "edge_window_not_found"
            return out
        dm.DISPATCH["desktop_focus"]({"title": edge["title"]})
        time.sleep(0.3)
        title = str((dm.DISPATCH["desktop_context"]({}).get(
            "foreground") or {}).get("title") or "")
        if "SA_AUTOTEST_READY" not in title:
            out["reason"] = "active_tab_not_autotest"
            return out
        dm.DISPATCH["desktop_hotkey"]({"keys": ["ctrl", "w"]})
        out["closed"] = True
        out["skipped"] = False
        time.sleep(0.4)
        return out
    except Exception as exc:  # noqa: BLE001
        out["reason"] = type(exc).__name__ + ": " + str(exc)[:160]
        return out


def run_once(question: str, timeout_s: float, mode: str) -> dict:
    marker = "UI_ACCEPT_" + uuid.uuid4().hex[:8]
    text = marker + " " + question
    started = time.time()
    tab_id = None
    result = {"ok": False, "mode": mode, "marker": marker,
              "question": text, "started_at": started, "stage": "start"}
    try:
        result["stage"] = "goto"
        if mode == "auto":
            url = (BASE + "/?t=" + TOKEN + "&sa_autotest=1&sa_auto_question="
                   + urllib.parse.quote(text))
            g = browser_mcp.goto(url)
            result["goto"] = {"ok": bool(g.get("ok"))}
            if not g.get("ok"):
                result["error"] = "goto_failed"
                return result
            tab_id = (g.get("result") or {}).get("tab_id")
            result["autotest"] = True
            result["stage"] = "verify"
            found = poll_session(marker, started, timeout_s)
            result["session"] = found
            result["ok"] = bool(found)
            result["stage"] = "done" if found else "session_not_found"
            return result
        # keypress mode (kept for future Browser MCP keyboard fixes)
        g = browser_mcp.goto(BASE + "/?t=" + TOKEN)
        result["goto"] = {"ok": bool(g.get("ok"))}
        if not g.get("ok"):
            result["error"] = "goto_failed"
            return result
        tab_id = (g.get("result") or {}).get("tab_id")
        time.sleep(2.5)
        result["stage"] = "dom"
        d = browser_mcp.dom()
        snap = str(((d.get("result") or {}) if isinstance(d.get("result"),
                                                          dict) else {}
                    ).get("snapshot") or "")
        ta = first_textarea(snap)
        result["textarea_node"] = ta
        if not ta:
            result["error"] = "textarea_not_found"
            return result
        browser_mcp.click(ta)
        time.sleep(0.3)
        result["stage"] = "type"
        browser_mcp.type_text(text)
        time.sleep(0.7)
        result["stage"] = "keypress"
        kp = browser_mcp.page_keypress(["Enter"])
        result["keypress"] = {"ok": bool(kp.get("ok")),
                              "tool": kp.get("tool"),
                              "result": str(kp.get("result") or "")[:300]}
        result["stage"] = "verify"
        found = poll_session(marker, started, timeout_s)
        result["session"] = found
        result["ok"] = bool(found)
        result["stage"] = "done" if found else "session_not_found"
        return result
    except Exception as exc:  # noqa: BLE001
        result["stage"] = "exception"
        result["error"] = type(exc).__name__ + ": " + str(exc)[:300]
        return result
    finally:
        # auto 模式用安全桌面清理（仅活动 tab 是 SA_AUTOTEST_READY 才关）；
        # keypress 模式仍走 Browser MCP close（可能卡住，故只用于手动诊断）。
        if mode == "auto":
            result["cleanup"] = _desktop_cleanup_autotest()
        else:
            try:
                if tab_id:
                    browser_mcp.close_tab(int(tab_id))
            except Exception:  # noqa: BLE001
                pass
        try:
            rec = browser_mcp.tabs_recover()
            result["recover_ok"] = bool(rec.get("ok"))
        except Exception as exc:  # noqa: BLE001
            result["recover_ok"] = False
            result["recover_error"] = str(exc)[:160]
        result["elapsed_ms"] = int((time.time() - started) * 1000)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--question", default="请用一句话说明本机 SA 在线状态")
    ap.add_argument("--timeout", type=float, default=30.0)
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--mode", choices=("auto", "keypress"), default="auto")
    ap.add_argument("--report", default="")
    args = ap.parse_args()
    runs = []
    for i in range(max(1, args.repeat)):
        r = run_once(args.question, args.timeout, args.mode)
        r["run"] = i + 1
        runs.append(r)
        print(("PASS" if r.get("ok") else "FAIL") + " run=%d mode=%s stage=%s elapsed=%sms marker=%s" % (
            r.get("run", 0), r.get("mode"), r.get("stage"),
            r.get("elapsed_ms", 0), r.get("marker")))
        if r.get("error"):
            print("  error:", r["error"])
        time.sleep(1.0)
    payload = {"schema": "meta_dgtf.app_ui_send_acceptance.v1",
               "ok": all(x.get("ok") for x in runs),
               "mode": args.mode, "runs": runs, "at": time.time()}
    if args.report:
        p = Path(args.report)
        if not p.is_absolute():
            p = ROOT / p
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                     encoding="utf-8")
        print("report:", p)
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
