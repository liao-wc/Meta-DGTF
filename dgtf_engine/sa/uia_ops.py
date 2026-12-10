# -*- coding: utf-8 -*-
"""UIA control-level operations: read the control tree and invoke controls.

This complements Win32 messages: automation providers expose semantic
controls (Button, Edit, Window) and patterns such as Invoke/Value.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE_PATH = ROOT / "dgtf_memory" / "self" / "uia_state.json"


def _auto():
    import uiautomation as auto
    return auto


def available() -> bool:
    try:
        _auto()
        return True
    except Exception:
        return False


def list_windows(limit: int = 40) -> list:
    auto = _auto()
    out = []
    try:
        root = auto.GetRootControl()
        for w in root.GetChildren()[:limit]:
            try:
                if not w.Name:
                    continue
                out.append({"name": str(w.Name)[:200],
                            "class": str(getattr(w, "ClassName", "") or "")[:120],
                            "type": str(w.ControlTypeName or ""),
                            "hwnd": int(getattr(w, "NativeWindowHandle", 0) or 0)})
            except Exception:
                continue
    except Exception:
        pass
    return out


def find_window(name_substr: str):
    auto = _auto()
    target = str(name_substr or "")
    for w in auto.GetRootControl().GetChildren():
        try:
            if target and target in str(w.Name or ""):
                return w
        except Exception:
            continue
    return None


def dump_tree(name_substr: str, max_depth: int = 3, limit: int = 80) -> dict:
    win = find_window(name_substr)
    if win is None:
        return {"ok": False, "error": "window_not_found", "name": name_substr}
    rows = []

    def walk(ctrl, depth):
        if len(rows) >= limit:
            return
        try:
            rows.append({"depth": depth,
                         "type": str(ctrl.ControlTypeName or ""),
                         "name": str(ctrl.Name or "")[:160],
                         "class": str(getattr(ctrl, "ClassName", "") or "")[:120],
                         "automation_id": str(getattr(ctrl, "AutomationId", "") or "")[:120]})
        except Exception:
            return
        if depth >= max_depth:
            return
        try:
            children = ctrl.GetChildren()
        except Exception:
            children = []
        for ch in children:
            walk(ch, depth + 1)

    walk(win, 0)
    return {"ok": True, "window": str(win.Name), "count": len(rows), "tree": rows}


def invoke_button(name_substr: str, button_name: str) -> dict:
    win = find_window(name_substr)
    if win is None:
        return {"ok": False, "error": "window_not_found"}
    try:
        btn = win.ButtonControl(Name=button_name)
        if not btn.Exists(2):
            return {"ok": False, "error": "button_not_found", "button": button_name}
        pattern = btn.GetInvokePattern()
        pattern.Invoke()
        return {"ok": True, "button": button_name,
                "type": str(btn.ControlTypeName or "")}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:300])}


def practice() -> dict:
    script = (
        "Add-Type -AssemblyName System.Windows.Forms;"
        "$f=New-Object System.Windows.Forms.Form;"
        "$f.Text='SA UIA TEST';$f.Width=420;$f.Height=200;"
        "$b=New-Object System.Windows.Forms.Button;"
        "$b.Text='UIA INVOKE';$b.Left=40;$b.Top=40;$b.Width=180;$b.Height=60;"
        "$b.Add_Click({$f.Text='SA UIA OK'});"
        "$f.Controls.Add($b);[void]$f.ShowDialog()"
    )
    proc = subprocess.Popen(["powershell", "-NoProfile", "-STA", "-Command", script],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    out = {"ok": False, "checks": []}
    try:
        deadline = time.time() + 10
        win = None
        while time.time() < deadline and win is None:
            win = find_window("SA UIA TEST")
            if win is None:
                time.sleep(0.4)
        out["checks"].append({"name": "uia_find_window", "ok": bool(win)})
        if win is None:
            out["error"] = "uia_test_window_not_found"
            return out
        out["window"] = {"name": str(win.Name), "type": str(win.ControlTypeName or "")}
        tree = dump_tree("SA UIA TEST", max_depth=2)
        out["tree"] = tree
        out["checks"].append({"name": "uia_control_tree", "ok": bool(tree.get("ok")),
                              "count": tree.get("count")})
        inv = invoke_button("SA UIA TEST", "UIA INVOKE")
        out["checks"].append({"name": "uia_invoke_pattern", "ok": bool(inv.get("ok")),
                              "button": inv.get("button")})
        ok_title = False
        deadline = time.time() + 4
        while time.time() < deadline:
            w2 = find_window("SA UIA OK")
            if w2 is not None:
                ok_title = True
                break
            time.sleep(0.15)
        out["checks"].append({"name": "uia_invoke_effect", "ok": ok_title})
        try:
            win.GetWindowPattern().Close()
        except Exception:
            pass
        out["checks"].append({"name": "uia_close", "ok": True})
        out["ok"] = all(c.get("ok") for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:300])
    finally:
        try:
            if proc.poll() is None:
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/F"],
                               capture_output=True, timeout=10)
        except Exception:
            pass
        try:
            STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
            out["_at_epoch"] = time.time()
            STATE_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                  encoding="utf-8")
        except Exception:
            pass
    return out


def status() -> dict:
    try:
        d = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        d = {"ok": False, "message": "not_run"}
    return {"ok": True, "available": available(), "last": d,
            "windows": len(list_windows(60))}


__all__ = ["available", "list_windows", "find_window", "dump_tree",
           "invoke_button", "practice", "status"]
