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
from dgtf_super_agent.src.mcp_client import MCPClient

CFG = json.loads((ROOT / "configs" / "mcp_desktop.json").read_text(encoding="utf-8"))["servers"]["sa-desktop"]
TOKEN = "MCP_CHAIN_SCRIPT_OK_20261129"

def main() -> int:
    target = ROOT / "tmp" / "mcp_chain_script.txt"
    target.write_text(TOKEN, encoding="utf-8")
    shot = ROOT / "tmp" / "mcp_chain_script.png"
    c = MCPClient("desktop", [CFG["command"], *CFG["args"]],
                  cwd=CFG["cwd"], env=CFG.get("env"), timeout=120)
    def call(name, args=None):
        r = c.call_tool(name, args or {})
        out = r.get("output", "")
        try:
            ans = str(json.loads(out).get("answer") or "")
        except Exception:
            ans = str(out)
        return {"ok": bool(r.get("ok")), "answer": ans}
    out = {}
    try:
        c.start()
        out["write"] = call("desktop_shell", {
            "command": 'Set-Content -Path "%s" -Value "%s"' % (target, TOKEN)})
        out["open"] = call("desktop_open_path", {"path": str(target)})
        time.sleep(2.5)
        w = call("desktop_windows")
        line = next((ln for ln in w["answer"].splitlines()
                     if "mcp_chain_script" in ln), "")
        out["find_window"] = {"ok": bool(line), "line": line}
        if line:
            import re
            m = re.search(r"- (.+?) \[(-?\d+),(-?\d+),(-?\d+),(-?\d+)\]", line)
            if m:
                out["focus"] = call("desktop_focus", {"title": m.group(1)})
                out["capture"] = call("desktop_capture", {"path": str(shot)})
                out["ocr"] = call("desktop_ocr", {"path": str(shot)})
                call("desktop_hotkey", {"keys": ["ctrl", "a"]})
                call("desktop_hotkey", {"keys": ["ctrl", "c"]})
                out["clipboard"] = call("desktop_shell", {
                    "command": 'powershell -NoProfile -Command "Get-Clipboard"'})
    finally:
        c.close()
    subprocess.run(["powershell", "-NoProfile", "-Command",
                    "Get-CimInstance Win32_Process | Where-Object {$_.Name -match 'Notepad' "
                    "-and $_.CommandLine -match 'mcp_chain_script'} | "
                    "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"],
                   capture_output=True, text=True)
    out["file_ok"] = target.is_file() and target.read_text(
        encoding="utf-8", errors="replace").strip() == TOKEN
    out["ocr_token"] = "ocr" in out and TOKEN in out["ocr"].get("answer", "")
    out["clipboard_token"] = ("clipboard" in out and
                              TOKEN in out["clipboard"].get("answer", ""))
    out["shot_ok"] = shot.is_file() and shot.stat().st_size > 1000
    out["ok"] = bool(out["file_ok"] and out["shot_ok"]
                     and (out["ocr_token"] or out["clipboard_token"]))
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
