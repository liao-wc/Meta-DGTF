# -*- coding: utf-8 -*-
"""App 启动归因探针：轮询 8765 监听 pid，变化时抓 parent 命令行。

诊断用；默认运行 20 分钟后退出，日志 dgtf_memory/app_start_watch.jsonl。
"""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "dgtf_memory" / "app_start_watch.jsonl"


def app_pid() -> int:
    try:
        r = subprocess.run(["netstat", "-ano", "-p", "tcp"],
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=5)
        for line in (r.stdout or "").splitlines():
            p = line.split()
            if (len(p) >= 5 and p[1].endswith(":8765")
                    and p[3].upper() in ("LISTENING", "侦听")):
                try:
                    return int(p[4])
                except Exception:
                    continue
    except Exception:
        pass
    return 0


def cim(pid: int):
    if not pid:
        return None
    ps = ("Get-CimInstance Win32_Process -Filter \"ProcessId=%d\" | "
          "Select-Object ProcessId,ParentProcessId,Name,CommandLine | "
          "ConvertTo-Json -Compress" % int(pid))
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive",
                            "-Command", ps],
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=10)
        out = (r.stdout or "").strip()
        if not out:
            return None
        return json.loads(out)
    except Exception:
        return None


def main() -> int:
    end = time.time() + 1200.0
    known = app_pid()
    while time.time() < end:
        pid = app_pid()
        if pid and pid != known:
            app = cim(pid) or {}
            ppid = int(app.get("ParentProcessId") or 0)
            parent = cim(ppid) if ppid else None
            rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "pid": pid,
                   "ppid": ppid, "app": app, "parent": parent}
            try:
                with LOG.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            except Exception:
                pass
            known = pid
        elif not pid:
            known = 0
        time.sleep(1.0)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
