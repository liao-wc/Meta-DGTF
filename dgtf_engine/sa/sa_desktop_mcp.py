# -*- coding: utf-8 -*-
"""Desktop MCP server: expose SA desktop eyes/hands over MCP stdio.

Tools: windows / focus / click / type / capture / ocr / app_launch / shell.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

TOOLS = []
DISPATCH = {}


def _tool(name, desc, props, required=()):
    return {"name": name, "description": desc,
            "inputSchema": {"type": "object", "properties": props,
                             "required": list(required)}}


def _out(text):
    return {"content": [{"type": "text", "text": str(text)[:20000]}]}


def _sa(task):
    from dgtf_engine.sa.arch import action_governor as ag
    from pathlib import Path
    r = ag.handle(task, {"permission": "danger-full-access",
                        "session_id": "mcp-desktop",
                        "root": str(Path(".").resolve())})
    if not r:
        return {"ok": False, "error": "not_handled", "task": task}
    ans = str(r.get("answer") or "")
    stop = str(r.get("stop_reason") or "")
    approval = (stop == "approval_required" or "已暂停执行" in ans
                or "确认请回复" in ans)
    return {"ok": bool(r.get("ok")) and not approval,
            "approval_required": approval, "answer": ans, "stop": stop}


def _windows(args):
    return _sa("窗口列表")


def _focus(args):
    title = str(args.get("title") or "").strip()
    if not title:
        return {"ok": False, "error": "title_required"}
    return _sa("聚焦窗口 " + title)


def _click(args):
    return _sa("点击 %d,%d" % (int(args.get("x") or 0),
                                 int(args.get("y") or 0)))


def _type(args):
    return _sa("输入文字：" + str(args.get("text") or ""))


def _exec(tool, tool_args):
    from dgtf_engine.sa.arch import action_governor as ag
    from pathlib import Path
    ok, text, _ev, _a, _r = ag._exec(
        tool, tool_args, {"permission": "danger-full-access",
                          "session_id": "mcp-desktop",
                          "root": str(Path(".").resolve())})
    return {"ok": bool(ok), "answer": text}


def _capture(args):
    path = str(args.get("path") or "").strip()
    return _exec("screen_capture", {"path": path} if path else {})


def _ocr(args):
    path = str(args.get("path") or "").strip()
    return _exec("screen_ocr", {"path": path} if path else {})


def _app_launch(args):
    app = str(args.get("app") or "").strip()
    if not app:
        return {"ok": False, "error": "app_required"}
    return _sa("打开 " + app)


def _open_path(args):
    path = str(args.get("path") or "").strip()
    if not path:
        return {"ok": False, "error": "path_required"}
    import os
    try:
        os.startfile(path)
        return {"ok": True, "answer": "已打开：" + path}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:200]}


def _close(args):
    title = str(args.get("title") or "").strip()
    if not title:
        return {"ok": False, "error": "title_required"}
    return _sa("关闭窗口 " + title)


def _hotkey(args):
    keys = args.get("keys") or ""
    if isinstance(keys, list):
        keys = "+".join(str(x) for x in keys)
    keys = str(keys).strip()
    if not keys:
        return {"ok": False, "error": "keys_required"}
    return _sa("按键 " + keys)


def _shell(args):
    cmd = str(args.get("command") or "").strip()
    if not cmd:
        return {"ok": False, "error": "command_required"}
    return _sa("运行命令：" + cmd)


# ── 原生控制：Windows UI Automation / 进程（非截屏） ──────────────
def _uia():
    try:
        import uiautomation as auto
        return auto
    except Exception:  # noqa: BLE001
        return None


def _find_window(title: str):
    auto = _uia()
    if auto is None:
        return None, "uiautomation_unavailable"
    low = str(title or "").strip().lower()
    try:
        root = auto.GetRootControl()
        for w in root.GetChildren():
            try:
                if low and low in str(w.Name or "").lower():
                    return w, ""
            except Exception:  # noqa: BLE001
                continue
    except Exception as exc:  # noqa: BLE001
        return None, "%s: %s" % (type(exc).__name__, str(exc)[:160])
    return None, "window_not_found"


def _ctrl_info(c) -> dict:
    try:
        r = c.BoundingRectangle
        rect = [int(r.left), int(r.top), int(r.right), int(r.bottom)]
    except Exception:  # noqa: BLE001
        rect = []
    return {"name": str(c.Name or "")[:200],
            "type": str(c.ControlTypeName or ""),
            "automation_id": str(c.AutomationId or ""),
            "class": str(c.ClassName or ""), "rect": rect}


def _ui_find(win, name="", automation_id="", control_type=""):
    want_n = str(name or "").lower()
    want_a = str(automation_id or "").lower()
    want_t = str(control_type or "").lower()

    def walk(c, depth):
        if depth <= 0:
            return None
        try:
            children = c.GetChildren()
        except Exception:  # noqa: BLE001
            return None
        for ch in children:
            try:
                n = str(ch.Name or "").lower()
                a = str(ch.AutomationId or "").lower()
                t = str(ch.ControlTypeName or "").lower()
                if ((want_n and want_n in n) or (want_a and want_a == a)
                        or (want_t and want_t in t and not want_n and not want_a)):
                    return ch
            except Exception:  # noqa: BLE001
                pass
            got = walk(ch, depth - 1)
            if got is not None:
                return got
        return None

    return walk(win, 14)


def _ui_tree(args):
    title = str(args.get("title") or "").strip()
    depth = max(1, min(8, int(args.get("depth") or 4)))
    limit = max(1, min(500, int(args.get("limit") or 200)))
    win, err = _find_window(title)
    if win is None:
        return {"ok": False, "error": err, "title": title}
    rows = []

    def walk(c, d):
        if d <= 0 or len(rows) >= limit:
            return
        try:
            children = c.GetChildren()
        except Exception:  # noqa: BLE001
            return
        for ch in children:
            if len(rows) >= limit:
                return
            rows.append(_ctrl_info(ch))
            walk(ch, d - 1)

    walk(win, depth)
    return {"ok": True, "verified": True,
            "window": str(win.Name or title)[:200],
            "count": len(rows), "controls": rows}


def _ui_get_text(args):
    title = str(args.get("title") or "").strip()
    win, err = _find_window(title)
    if win is None:
        return {"ok": False, "error": err, "title": title}
    name = str(args.get("name") or "")
    aid = str(args.get("automation_id") or "")
    ctrl = _ui_find(win, name=name, automation_id=aid) if (name or aid) else None
    if ctrl is None:
        ctrl = (_ui_find(win, control_type="document")
                or _ui_find(win, control_type="edit") or win)
    try:
        text = str(ctrl.GetValuePattern().Value or "")
    except Exception:  # noqa: BLE001
        try:
            text = str(ctrl.GetTextPattern().DocumentRange.GetText(20000) or "")
        except Exception:  # noqa: BLE001
            text = str(ctrl.Name or "")
    return {"ok": True, "verified": True, "text": text[:20000],
            "control": _ctrl_info(ctrl)}


def _ui_set_text(args):
    title = str(args.get("title") or "").strip()
    text = str(args.get("text") or "")
    win, err = _find_window(title)
    if win is None:
        return {"ok": False, "error": err, "title": title}
    name = str(args.get("name") or "")
    aid = str(args.get("automation_id") or "")
    ctrl = _ui_find(win, name=name, automation_id=aid) if (name or aid) else None
    if ctrl is None:
        ctrl = (_ui_find(win, control_type="edit")
                or _ui_find(win, control_type="document"))
    if ctrl is None:
        return {"ok": False, "error": "editable_control_not_found"}
    def _read_back():
        try:
            return str(ctrl.GetValuePattern().Value or "")
        except Exception:  # noqa: BLE001
            return ""
    try:
        ctrl.GetValuePattern().SetValue(text)
        got = _read_back()
        return {"ok": True, "method": "ValuePattern",
                "verified": got == text, "read_back": got,
                "control": _ctrl_info(ctrl)}
    except Exception:  # noqa: BLE001
        pass
    try:
        ctrl.SetFocus()
        ctrl.SendKeys("{Ctrl}a", waitTime=0.05)
        ctrl.SendKeys(text, waitTime=0.03)
        got = _read_back()
        return {"ok": True, "method": "SendKeys",
                "verified": got == text, "read_back": got,
                "control": _ctrl_info(ctrl)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:200])}


def _ui_click(args):
    title = str(args.get("title") or "").strip()
    win, err = _find_window(title)
    if win is None:
        return {"ok": False, "error": err, "title": title}
    ctrl = _ui_find(win, name=str(args.get("name") or ""),
                    automation_id=str(args.get("automation_id") or ""))
    if ctrl is None:
        return {"ok": False, "error": "control_not_found"}
    try:
        ctrl.GetInvokePattern().Invoke()
        return {"ok": True, "method": "InvokePattern", "control": _ctrl_info(ctrl)}
    except Exception:  # noqa: BLE001
        pass
    try:
        ctrl.Click()
        return {"ok": True, "method": "Click", "control": _ctrl_info(ctrl)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:200])}


def _process(args):
    import psutil
    action = str(args.get("action") or "list").strip().lower()
    if action == "list":
        rows = []
        for p in psutil.process_iter(["pid", "name", "exe"]):
            try:
                rows.append(p.info)
            except Exception:  # noqa: BLE001
                pass
        return {"ok": True, "count": len(rows), "processes": rows[:300]}
    if action == "start":
        import subprocess
        exe = str(args.get("exe") or "").strip()
        if not exe:
            return {"ok": False, "error": "exe_required"}
        argv = [exe]
        if isinstance(args.get("args"), list):
            argv += [str(x) for x in args["args"]]
        p = subprocess.Popen(argv, shell=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return {"ok": True, "pid": p.pid, "argv": argv}
    if action == "stop":
        pid = int(args.get("pid") or 0)
        if not pid:
            return {"ok": False, "error": "pid_required"}
        try:
            psutil.Process(pid).terminate()
            return {"ok": True, "pid": pid, "action": "terminate"}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:200])}
    return {"ok": False, "error": "unknown_action"}



# ── 应用级直接控制：Office COM（Excel/Word/PowerPoint） ─────────
def _office(args):
    app = str(args.get("app") or "").strip().lower()
    action = str(args.get("action") or "status").strip().lower()
    if action == "write_read":
        action = "write"
    path = str(args.get("path") or "").strip()
    if path:
        from pathlib import Path as _P
        path = str(_P(path).resolve())
    text = str(args.get("text") or args.get("value") or "")
    cell = str(args.get("cell") or "A1").strip() or "A1"
    if action not in ("write", "read", "status"):
        return {"ok": False, "error": "action_must_be_write_read_write_read_or_status"}
    progs = {"excel": "Excel.Application",
             "word": "Word.Application",
             "powerpoint": "PowerPoint.Application"}
    app = {"xlsx": "excel", "xls": "excel", "docx": "word",
           "doc": "word", "pptx": "powerpoint"}.get(app, app)
    prog = progs.get(app)
    if not prog:
        return {"ok": False, "error": "app_must_be_excel_word_powerpoint"}
    try:
        import comtypes.client as cc
        obj = cc.CreateObject(prog)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "com_create: %s: %s"
                % (type(exc).__name__, str(exc)[:200])}
    try:
        if app == "excel":
            try:
                obj.Visible = False
            except Exception:  # noqa: BLE001
                pass
            try:
                obj.DisplayAlerts = False
            except Exception:  # noqa: BLE001
                pass
            if action == "write":
                if not path:
                    return {"ok": False, "error": "path_required"}
                wb = obj.Workbooks.Add()
                ws = wb.Worksheets(1)
                ws.Range(cell).Value2 = text
                wb.SaveAs(path, FileFormat=51)
                got = ws.Range(cell).Value2
                wb.Close(SaveChanges=False)
                return {"ok": True, "verified": str(got) == text,
                        "app": "excel", "method": "COM",
                        "action": "write", "path": path, "cell": cell,
                        "value": str(got), "read_back": str(got)}
            if action == "read":
                if not path:
                    return {"ok": False, "error": "path_required"}
                wb = obj.Workbooks.Open(path)
                got = wb.Worksheets(1).Range(cell).Value2
                wb.Close(SaveChanges=False)
                return {"ok": True, "verified": True, "app": "excel",
                        "action": "read", "path": path, "cell": cell,
                        "value": str(got)}
        if app == "word":
            if action == "write":
                if not path:
                    return {"ok": False, "error": "path_required"}
                doc = obj.Documents.Add()
                doc.Content.Text = text
                doc.SaveAs2(path)
                got = str(doc.Content.Text or "")
                doc.Close(SaveChanges=False)
                return {"ok": True, "verified": text in got,
                        "app": "word", "method": "COM",
                        "action": "write", "path": path,
                        "value": got[:10000], "read_back": got[:1000]}
            if action == "read":
                if not path:
                    return {"ok": False, "error": "path_required"}
                doc = obj.Documents.Open(path)
                got = str(doc.Content.Text or "")
                doc.Close(SaveChanges=False)
                return {"ok": True, "verified": True, "app": "word",
                        "action": "read", "path": path,
                        "value": got[:10000]}
        return {"ok": True, "app": app, "action": "status",
                "name": str(getattr(obj, "Name", "")),
                "version": str(getattr(obj, "Version", ""))}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s"
                % (type(exc).__name__, str(exc)[:300])}
    finally:
        try:
            obj.Quit()
        except Exception:  # noqa: BLE001
            pass



# ── 显式 cmd / PowerShell 直接执行工具 ──────────────────────────
def _direct_shell(args, mode: str):
    import shutil
    import subprocess
    cmd = str(args.get("command") or "").strip()
    cwd = str(args.get("cwd") or "").strip() or None
    if not cmd:
        return {"ok": False, "error": "command_required"}
    try:
        timeout = max(1, min(600, int(args.get("timeout") or 120)))
    except Exception:  # noqa: BLE001
        timeout = 120
    if mode == "pwsh":
        exe = shutil.which("pwsh") or "powershell"
        argv = [exe, "-NoProfile", "-NonInteractive", "-Command", cmd]
    else:
        argv = ["cmd", "/c", cmd]
    try:
        p = subprocess.run(argv, cwd=cwd, capture_output=True, text=True,
                           encoding="utf-8", errors="replace",
                           timeout=timeout, shell=False)
        return {"ok": p.returncode == 0, "verified": p.returncode == 0,
                "shell": mode, "returncode": p.returncode,
                "stdout": (p.stdout or "")[:12000],
                "stderr": (p.stderr or "")[:4000]}
    except subprocess.TimeoutExpired as exc:
        return {"ok": False, "shell": mode, "error": "timeout",
                "stdout": str(exc.stdout or "")[:4000],
                "stderr": str(exc.stderr or "")[:2000]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "shell": mode,
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}


def _cmd(args):
    return _direct_shell(args, "cmd")


def _pwsh(args):
    return _direct_shell(args, "pwsh")


def _run(args):
    shell = str(args.get("shell") or "auto").strip().lower()
    if shell in ("auto", "powershell", "pwsh", "pws"):
        mode = "pwsh"
    elif shell in ("cmd", "command"):
        mode = "cmd"
    else:
        return {"ok": False, "error": "shell_must_be_auto_pwsh_or_cmd"}
    return _direct_shell(args, mode)



# ── 屏幕录制（ffmpeg gdigrab，过程证据） ──────────────────────
REC_STATE = Path(__file__).resolve().parents[2] / "dgtf_memory" / "recorder.json"


def _ffmpeg_exe():
    import shutil
    return shutil.which("ffmpeg") or "ffmpeg"


def _record(args):
    import subprocess
    import time as _t
    from pathlib import Path as _P
    action = str(args.get("action") or "clip").strip().lower()
    fps = max(5, min(30, int(args.get("fps") or 15)))
    seconds = max(1, min(300, int(args.get("seconds") or 10)))
    path = str(args.get("path") or "").strip()
    if not path:
        path = str(_P("tmp") / ("sa_rec_%s.mkv"
                                % _t.strftime("%Y%m%d_%H%M%S")))
    path = str(_P(path).resolve())
    _x = int(args.get("x") or 0)
    _y = int(args.get("y") or 0)
    _w = int(args.get("width") or 0)
    _h = int(args.get("height") or 0)
    _region = []
    if _w > 0 and _h > 0:
        _region = ["-offset_x", str(max(0, _x)),
                   "-offset_y", str(max(0, _y)),
                   "-video_size", "%dx%d" % (_w, _h)]
    _P(path).parent.mkdir(parents=True, exist_ok=True)
    if action == "status":
        try:
            rec = json.loads(REC_STATE.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            rec = {}
        pid = int(rec.get("pid") or 0)
        alive = False
        if pid:
            try:
                import psutil
                alive = psutil.pid_exists(pid)
            except Exception:  # noqa: BLE001
                alive = False
        return {"ok": True, "recording": alive, "pid": pid,
                "path": rec.get("path"), "started": rec.get("started")}
    if action == "start":
        # MKV 在 terminate 时可能只写 header；长录屏用 MPEG-TS 流式落盘。
        if _P(path).suffix.lower() not in (".ts", ".mpegts"):
            path = str(_P(path).with_suffix(".ts"))
        _P(path).parent.mkdir(parents=True, exist_ok=True)
        cmd = [_ffmpeg_exe(), "-hide_banner", "-loglevel", "error",
               "-nostdin", "-y", "-f", "gdigrab", "-framerate", str(fps)]
        cmd += _region
        cmd += ["-i", "desktop", "-c:v", "libx264", "-preset", "ultrafast",
               "-pix_fmt", "yuv420p", "-flush_packets", "1",
               "-muxdelay", "0", "-muxpreload", "0",
               "-f", "mpegts", path]
        log_path = path + ".log"
        try:
            _lf = open(log_path, "ab")
            p = subprocess.Popen(cmd, stdout=_lf, stderr=_lf,
                                 stdin=subprocess.DEVNULL,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:200])}
        try:
            REC_STATE.parent.mkdir(parents=True, exist_ok=True)
            REC_STATE.write_text(json.dumps(
                {"pid": p.pid, "path": path, "fps": fps,
                 "started": _t.time()}, ensure_ascii=False), encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
        return {"ok": True, "verified": p.poll() is None,
                "action": "start", "pid": p.pid,
                "path": path, "fps": fps, "log": log_path}
    if action == "stop":
        try:
            rec = json.loads(REC_STATE.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            rec = {}
        if rec.get("path"):
            path = str(rec.get("path") or "")
        pid = int(rec.get("pid") or 0)
        if pid:
            try:
                import psutil
                proc = psutil.Process(pid)
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except Exception:  # noqa: BLE001
                    proc.kill()
            except Exception:  # noqa: BLE001
                pass
        _t.sleep(1.0)
        size = _P(path).stat().st_size if _P(path).is_file() else 0
        return {"ok": size > 0, "verified": size > 0, "action": "stop",
                "pid": pid, "path": path, "bytes": size}
    if action in ("clip", "record"):
        cmd = [_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y",
               "-f", "gdigrab", "-framerate", str(fps)]
        cmd += _region
        cmd += ["-i", "desktop", "-c:v", "libx264", "-preset", "ultrafast",
               "-pix_fmt", "yuv420p", "-t", str(seconds), path]
        try:
            p = subprocess.run(cmd, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, text=True,
                               encoding="utf-8", errors="replace",
                               timeout=max(15, seconds + 20))
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:200])}
        size = _P(path).stat().st_size if _P(path).is_file() else 0
        return {"ok": p.returncode == 0 and size > 0,
                "verified": p.returncode == 0 and size > 0,
                "action": "clip", "path": path, "seconds": seconds,
                "fps": fps, "bytes": size,
                "returncode": p.returncode,
                "stderr": (p.stderr or "")[:1000]}
    return {"ok": False, "error": "action_must_be_clip_start_stop_status"}



# ── 原生窗口生命周期：打开/关闭/最小化/最大化/还原/激活 ─────────
def _win_find(title: str):
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    low = str(title or "").strip().lower()
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def _cb(hwnd, _lp):
        n = user32.GetWindowTextLengthW(hwnd)
        if n <= 0:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        t = buf.value or ""
        if low and low in t.lower():
            found.append((int(hwnd), t))
        return True

    user32.EnumWindows(_cb, 0)
    return found[0] if found else (0, "")


def _win_state(hwnd: int) -> dict:
    import ctypes
    user32 = ctypes.windll.user32
    if not hwnd:
        return {}
    return {"hwnd": int(hwnd),
            "visible": bool(user32.IsWindowVisible(hwnd)),
            "minimized": bool(user32.IsIconic(hwnd)),
            "maximized": bool(user32.IsZoomed(hwnd))}


def _window(args):
    import ctypes
    import os
    import subprocess
    import time as _t
    action = str(args.get("action") or "state").strip().lower()
    title = str(args.get("title") or "").strip()
    user32 = ctypes.windll.user32
    SW_MINIMIZE, SW_MAXIMIZE, SW_RESTORE = 6, 3, 9
    WM_CLOSE = 0x0010
    if action == "open":
        app = str(args.get("app") or "").strip()
        path = str(args.get("path") or "").strip()
        if path and os.path.isfile(path):
            os.startfile(path)
            return {"ok": True, "action": "open", "opened": path}
        if not app:
            return {"ok": False, "error": "app_or_path_required"}
        try:
            p = subprocess.Popen([app], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return {"ok": True, "action": "open", "pid": p.pid, "app": app}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:200])}
    if action == "list":
        return _windows({})
    if not title:
        return {"ok": False, "error": "title_required"}
    hwnd, real = _win_find(title)
    if not hwnd:
        return {"ok": False, "error": "window_not_found", "title": title}
    if action in ("state", "status"):
        out = _win_state(hwnd)
        out.update({"ok": True, "title": real})
        return out
    if action == "minimize":
        user32.ShowWindow(hwnd, SW_MINIMIZE)
    elif action == "maximize":
        user32.ShowWindow(hwnd, SW_MAXIMIZE)
    elif action in ("restore", "normal", "unminimize"):
        user32.ShowWindow(hwnd, SW_RESTORE)
    elif action in ("activate", "focus", "show", "display"):
        user32.ShowWindow(hwnd, SW_RESTORE)
        user32.SetForegroundWindow(hwnd)
        user32.BringWindowToTop(hwnd)
    elif action == "close":
        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
        _t.sleep(2.0)
        if user32.IsWindow(hwnd) and bool(args.get("force")):
            import psutil
            pid = ctypes.c_ulong()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            try:
                psutil.Process(int(pid.value)).terminate()
            except Exception:  # noqa: BLE001
                pass
            _t.sleep(0.5)
    else:
        return {"ok": False, "error": "action_must_be_open_list_state_minimize_maximize_restore_activate_close"}
    _t.sleep(0.4)
    st = _win_state(hwnd)
    _verified = True
    if action == "minimize":
        _verified = bool(st.get("minimized"))
    elif action == "maximize":
        _verified = bool(st.get("maximized"))
    elif action in ("restore", "normal", "unminimize", "activate", "focus"):
        _verified = not bool(st.get("minimized"))
    elif action == "close":
        _verified = not bool(user32.IsWindow(hwnd))
    st.update({"ok": True, "verified": bool(_verified), "action": action,
               "title": real})
    return st



# ── 情境感知：前台窗口/进程/光标/可见窗口/当前 Agent 状态 ─────────
def _context(args):
    import ctypes
    import json as _json
    import subprocess
    from ctypes import wintypes
    from pathlib import Path as _P
    user32 = ctypes.windll.user32
    out = {"ok": True}
    try:
        hwnd = int(user32.GetForegroundWindow())
        n = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        rect = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        info = {"hwnd": hwnd, "title": buf.value or "", "pid": int(pid.value),
                "rect": [int(rect.left), int(rect.top),
                         int(rect.right), int(rect.bottom)]}
        try:
            import psutil
            pr = psutil.Process(int(pid.value))
            info["process"] = pr.name()
            info["exe"] = pr.exe()
        except Exception:  # noqa: BLE001
            pass
        out["foreground"] = info
    except Exception as exc:  # noqa: BLE001
        out["foreground"] = {"error": "%s: %s" % (
            type(exc).__name__, str(exc)[:160])}
    try:
        pt = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        out["cursor"] = {"x": int(pt.x), "y": int(pt.y)}
    except Exception:  # noqa: BLE001
        out["cursor"] = {}
    wins = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def _enum(hwnd, _lp):
        if not user32.IsWindowVisible(hwnd):
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        if n <= 0:
            return True
        b = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, b, n + 1)
        t = b.value or ""
        if t.strip():
            wins.append({"hwnd": int(hwnd), "title": t[:200],
                         "foreground": int(hwnd) == int(
                             user32.GetForegroundWindow())})
        return True

    try:
        user32.EnumWindows(_enum, 0)
    except Exception:  # noqa: BLE001
        pass
    out["windows"] = wins[:20]
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=4)
        out["clipboard_head"] = (r.stdout or "").strip()[:1000]
    except Exception:  # noqa: BLE001
        out["clipboard_head"] = ""
    try:
        st = _json.loads((_P(__file__).resolve().parents[2] /
                          "dgtf_memory" / "autonomy" / "status.json")
                         .read_text(encoding="utf-8"))
        out["autonomy"] = {"state": st.get("state"),
                           "goal": (st.get("goal") or {}).get("title"),
                           "running": st.get("running")}
    except Exception:  # noqa: BLE001
        out["autonomy"] = {}
    out["verified"] = True
    return out



# ── 并行只读工具：context / windows / process，交叉校验 ─────────
_PARALLEL_ALLOW = {"desktop_context", "desktop_windows",
                   "desktop_process", "desktop_ui_tree",
                   "desktop_ui_get_text"}


def _parallel(args):
    import concurrent.futures
    from concurrent.futures import ThreadPoolExecutor
    tasks = args.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        return {"ok": False, "error": "tasks_required"}
    tasks = tasks[:4]
    def _compact(tool, res):
        """MCP 客户端输出有 12000 字上限；并行结果必须紧凑，避免截断成非法 JSON。"""
        if not isinstance(res, dict):
            return {"ok": False, "error": "non_dict_result"}
        out = dict(res)
        if tool == "desktop_process":
            rows = list(out.get("processes") or [])
            out.pop("processes", None)
            out["processes"] = rows[:30]
            out["processes_total"] = len(rows)
        elif tool == "desktop_ui_tree":
            rows = list(out.get("controls") or [])
            out.pop("controls", None)
            out["controls"] = rows[:30]
            out["controls_total"] = len(rows)
        elif tool == "desktop_ui_get_text":
            out["text"] = str(out.get("text") or "")[:2000]
            out["text_total"] = len(str(res.get("text") or ""))
        return out

    def _one(task):
        tool = str((task or {}).get("tool") or "")
        targs = (task or {}).get("args") or {}
        if tool not in _PARALLEL_ALLOW:
            return {"tool": tool, "ok": False,
                    "error": "tool_not_allowed_in_parallel"}
        fn = DISPATCH.get(tool)
        if not fn:
            return {"tool": tool, "ok": False, "error": "unknown_tool"}
        try:
            return {"tool": tool, "ok": True,
                    "result": _compact(tool, fn(targs))}
        except Exception as exc:  # noqa: BLE001
            return {"tool": tool, "ok": False,
                    "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
    with ThreadPoolExecutor(max_workers=min(4, len(tasks))) as ex:
        results = list(ex.map(_one, tasks))
    by = {r["tool"]: r.get("result") or {} for r in results if r.get("ok")}
    fg = by.get("desktop_context", {}).get("foreground") or {}
    _win_r = by.get("desktop_windows", {}) or {}
    wins = _win_r.get("windows") or []
    _win_answer = str(_win_r.get("answer") or "")
    procs = by.get("desktop_process", {}).get("processes") or []
    _win_lines = [ln for ln in _win_answer.splitlines()
                  if ln.strip().startswith("-")]
    cross = {"foreground_title": fg.get("title"),
             "window_count": len(wins) or len(_win_lines),
             "process_count": len(procs),
             "foreground_in_windows": bool(
                 fg.get("title") and (
                     any(str(w.get("title") or "") ==
                         str(fg.get("title") or "") for w in wins)
                     or str(fg.get("title") or "") in _win_answer))}
    return {"ok": all(bool(r.get("ok")) for r in results),
            "count": len(results), "results": results,
            "cross_check": cross, "verified": True}


def _register():
    rows = [
        ("desktop_windows", "列出本机窗口", {}, (), _windows),
        ("desktop_ui_tree", "UI Automation 读取窗口控件树（非截屏）",
         {"title": {"type": "string"}, "depth": {"type": "integer"},
          "limit": {"type": "integer"}}, ("title",), _ui_tree),
        ("desktop_ui_get_text", "UI Automation 直接读取控件文本",
         {"title": {"type": "string"}, "name": {"type": "string"},
          "automation_id": {"type": "string"}}, ("title",), _ui_get_text),
        ("desktop_ui_set_text", "UI Automation 直接设置控件文本",
         {"title": {"type": "string"}, "name": {"type": "string"},
          "automation_id": {"type": "string"}, "text": {"type": "string"}},
         ("title", "text"), _ui_set_text),
        ("desktop_ui_click", "UI Automation 直接点击控件",
         {"title": {"type": "string"}, "name": {"type": "string"},
          "automation_id": {"type": "string"}}, ("title",), _ui_click),
        ("desktop_parallel", "并行只读工具：context/windows/process/ui_tree/get_text，最多4个",
         {"tasks": {"type": "array", "items": {"type": "object"}}},
         ("tasks",), _parallel),
        ("desktop_context", "情境感知：前台窗口/进程/光标/可见窗口/剪贴板/自主状态",
         {}, (), _context),
        ("desktop_window", "窗口生命周期：open/close/minimize/maximize/restore/activate/state/list",
         {"action": {"type": "string"}, "title": {"type": "string"},
          "app": {"type": "string"}, "path": {"type": "string"},
          "force": {"type": "boolean"}}, (), _window),
        ("desktop_record", "录屏：action=clip/start/stop/status，path/seconds/fps",
         {"action": {"type": "string"}, "path": {"type": "string"},
          "seconds": {"type": "integer"}, "fps": {"type": "integer"},
          "x": {"type": "integer"}, "y": {"type": "integer"},
          "width": {"type": "integer"}, "height": {"type": "integer"}},
         (), _record),
        ("desktop_run", "统一执行入口：shell=auto/pwsh/cmd，回收 stdout/stderr/rc",
         {"shell": {"type": "string"}, "command": {"type": "string"},
          "cwd": {"type": "string"}, "timeout": {"type": "integer"}},
         ("command",), _run),
        ("desktop_cmd", "直接执行 cmd 命令并回收 stdout/stderr",
         {"command": {"type": "string"}, "cwd": {"type": "string"},
          "timeout": {"type": "integer"}}, ("command",), _cmd),
        ("desktop_pwsh", "直接执行 PowerShell 命令并回收 stdout/stderr",
         {"command": {"type": "string"}, "cwd": {"type": "string"},
          "timeout": {"type": "integer"}}, ("command",), _pwsh),
        ("desktop_office", "Office COM 直接控制（Excel/Word 写读）",
         {"app": {"type": "string"}, "action": {"type": "string"},
          "path": {"type": "string"}, "text": {"type": "string"},
          "cell": {"type": "string"}}, ("app",), _office),
        ("desktop_process", "原生进程列表/启动/停止",
         {"action": {"type": "string"}, "exe": {"type": "string"},
          "args": {"type": "array", "items": {"type": "string"}},
          "pid": {"type": "integer"}}, ("action",), _process),
        ("desktop_focus", "聚焦/激活窗口", {"title": {"type": "string"}},
         ("title",), _focus),
        ("desktop_click", "鼠标点击屏幕坐标",
         {"x": {"type": "integer"}, "y": {"type": "integer"}},
         ("x", "y"), _click),
        ("desktop_type", "在当前焦点输入文本", {"text": {"type": "string"}},
         ("text",), _type),
        ("desktop_capture", "截屏（可保存路径）",
         {"path": {"type": "string"}}, (), _capture),
        ("desktop_ocr", "对截图做 OCR", {"path": {"type": "string"}},
         (), _ocr),
        ("desktop_app_launch", "启动本机应用", {"app": {"type": "string"}},
         ("app",), _app_launch),
        ("desktop_open_path", "用关联应用打开文件/目录",
         {"path": {"type": "string"}}, ("path",), _open_path),
        ("desktop_close", "关闭窗口", {"title": {"type": "string"}},
         ("title",), _close),
        ("desktop_hotkey", "键盘热键",
         {"keys": {"type": "array", "items": {"type": "string"}}},
         ("keys",), _hotkey),
        ("desktop_shell", "运行本机命令",
         {"command": {"type": "string"}}, ("command",), _shell),
    ]
    for name, desc, props, req, fn in rows:
        TOOLS.append(_tool(name, desc, props, req))
        DISPATCH[name] = fn


_register()


def _reply(obj):
    try:
        text = json.dumps(obj, ensure_ascii=False)
    except Exception:  # noqa: BLE001
        text = json.dumps(obj, ensure_ascii=True)
    try:
        sys.stdout.write(text + "\n")
        sys.stdout.flush()
    except UnicodeEncodeError:
        sys.stdout.write(json.dumps(obj, ensure_ascii=True) + "\n")
        sys.stdout.flush()


def main():
    try:
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except Exception:
            continue
        mid = msg.get("id")
        method = str(msg.get("method") or "")
        params = msg.get("params") or {}
        if method == "initialize":
            _reply({"jsonrpc": "2.0", "id": mid, "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "meta-dgtf-desktop",
                                 "version": "0.1.0"}}})
        elif method == "notifications/initialized":
            continue
        elif method == "tools/list":
            _reply({"jsonrpc": "2.0", "id": mid,
                    "result": {"tools": TOOLS}})
        elif method == "tools/call":
            name = str(params.get("name") or "")
            args = params.get("arguments") or {}
            fn = DISPATCH.get(name)
            if fn is None:
                _reply({"jsonrpc": "2.0", "id": mid,
                        "error": {"code": -32602,
                                  "message": "unknown tool: " + name}})
                continue
            try:
                _reply({"jsonrpc": "2.0", "id": mid,
                        "result": _out(json.dumps(fn(args),
                                                  ensure_ascii=False))})
            except Exception as exc:  # noqa: BLE001
                _reply({"jsonrpc": "2.0", "id": mid,
                        "result": {"content": [{"type": "text",
                                                   "text": "error: " + str(exc)[:300]}],
                                   "isError": True}})
        elif method == "resources/list":
            _reply({"jsonrpc": "2.0", "id": mid,
                    "result": {"resources": []}})
        elif method == "prompts/list":
            _reply({"jsonrpc": "2.0", "id": mid,
                    "result": {"prompts": []}})
        elif mid is not None:
            _reply({"jsonrpc": "2.0", "id": mid,
                    "error": {"code": -32601,
                              "message": "unsupported: " + method}})


if __name__ == "__main__":
    main()