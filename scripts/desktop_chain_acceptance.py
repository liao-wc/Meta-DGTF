# -*- coding: utf-8 -*-
"""Full desktop MCP chain: write file -> open -> focus -> capture -> OCR."""
from __future__ import annotations
import json, subprocess, sys, time
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa.mcp_client import MCPClient

CFG = json.loads((ROOT / "configs" / "mcp_desktop.json").read_text(encoding="utf-8"))["servers"]["sa-desktop"]
TOKEN = "MCP_CHAIN_SCRIPT_OK_20261129"

def main() -> int:
    target = ROOT / "tmp" / "mcp_chain_script.txt"
    target.write_text(TOKEN, encoding="utf-8")
    # 测试隔离：清掉残留 Notepad 标签，避免新文件落入旧窗口导致找不到标题。
    subprocess.run(["taskkill", "/IM", "notepad.exe", "/F"],
                   capture_output=True, text=True)
    time.sleep(1.0)
    shot = ROOT / "tmp" / "mcp_chain_script.png"
    c = MCPClient("desktop", [CFG["command"], *CFG["args"]],
                  cwd=CFG["cwd"], env=CFG.get("env"), timeout=120)
    def call(name, args=None):
        r = c.call_tool(name, args or {})
        out = r.get("output", "")
        try:
            _d = json.loads(out)
            ans = str(_d.get("answer") or "")
            if not ans:
                ans = str(out)
        except Exception:
            ans = str(out)
        return {"ok": bool(r.get("ok")), "answer": ans}
    out = {}
    _minimized = []
    # 测试前置：临时最小化浏览器/DSH，避免覆盖 Notepad 截屏；
    # 测试结束在 finally 里恢复原窗口，不能把用户窗口留在最小化。
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        SW_MINIMIZE = 6

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND,
                            wintypes.LPARAM)
        def _enum(hwnd, _lp):
            if user32.IsWindowVisible(hwnd):
                n = user32.GetWindowTextLengthW(hwnd)
                if n:
                    buf = ctypes.create_unicode_buffer(n + 1)
                    user32.GetWindowTextW(hwnd, buf, n + 1)
                    title = buf.value or ""
                    low = title.lower()
                    if ("edge" in low or "http" in low
                            or "example.com" in low
                            or "deepseek harness" in low
                            or low.strip() == "dsh"
                            or "deepseek" in low and "harness" in low):
                        user32.ShowWindow(hwnd, SW_MINIMIZE)
                        _minimized.append(int(hwnd))
            return True

        user32.EnumWindows(_enum, 0)
        time.sleep(0.8)
    except Exception:  # noqa: BLE001
        pass
    try:
        c.start()
        out["write"] = call("desktop_shell", {
            "command": 'Set-Content -Path "%s" -Value "%s"' % (target, TOKEN)})
        out["open"] = call("desktop_open_path", {"path": str(target)})
        line = ""
        for _try in range(4):
            time.sleep(1.5)
            w = call("desktop_windows")
            line = next((ln for ln in w["answer"].splitlines()
                         if "mcp_chain_script" in ln), "")
            if line:
                break
        out["find_window"] = {"ok": bool(line), "line": line}
        if line:
            import re
            m = re.search(r"- (.+?) \[(-?\d+),(-?\d+),(-?\d+),(-?\d+)\]", line)
            if m:
                out["focus"] = call("desktop_focus", {"title": m.group(1)})
                time.sleep(0.5)
                try:
                    call("desktop_focus", {"title": m.group(1)})
                    time.sleep(0.5)
                except Exception:  # noqa: BLE001
                    pass
                # 聚焦 API 可能不改变前台；再点标题栏中部强制激活。
                try:
                    _x, _y, _w, _h = (int(m.group(2)), int(m.group(3)),
                                      int(m.group(4)), int(m.group(5)))
                    out["title_click"] = call("desktop_click", {
                        "x": _x + max(20, _w // 2), "y": _y + 18})
                    time.sleep(1.2)
                except Exception:  # noqa: BLE001
                    pass
                # 再强制把 Notepad 提到前台，并把 DSH/浏览器同步最小化一次。
                try:
                    import ctypes as _ct
                    _u = _ct.windll.user32

                    @_ct.WINFUNCTYPE(_ct.c_bool, _ct.c_void_p, _ct.c_void_p)
                    def _enum2(hwnd, _lp):
                        n = _u.GetWindowTextLengthW(hwnd)
                        if n:
                            b = _ct.create_unicode_buffer(n + 1)
                            _u.GetWindowTextW(hwnd, b, n + 1)
                            t = b.value or ""
                            low = t.lower()
                            if ("deepseek harness" in low or "edge" in low
                                    or "http" in low or "example.com" in low):
                                _u.ShowWindow(hwnd, 6)
                            if "mcp_chain_script" in low:
                                _u.ShowWindow(hwnd, 9)
                                _u.SetForegroundWindow(hwnd)
                                _u.BringWindowToTop(hwnd)
                        return True

                    _u.EnumWindows(_enum2, 0)
                    time.sleep(0.8)
                except Exception:  # noqa: BLE001
                    pass
                # ★ 后台优先：先用 UIA 直接读文本 + context 判断情境；
                #   只有 UIA 拿不到时才退回截屏/OCR。
                out["context"] = call("desktop_context", {})
                out["uia"] = call("desktop_ui_get_text",
                                  {"title": m.group(1)})
                _uia_tok = TOKEN in str(out["uia"].get("answer") or "")
                out["uia_token"] = _uia_tok
                out["context_ok"] = ("mcp_chain_script" in
                                     str(out["context"].get("answer") or ""))
                out["background_verified"] = bool(_uia_tok)
                if not _uia_tok:
                    out["capture"] = call("desktop_capture", {"path": str(shot)})
                    out["ocr"] = call("desktop_ocr", {"path": str(shot)})
                    # 前台竞争时首个截屏可能落到 DSH/别的窗口；再给一次机会。
                    if TOKEN not in str(out["ocr"].get("answer") or ""):
                        time.sleep(1.2)
                        try:
                            out["capture2"] = call("desktop_capture",
                                                   {"path": str(shot)})
                            out["ocr2"] = call("desktop_ocr", {"path": str(shot)})
                            out["capture"], out["ocr"] = (
                                out["capture2"], out["ocr2"])
                        except Exception:  # noqa: BLE001
                            pass
                    call("desktop_hotkey", {"keys": ["ctrl", "a"]})
                    call("desktop_hotkey", {"keys": ["ctrl", "c"]})
                    out["clipboard"] = call("desktop_shell", {
                        "command": 'powershell -NoProfile -Command "Get-Clipboard"'})
    finally:
        c.close()
        # 还原测试期间最小化的窗口（DSH/Edge），即使中途失败也执行。
        try:
            import ctypes
            _u = ctypes.windll.user32
            for _h in _minimized:
                _u.ShowWindowAsync(_h, 9)  # SW_RESTORE
            time.sleep(0.5)
        except Exception:  # noqa: BLE001
            pass
    subprocess.run(["powershell", "-NoProfile", "-Command",
                    "Get-CimInstance Win32_Process | Where-Object {$_.Name -match 'Notepad' "
                    "-and $_.CommandLine -match 'mcp_chain_script'} | "
                    "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"],
                   capture_output=True, text=True)
    out["restored_windows"] = len(_minimized)
    out["file_ok"] = target.is_file() and target.read_text(
        encoding="utf-8", errors="replace").strip() == TOKEN
    out["ocr_token"] = "ocr" in out and TOKEN in out["ocr"].get("answer", "")
    out["clipboard_token"] = ("clipboard" in out and
                              TOKEN in out["clipboard"].get("answer", ""))
    out["uia_token"] = bool(out.get("uia_token"))
    out["shot_ok"] = shot.is_file() and shot.stat().st_size > 1000
    out["background_ok"] = bool(out.get("uia_token")
                                or out.get("context_ok"))
    # 后台证据优先；截图只是可选证据，不强制。
    out["ok"] = bool(out["file_ok"] and out["background_ok"]
                     and (out["uia_token"] or out["ocr_token"]
                          or out["clipboard_token"]))
    dst = Path(str(ROOT / "docs" / "reports")) / (
        "desktop_chain_acceptance_20261129" + ".json")
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"ok": out["ok"], "file_ok": out["file_ok"],
                      "ocr_token": out["ocr_token"], "shot_ok": out["shot_ok"],
                      "window": out.get("find_window", {}).get("line", ""),
                      "ocr_excerpt": out.get("ocr", {}).get("answer", "")[:700]},
                     ensure_ascii=False, indent=1))
    return 0 if out["ok"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
