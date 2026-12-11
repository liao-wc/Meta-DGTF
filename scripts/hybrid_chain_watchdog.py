# -*- coding: utf-8 -*-
"""Meta-DGTF 混合链路守护（8080 llama / 8081 forge / 8774 LodeDB sidecar）。

只探活 + 掉了才拉起 + 退避/日志；不碰 8772/8773（local_chain 已守护）。
用法: python scripts/hybrid_chain_watchdog.py --once | --status | --interval 20
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_PY = ROOT / "local_model" / "envs" / "dgtf_llm_env" / "Scripts" / "python.exe"
# ★ 2026-11-28：sidecar 用 pythonw 跑。python.exe 有控制台，会被同进程组的 Ctrl+C
#   （发版门禁 / 终端退出）连带打断；pythonw 无控制台，日志仍走文件。
ENV_PYW = ROOT / "local_model" / "envs" / "dgtf_llm_env" / "Scripts" / "pythonw.exe"
RUN_PY = ENV_PYW if ENV_PYW.is_file() else ENV_PY
STATE = ROOT / "dgtf_memory" / "hybrid_chain_watchdog_state.json"
LOG = ROOT / "dgtf_memory" / "hybrid_chain_watchdog.log"
BACKOFF = (60, 120, 300, 600)
NL = chr(10)

TARGETS = [
    # ★ 2026-12-12 修弹窗：原来这里写 ENV_PY（python.exe，控制台程序）。
    #   与下面 forge/lodedb 用的 RUN_PY 不一致 —— 漏了这一处，导致
    #   start_wackmall.py 以 python.exe 启动，Windows 11 默认终端是 Windows
    #   Terminal ⇒ 实测冒出一个 WT 窗口（标题就是 python.exe 路径）。
    #   改用 RUN_PY（pythonw，无控制台）从根上没有窗口可弹。
    {"id": "llama_8080", "url": "http://127.0.0.1:8080/v1/models",
     "port": 8080, "grace": 150,
     "cmd": [str(RUN_PY), str(ROOT / "scripts" / "local_model" / (
         "start_wackmall.py" if (ROOT / "tools" / "llama-wackMall-hybrid-full"
                                  / "build-main-sm75-ninja" / "bin"
                                  / "llama-server.exe").is_file()
         else "start_llama_server.py")), "--port", "8080"],
     "log": ROOT / "tmp" / "wackmall_server.log"},
    {"id": "forge_8081", "url": "http://127.0.0.1:8081/v1/models",
     "port": 8081, "grace": 45,
     "cmd": [str(RUN_PY), "-m", "forge.proxy", "--backend-url", "http://127.0.0.1:11434/v1",
             "--backend", "openai", "--model", "qwen3:4b-instruct-cpu", "--host", "127.0.0.1", "--port", "8081"],
     "log": ROOT / "tmp" / "forge_8081.log"},
    {"id": "ollama_11434", "url": "http://127.0.0.1:11434/v1/models",
     "port": 11434, "grace": 30,
     "cmd": [str(ROOT / "tools" / "ollama" / "ollama.exe"), "serve"],
     "log": ROOT / "tmp" / "ollama_serve.log"},
    {"id": "lodedb_8774", "url": "http://127.0.0.1:8774/health",
     "port": 8774, "grace": 30,
     "cmd": [str(RUN_PY), str(ROOT / "scripts" / "local_model" / "lodedb_service.py"), "--port", "8774"],
     "log": ROOT / "tmp" / "lodedb_8774.log"},
]


def _log(msg: str) -> None:
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + str(msg)
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as f:
            f.write(line + NL)
    except Exception:
        pass
    print(line, flush=True)


def probe(url: str, timeout: float = 2.0) -> dict:
    t0 = time.time()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            body = r.read(4096).decode("utf-8", "replace")
        return {"ok": r.status == 200, "ms": round((time.time() - t0) * 1000, 1), "body": body[:160]}
    except Exception as exc:
        return {"ok": False, "ms": round((time.time() - t0) * 1000, 1),
                "error": type(exc).__name__ + ": " + str(exc)[:120]}


def _load_state() -> dict:
    try:
        if STATE.is_file():
            raw = json.loads(STATE.read_text(encoding="utf-8") or "{}")
            return raw if isinstance(raw, dict) else {}
    except Exception:
        pass
    return {}


def _save_state(st: dict) -> None:
    try:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        tmp = STATE.with_suffix(".tmp")
        tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1) + NL, encoding="utf-8")
        tmp.replace(STATE)
    except Exception:
        pass


def _port_open(port: int) -> bool:
    import socket
    try:
        with socket.create_connection(("127.0.0.1", int(port)), timeout=1):
            return True
    except OSError:
        return False


def status(probe_fn=probe) -> dict:
    rows = []
    for t in TARGETS:
        rows.append({"id": t["id"], "port": t["port"], "url": t["url"],
                     "reading": probe_fn(t["url"]), "port_open": _port_open(t["port"])})
    return {"ok": all(r["reading"].get("ok") for r in rows), "targets": rows, "state": _load_state()}


def tick(*, restart: bool = True, probe_fn=probe, spawn_fn=None, now: float | None = None) -> dict:
    now = time.time() if now is None else float(now)
    st = _load_state()
    actions = []
    for t in TARGETS:
        key = t["id"]
        rec = dict(st.get(key) or {})
        reading = probe_fn(t["url"])
        port_open = _port_open(t["port"])
        if reading.get("ok"):
            rec.update({"fails": 0, "last_ok": now, "last_error": "", "backoff_i": 0})
            st[key] = rec
            continue
        rec["fails"] = int(rec.get("fails") or 0) + 1
        rec["last_error"] = str(reading.get("error") or "")[:160]
        if port_open:
            rec["last_error"] = "port_open_not_ready"
            st[key] = rec
            continue
        last_spawn = float(rec.get("last_spawn") or 0)
        if now - last_spawn < max(int(t["grace"]), 10):
            st[key] = rec
            continue
        if not restart:
            actions.append({"id": key, "action": "would_spawn"})
            st[key] = rec
            continue
        try:
            logf = Path(t["log"])
            logf.parent.mkdir(parents=True, exist_ok=True)
            fh = logf.open("ab")
            _cmd = list(t["cmd"])
            if spawn_fn:
                # 注入的 spawn 保持两参数签名（测试依赖），flags 由默认实现负责。
                proc = spawn_fn(_cmd, fh)
            else:
                # ★ 2026-12-12：只用 CREATE_NO_WINDOW，**不再叠加 DETACHED_PROCESS**。
                #   两者语义冲突：DETACHED_PROCESS 要求"不继承/不要控制台"，
                #   而控制台程序（python.exe）仍会被系统分配一个；Win11 默认
                #   终端是 Windows Terminal ⇒ 弹出一个 WT 窗口。
                #   只用 CREATE_NO_WINDOW：有控制台但不显示（conhost 在，窗口不在）。
                _base = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                try:
                    # 优先脱离 Job，终端/工具退出时不连带被杀。
                    proc = subprocess.Popen(_cmd, cwd=str(ROOT), stdout=fh, stderr=fh,
                                            stdin=subprocess.DEVNULL,
                                            creationflags=_base | 0x01000000)
                except OSError:
                    # ★ 2026-12-09：进程被放进禁 breakaway 的 Job 时 WinError 5，
                    #   退化为普通隐藏启动（与 app_service_supervisor._start_app 同口径）。
                    proc = subprocess.Popen(_cmd, cwd=str(ROOT), stdout=fh, stderr=fh,
                                            stdin=subprocess.DEVNULL,
                                            creationflags=_base)
            rec.update({"last_spawn": now, "pid": int(getattr(proc, "pid", 0) or 0),
                        "spawns": int(rec.get("spawns") or 0) + 1})
            _log("spawned %s pid=%s" % (key, rec.get("pid")))
            actions.append({"id": key, "action": "spawned", "pid": rec.get("pid")})
        except Exception as exc:
            rec["last_error"] = "spawn:" + type(exc).__name__ + ":" + str(exc)[:120]
            i = int(rec.get("backoff_i") or 0)
            rec["backoff_i"] = min(i + 1, len(BACKOFF) - 1)
            rec["next_retry_in"] = BACKOFF[rec["backoff_i"]]
            _log("spawn failed %s: %s" % (key, rec["last_error"]))
            actions.append({"id": key, "action": "spawn_failed", "error": rec["last_error"]})
        st[key] = rec
    _save_state(st)
    return {"at": now, "actions": actions, "state": st}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Meta-DGTF hybrid chain watchdog")
    ap.add_argument("--interval", type=float, default=20.0)
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--no-restart", action="store_true")
    args = ap.parse_args(argv)
    if args.status:
        print(json.dumps(status(), ensure_ascii=False, indent=1))
        return 0
    if args.once:
        print(json.dumps(tick(restart=not args.no_restart), ensure_ascii=False, indent=1))
        return 0
    _log("watchdog start interval=%ss restart=%s" % (args.interval, not args.no_restart))
    while True:
        try:
            out = tick(restart=not args.no_restart)
            if out["actions"]:
                _log(json.dumps(out["actions"], ensure_ascii=False))
        except KeyboardInterrupt:
            return 0
        except Exception as exc:
            _log("tick error: %s: %s" % (type(exc).__name__, str(exc)[:200]))
        time.sleep(max(5.0, float(args.interval)))


if __name__ == "__main__":
    raise SystemExit(main())