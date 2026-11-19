# -*- coding: utf-8 -*-
"""启动链只读就绪检查：App → supervisor → 总守护 + 开机自启项现状。

只读，不创建/修改任何启动项或系统设置；用于评估“重启机器后能否自恢复”。
用法：python scripts/boot_readiness_check.py --json-out docs/boot_readiness_latest.json
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import ssl
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _pid_alive(pid) -> bool:
    try:
        pid = int(pid or 0)
    except Exception:
        return False
    if pid <= 0:
        return False
    try:
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
        if not h:
            return False
        code = ctypes.c_ulong()
        ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
        ctypes.windll.kernel32.CloseHandle(h)
        return int(code.value) == 259
    except Exception:
        return False


def _read_pid(p: Path) -> int:
    try:
        return int(p.read_text(encoding="utf-8", errors="replace").strip())
    except Exception:
        return 0


def _health() -> tuple:
    tok = ""
    try:
        tok = (ROOT / "dgtf_memory" / ".access_token").read_text(
            encoding="utf-8").strip()
    except Exception:
        pass
    url = "https://127.0.0.1:8765/api/health"
    if tok:
        url += "?t=" + tok
    try:
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen(url, timeout=8, context=ctx) as r:
            return int(r.status), ""
    except Exception as exc:
        return 0, "%s: %s" % (type(exc).__name__, str(exc)[:160])


def _shortcut_target(p: Path) -> str:
    if p.suffix.lower() == ".vbs":
        text = ""
        try:
            raw = p.read_bytes()
            for enc in ("utf-16", "utf-8-sig", "utf-8", "gbk"):
                try:
                    cand = raw.decode(enc)
                except Exception:
                    continue
                if ("WScript" in cand or "CreateObject" in cand
                        or "ws.Run" in cand):
                    text = cand
                    break
                if not text:
                    text = cand
        except Exception:
            return ""
        for line in text.splitlines():
            line = line.strip().lstrip("\ufeff")
            if line and not line.lower().startswith("set "):
                return line[:300]
        return ""
    if p.suffix.lower() == ".lnk":
        ps = ("[Console]::OutputEncoding="
              "[System.Text.UTF8Encoding]::new($false);"
              "$OutputEncoding=[System.Text.UTF8Encoding]::new($false);"
              "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%s');"
              "Write-Output ($s.TargetPath + ' ' + $s.Arguments)" %
              str(p).replace("'", "''"))
        try:
            r = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=10,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return (r.stdout or "").strip()[:300]
        except Exception:
            return ""
    return ""


def _startup_entries() -> list:
    appdata = os.getenv("APPDATA") or ""
    if not appdata:
        return []
    d = (Path(appdata) / "Microsoft" / "Windows" / "Start Menu"
         / "Programs" / "Startup")
    if not d.is_dir():
        return []
    out = []
    for p in d.iterdir():
        try:
            if p.is_file() and p.suffix.lower() in (".lnk", ".vbs", ".ps1",
                                                    ".bat", ".cmd"):
                out.append({"name": p.name, "target": _shortcut_target(p)})
        except Exception:
            continue
    return out


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default="")
    a = ap.parse_args()
    checks = []

    def ck(name, ok, detail="", hard=False):
        checks.append({"name": name, "ok": bool(ok),
                       "detail": str(detail)[:300], "hard": bool(hard)})

    code, err = _health()
    ck("App 8765 /api/health", code == 200, "code=%s %s" % (code, err),
       hard=True)
    sup_pid = _read_pid(ROOT / "dgtf_memory" / "app_supervisor.pid")
    ck("app_service_supervisor", _pid_alive(sup_pid),
       "pid=%s" % sup_pid, hard=True)
    hb = {}
    try:
        hb = json.loads((ROOT / "dgtf_memory" / "autonomy" /
                         "guardian_heartbeat.json").read_text(encoding="utf-8"))
    except Exception:
        pass
    _age = (time.time() - float(hb.get("ts") or 0)) if hb.get("ts") else None
    ck("SA 总守护（chief）",
       bool(hb.get("pid") and _pid_alive(hb.get("pid"))
            and not hb.get("stopped")
            and _age is not None and _age <= 120),
       "pid=%s age_s=%s stopped=%s" % (
           hb.get("pid"), round(_age, 1) if _age is not None else None,
           hb.get("stopped")), hard=True)
    for rel in ("scripts/start_app.ps1", "scripts/app_service_supervisor.py",
                "scripts/autonomy_daemon.py", "dgtf_app/server.py"):
        ck("脚本存在：" + rel, (ROOT / rel).is_file(), rel, hard=True)
    stop = (ROOT / "dgtf_memory" / "autonomy" / "STOP").exists()
    ck("STOP 标记不存在", not stop, "STOP=%s" % stop, hard=True)

    startup = _startup_entries()
    _targets = " | ".join("%s=>%s" % (x["name"], x["target"])
                          for x in startup)[:250]
    ck("开机自启项（只读检测）", bool(startup),
       _targets or "none; 需人工确认后创建，本脚本不修改系统", hard=False)
    _all = " ".join(x["target"] for x in startup).lower()
    _app_boot = any(k in _all for k in ("launcher.py", "server.py",
                                        "start_app", "app_service_supervisor"))
    _guard_boot = "autonomy_daemon" in _all
    ck("启动链覆盖（App/守护）", bool(_app_boot and _guard_boot),
       "app_boot=%s guard_boot=%s" % (_app_boot, _guard_boot), hard=False)

    hard_ok = all(c["ok"] for c in checks if c["hard"])
    out = {"schema": "dgtf.boot_readiness.v1",
           "ok": bool(hard_ok),
           "boot_persistence": bool(startup),
           "startup_entries": startup,
           "app_boot": bool(_app_boot),
           "guard_boot": bool(_guard_boot),
           "checks": checks,
           "recommendation": (
               "启动项已存在且覆盖 App/守护；如链路有变请复核目标。"
               if (_app_boot and _guard_boot)
               else "当前链可在手动启动后自愈；开机自启需人工确认后补齐"
                    "（App→supervisor→总守护），本脚本只读不修改系统。"),
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}
    if a.json_out:
        p = ROOT / a.json_out
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                     encoding="utf-8")
    print("BOOT READY", out["ok"], "persistence", out["boot_persistence"])
    for c in checks:
        print(("PASS" if c["ok"] else "FAIL") +
              (" [hard]" if c["hard"] else ""), c["name"], "-", c["detail"])
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
