# -*- coding: utf-8 -*-
"""真实故障注入：停 8080 -> App 选择回退 -> watchdog 拉起 -> 选择恢复。

这是「不能拍脑袋」的动态最优证据：不用假探针，真杀 llama-server。
  B1 before：selection=llama，8080 可用
  B2 kill：按命令行定位 llama-server.exe 并 Stop-Process
  B3 fallback：App 生态 selection != llama（forge/shim），llama.ok=false
  B4 recovery：8080 重新可用（watchdog 拉起；超时则手动拉起）
  B5 restored：selection 回到 llama

用法：
    python scripts/test_hybrid_live_failover.py
    python scripts/test_hybrid_live_failover.py --timeout 240 --out docs/reports/...
"""
from __future__ import annotations

import argparse
import json
import ssl
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN_FILE = ROOT / "dgtf_memory" / ".access_token"
OUT = ROOT / "docs" / "reports" / "hybrid_live_failover_20261128.json"
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def _token():
    try:
        return TOKEN_FILE.read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def _get(url, timeout=30, ctx=None):
    with urllib.request.urlopen(url, timeout=timeout,
                               context=ctx if ctx is not None else None) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _ecosystem(refresh=False):
    tok = _token()
    url = ("https://127.0.0.1:8765/api/self/hybrid_ecosystem?t="
           + urllib.parse.quote(tok))
    if refresh:
        url += "&refresh=1"
    return _get(url, timeout=40, ctx=CTX)


def _sel(eco):
    r = (eco or {}).get("readings") or {}
    return (r.get("selection") or {}), r


def _llama_up(timeout=6):
    try:
        _get("http://127.0.0.1:8080/v1/models", timeout=timeout)
        return True
    except Exception:
        return False


def _kill_llama():
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='llama-server.exe'\" | "
          "Where-Object { $_.CommandLine -match 'Qwen3.6-35B|llama-cpu' } | "
          "Select-Object -ExpandProperty ProcessId")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive",
                          "-Command", ps], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=20,
                         creationflags=flags)
    pids = [int(x.strip()) for x in (out.stdout or "").splitlines()
            if x.strip().isdigit()]
    killed = []
    for pid in pids:
        r = subprocess.run(["taskkill", "/F", "/PID", str(pid)],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=20, creationflags=flags)
        killed.append({"pid": pid, "rc": r.returncode,
                       "out": (r.stdout or "")[-200:]})
    return pids, killed


def _manual_start():
    pyw = ROOT / "local_model" / "envs" / "dgtf_llm_env" / "Scripts" / "pythonw.exe"
    py = ROOT / "local_model" / "envs" / "dgtf_llm_env" / "Scripts" / "python.exe"
    exe = pyw if pyw.is_file() else py
    log = (ROOT / "tmp" / "llama_server.log").open("ab")
    flags = 0
    if sys.platform == "win32":
        flags = (getattr(subprocess, "CREATE_NO_WINDOW", 0)
                 | getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
                 | 0x01000000)
    p = subprocess.Popen([str(exe), str(ROOT / "scripts" / "local_model"
                                        / "start_llama_server.py"),
                          "--port", "8080"], cwd=str(ROOT), stdout=log,
                         stderr=log, stdin=subprocess.DEVNULL,
                         creationflags=flags)
    return int(getattr(p, "pid", 0) or 0)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--timeout", type=float, default=240.0)
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args(argv)
    t0 = time.time()
    ev = {"schema": "hybrid_live_failover_v1",
          "at": time.time(), "at_iso": time.strftime("%Y-%m-%dT%H:%M:%S"),
          "steps": [], "ok": False}
    fails = []

    def step(name, detail):
        ev["steps"].append({"name": name, "t": round(time.time() - t0, 1),
                            **detail})

    try:
        eco = _ecosystem(refresh=True)
        sel, _ = _sel(eco)
        ev["before"] = {"selection": sel, "llama_up": _llama_up()}
        step("before", ev["before"])
        if sel.get("upstream") != "llama":
            fails.append("before_selection_not_llama")

        pids, killed = _kill_llama()
        ev["killed"] = {"pids": pids, "detail": killed}
        step("kill", ev["killed"])
        if not pids:
            fails.append("no_llama_pid")

        # B3 fallback：等两层缓存过期（ecosystem 10s + select 15s），
        #    直到 selection 真的离开 llama；不能只看 services.llama_ok。
        fallback = None
        last = {}
        for _ in range(18):
            time.sleep(5)
            eco2 = _ecosystem(refresh=True)
            sel2, r2 = _sel(eco2)
            llama_ok = (r2.get("services") or {}).get("llama_8080", {}).get("ok")
            last = {"selection": sel2, "llama_ok": llama_ok,
                    "after_s": round(time.time() - t0, 1)}
            if (not llama_ok) and sel2.get("upstream") != "llama":
                fallback = last
                break
        ev["fallback"] = fallback or {"last": last}
        step("fallback", fallback or {"last": last})
        if not fallback:
            fails.append("no_selection_fallback")

        # B4 recovery：watchdog 拉起；超时手动
        up = False
        for _ in range(int(max(1, args.timeout) // 5)):
            time.sleep(5)
            if _llama_up(3):
                up = True
                break
        ev["recovered"] = {"llama_up": up,
                           "after_s": round(time.time() - t0, 1)}
        if not up:
            pid = _manual_start()
            ev["manual_start_pid"] = pid
            for _ in range(36):
                time.sleep(5)
                if _llama_up(3):
                    up = True
                    break
            ev["recovered"]["after_manual_s"] = round(time.time() - t0, 1)
            ev["recovered"]["llama_up"] = up
            ev["recovered"]["manual_start_pid"] = pid
        step("recovery", ev["recovered"])
        if not up:
            fails.append("llama_not_recovered")

        # B5 restored：选择回到 llama
        restored = None
        for _ in range(12):
            time.sleep(5)
            sel3, _ = _sel(_ecosystem(refresh=True))
            if sel3.get("upstream") == "llama":
                restored = {"selection": sel3,
                            "after_s": round(time.time() - t0, 1)}
                break
        ev["restored"] = restored
        step("restored", restored or {})
        if not restored:
            fails.append("selection_not_restored")
    except Exception as exc:  # noqa: BLE001
        ev["error"] = type(exc).__name__ + ": " + str(exc)[:300]
        fails.append("exception")

    ev["fails"] = fails
    ev["ok"] = not fails
    ev["wall_s"] = round(time.time() - t0, 1)
    try:
        p = Path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(ev, ensure_ascii=False, indent=1) + "\n",
                     encoding="utf-8")
    except Exception:
        pass
    print(json.dumps(ev, ensure_ascii=False, indent=1))
    print("LIVE FAILOVER " + ("PASS" if ev["ok"] else "FAIL: " + ", ".join(fails)))
    return 0 if ev["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())