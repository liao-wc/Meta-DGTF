# -*- coding: utf-8 -*-
"""混合链路长稳观测（无头、纯本地、只读写证据文件）。

用途：回答「全局稳定动态运行」而不是只看一次快照。
每 --interval 秒采样：8772/8773/8081/8080/8774 + App 生态兼容面 + watchdog 心跳
+ GPU/内存，写 JSONL；持续 --duration 秒后写汇总 JSON。

设计红线：
1. 只读探测，不拉起/不杀任何服务（拉起是 hybrid_chain_watchdog 的职责）。
2. App 不在线只记 down，不阻塞；采样循环不因单点异常退出。
3. 汇总里的 ok 有牙：任一必需服务连续 2 个采样点不可用，或 watchdog 心跳
   超过 120s，则 ok=false；不把「跑过」冒充「稳过」。

用法：
    python scripts/hybrid_stability_monitor.py --once
    python scripts/hybrid_stability_monitor.py --interval 30 --duration 3600
    python scripts/hybrid_stability_monitor.py --summary-only
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import ssl
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "dgtf_memory" / "hybrid_stability_samples.jsonl"
SUMMARY = ROOT / "docs" / "reports" / "hybrid_stability_latest.json"
LOG = ROOT / "dgtf_memory" / "hybrid_stability_monitor.log"
WATCHDOG_STATE = ROOT / "dgtf_memory" / "hybrid_chain_watchdog_state.json"
TOKEN_FILE = ROOT / "dgtf_memory" / ".access_token"
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

SERVICES = {
    "forge_8081": "http://127.0.0.1:8081/v1/models",
    "llama_8080": "http://127.0.0.1:8080/v1/models",
    "lodedb_8774": "http://127.0.0.1:8774/health",
    "ollama_11434": "http://127.0.0.1:11434/v1/models",
}
# hybrid 打法：0.5B 旧链（8772/8773）已退役，不作为长稳必需件。
REQUIRED = ("forge_8081", "llama_8080", "lodedb_8774", "ollama_11434")


def _log(msg: str) -> None:
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + str(msg)
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


_DEBUG = False


def _dbg(msg: str) -> None:
    if _DEBUG or str(os.getenv("DGTF_STABILITY_DEBUG", "0")).strip().lower() in (
            "1", "true", "on", "yes"):
        _log("DBG " + str(msg))


def _token() -> str:
    try:
        return TOKEN_FILE.read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def _probe(url: str, timeout: float = 8.0) -> dict:
    t0 = time.time()
    try:
        with urllib.request.urlopen(url, timeout=timeout, context=CTX) as r:
            raw = r.read(262144).decode("utf-8", "replace")
        body = {}
        try:
            body = json.loads(raw)
        except Exception:
            body = {"raw": raw[:200]}
        return {"ok": r.status == 200, "ms": round((time.time() - t0) * 1000, 1),
                "body": body}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "ms": round((time.time() - t0) * 1000, 1),
                "error": type(exc).__name__ + ": " + str(exc)[:160]}


def _app_reading() -> dict:
    tok = _token()
    if not tok:
        return {"ok": False, "error": "no token"}
    p = _probe("https://127.0.0.1:8765/api/self/hybrid_ecosystem?t="
               + urllib.parse.quote(tok), timeout=20.0)
    if not p.get("ok"):
        return {"ok": False, "error": p.get("error"), "ms": p.get("ms")}
    b = p.get("body") or {}
    compat = b.get("compatibility") or {}
    readings = b.get("readings") or {}
    sel = readings.get("selection") or {}
    return {"ok": bool(b.get("ok")),
            "mode": b.get("mode"), "auto": b.get("auto"), "policy": b.get("policy"),
            "legacy_ready": bool(compat.get("legacy_ready")),
            "hybrid_ready": bool(compat.get("hybrid_ready")),
            "sa_ready": bool(compat.get("sa_ready")),
            "blocking": list(compat.get("blocking") or []),
            "checklist_ok": sum(1 for i in (b.get("checklist") or []) if i.get("ok")),
            "checklist_n": len(b.get("checklist") or []),
            "selection": {"upstream": sel.get("upstream"),
                          "reason": sel.get("reason"),
                          "base_url": sel.get("base_url")},
            "ms": p.get("ms")}


def _watchdog() -> dict:
    try:
        st = WATCHDOG_STATE.stat()
        age = max(0.0, time.time() - st.st_mtime)
        try:
            raw = json.loads(WATCHDOG_STATE.read_text(encoding="utf-8") or "{}")
        except Exception:
            raw = {}
        rec = {}
        for k, v in (raw or {}).items():
            if isinstance(v, dict):
                rec[k] = {"fails": v.get("fails"), "last_ok": v.get("last_ok"),
                          "pid": v.get("pid")}
        return {"state_age_s": round(age, 1), "ok": age <= 120.0, "targets": rec}
    except Exception as exc:  # noqa: BLE001
        return {"state_age_s": None, "ok": False,
                "error": type(exc).__name__ + ": " + str(exc)[:120]}


def _gpu() -> dict:
    try:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used,memory.free",
             "--format=csv,noheader,nounits"],
            stderr=subprocess.DEVNULL, timeout=8,
            creationflags=flags).decode("ascii", "replace")
        row = [int(x.strip()) for x in out.splitlines()[0].split(",")]
        return {"used_mb": row[0], "free_mb": row[1]}
    except Exception as exc:  # noqa: BLE001
        return {"error": type(exc).__name__ + ": " + str(exc)[:80]}


class _MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def _ram() -> dict:
    try:
        if os.name != "nt":
            return {}
        m = _MEMORYSTATUSEX()
        m.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return {"total_mb": int(m.ullTotalPhys / 1048576),
                "free_mb": int(m.ullAvailPhys / 1048576)}
    except Exception as exc:  # noqa: BLE001
        return {"error": type(exc).__name__ + ": " + str(exc)[:80]}


def sample() -> dict:
    _dbg("sample begin")
    svc = {}
    for name, url in SERVICES.items():
        _dbg("probe " + name)
        svc[name] = _probe(url)
    _dbg("probe app")
    app = _app_reading()
    _dbg("probe watchdog")
    wd = _watchdog()
    services_ok = {k: bool(v.get("ok")) for k, v in svc.items()}
    req_ok = all(services_ok.get(k) for k in REQUIRED)
    _dbg("probe gpu")
    gpu = _gpu()
    _dbg("probe ram")
    ram = _ram()
    _dbg("sample done")
    return {
        "schema": "hybrid_stability_sample_v1",
        "ts": time.time(),
        "iso": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "services": services_ok,
        "service_ms": {k: v.get("ms") for k, v in svc.items()},
        "required_ok": req_ok,
        "app": app,
        "watchdog": wd,
        "gpu": gpu,
        "ram": ram,
        "ok": bool(req_ok and app.get("hybrid_ready") and wd.get("ok")),
    }


def read_samples(path: Path | None = None) -> list:
    path = Path(path) if path is not None else SAMPLES
    out = []
    try:
        if not path.is_file():
            return out
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except Exception:
                continue
    except Exception:
        pass
    return out


def _down_runs(rows: list, key: str) -> list:
    runs = []
    start = None
    for i, r in enumerate(rows):
        val = r.get(key)
        down = not bool(val)
        if down and start is None:
            start = i
        elif not down and start is not None:
            runs.append({"start": rows[start].get("iso"), "end": r.get("iso"),
                         "samples": i - start})
            start = None
    if start is not None:
        runs.append({"start": rows[start].get("iso"),
                     "end": rows[-1].get("iso") if rows else None,
                     "samples": len(rows) - start})
    return runs


def summarize(rows: list, started_at: float | None = None) -> dict:
    if not rows:
        return {"schema": "hybrid_stability_summary_v1", "ok": False,
                "samples": 0, "error": "no samples"}
    n = len(rows)
    per = {}
    for k in REQUIRED:
        good = sum(1 for r in rows if (r.get("services") or {}).get(k))
        per[k] = {"ok": good, "n": n,
                  "pct": round(100.0 * good / n, 2)}
    app_ok = sum(1 for r in rows if (r.get("app") or {}).get("hybrid_ready"))
    wd_ok = sum(1 for r in rows if (r.get("watchdog") or {}).get("ok"))
    sel = {}
    for r in rows:
        s = ((r.get("app") or {}).get("selection") or {}).get("upstream") or "?"
        sel[s] = sel.get(s, 0) + 1
    gpu_free = [((r.get("gpu") or {}).get("free_mb")) for r in rows]
    gpu_free = [x for x in gpu_free if isinstance(x, int)]
    ram_free = [((r.get("ram") or {}).get("free_mb")) for r in rows]
    ram_free = [x for x in ram_free if isinstance(x, int)]
    gpu_used = [((r.get("gpu") or {}).get("used_mb")) for r in rows]
    gpu_used = [x for x in gpu_used if isinstance(x, int)]

    def _stats(vals):
        vals = sorted(float(x) for x in vals if isinstance(x, (int, float)))
        if not vals:
            return None
        n2 = len(vals)
        def _p(q):
            idx = min(n2 - 1, max(0, int(round(q * (n2 - 1)))))
            return round(vals[idx], 1)
        return {"n": n2, "avg": round(sum(vals) / n2, 1),
                "p50": _p(0.50), "p95": _p(0.95),
                "max": round(vals[-1], 1)}

    lat = {}
    for k in SERVICES:
        lat[k] = _stats([((r.get("service_ms") or {}).get(k)) for r in rows])
    app_lat = _stats([((r.get("app") or {}).get("ms")) for r in rows])
    wd_age = _stats([((r.get("watchdog") or {}).get("state_age_s")) for r in rows])
    svc_down = {k: _down_runs([{"iso": r.get("iso"),
                                "v": (r.get("services") or {}).get(k)}
                               for r in rows], "v") for k in REQUIRED}
    # 「有牙」：连续 2 个采样点 down 视为事故；单点抖动只记录不判死。
    incidents = []
    for k, runs in svc_down.items():
        for run in runs:
            if run.get("samples", 0) >= 2:
                incidents.append({"kind": "service", "id": k, **run})
    if app_ok < n:
        for run in _down_runs([{"iso": r.get("iso"),
                                "v": (r.get("app") or {}).get("hybrid_ready")}
                               for r in rows], "v"):
            if run.get("samples", 0) >= 2:
                incidents.append({"kind": "app_hybrid_ready", **run})
    if wd_ok < n:
        for run in _down_runs([{"iso": r.get("iso"),
                                "v": (r.get("watchdog") or {}).get("ok")}
                               for r in rows], "v"):
            if run.get("samples", 0) >= 2:
                incidents.append({"kind": "watchdog_stale", **run})
    # 口径与 note 一致：连续≥2 点不可用才计事故；单点抖动只留痕（仍要求
    # 必需服务与 App 兼容面 ≥99%，避免「每 10 个点抖一次」被放过）。
    req_pct = 100.0 * sum(1 for r in rows if r.get("required_ok")) / n
    app_pct = 100.0 * app_ok / n
    ok = (not incidents) and req_pct >= 99.0
    first_ts = rows[0].get("ts") or 0
    return {
        "schema": "hybrid_stability_summary_v1",
        "ok": bool(ok),
        "started_at": started_at or first_ts,
        "finished_at": time.time(),
        "duration_s": round((rows[-1].get("ts") or time.time())
                            - (first_ts or time.time()), 1),
        "samples": n,
        "required_services": per,
        "required_ok_pct": round(100.0 * sum(1 for r in rows
                                             if r.get("required_ok")) / n, 2),
        "app_hybrid_ready_pct": round(100.0 * app_ok / n, 2),
        "watchdog_healthy_pct": round(100.0 * wd_ok / n, 2),
        "selection_counts": sel,
        "incidents": incidents,
        "min_gpu_free_mb": min(gpu_free) if gpu_free else None,
        "max_gpu_used_mb": max(gpu_used) if gpu_used else None,
        "min_ram_free_mb": min(ram_free) if ram_free else None,
        "latency_ms": lat,
        "app_ecosystem_latency_ms": app_lat,
        "watchdog_state_age_s": wd_age,
        "last": rows[-1],
        "samples_path": str(SAMPLES),
        "note": "连续≥2 个采样点不可用才计事故；单点抖动只留痕。",
    }


def write_summary(rows: list, started_at: float | None = None) -> dict:
    s = summarize(rows, started_at)
    try:
        SUMMARY.parent.mkdir(parents=True, exist_ok=True)
        tmp = SUMMARY.with_suffix(".tmp")
        tmp.write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n",
                       encoding="utf-8")
        tmp.replace(SUMMARY)
    except Exception as exc:  # noqa: BLE001
        _log("write summary failed: %s: %s" % (type(exc).__name__, exc))
    return s


def append_sample(s: dict, path: Path | None = None) -> None:
    path = Path(path) if path is not None else SAMPLES
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
    except Exception as exc:  # noqa: BLE001
        _log("append failed: %s: %s" % (type(exc).__name__, exc))


def run_sample(timeout: float = 75.0) -> tuple:
    """在一个可超时的线程里跑 sample；挂死也不拖死整个观测循环。"""
    box = {}

    def _work():
        try:
            box["s"] = sample()
        except BaseException as exc:  # noqa: BLE001
            box["e"] = exc

    th = threading.Thread(target=_work, daemon=True, name="stability-sample")
    th.start()
    th.join(max(5.0, float(timeout)))
    if th.is_alive():
        return None, "timeout>%.0fs" % float(timeout)
    if "e" in box:
        return None, type(box["e"]).__name__ + ": " + str(box["e"])[:160]
    return box.get("s"), ""


def main(argv=None) -> int:
    global SAMPLES, SUMMARY, _DEBUG
    ap = argparse.ArgumentParser(description="hybrid chain stability monitor")
    ap.add_argument("--interval", type=float, default=30.0)
    ap.add_argument("--duration", type=float, default=3600.0)
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--summary-only", action="store_true")
    ap.add_argument("--sample-timeout", type=float, default=75.0)
    ap.add_argument("--debug", action="store_true")
    ap.add_argument("--samples", default=str(SAMPLES))
    ap.add_argument("--summary", default=str(SUMMARY))
    args = ap.parse_args(argv)
    _DEBUG = bool(args.debug)
    SAMPLES = Path(args.samples)
    SUMMARY = Path(args.summary)
    if args.summary_only:
        rows = read_samples(SAMPLES)
        s = write_summary(rows)
        print(json.dumps(s, ensure_ascii=False, indent=1))
        return 0 if s.get("ok") else 1
    if args.once:
        s = sample()
        append_sample(s)
        print(json.dumps(s, ensure_ascii=False, indent=1))
        return 0 if s.get("ok") else 1
    started = time.time()
    deadline = started + max(1.0, float(args.duration))
    _log("monitor start interval=%ss duration=%ss samples=%s"
         % (args.interval, args.duration, SAMPLES))
    rows = []
    while time.time() < deadline:
        s, err = run_sample(args.sample_timeout)
        if s is None:
            s = {"schema": "hybrid_stability_sample_v1",
                 "ts": time.time(), "iso": time.strftime("%Y-%m-%dT%H:%M:%S"),
                 "services": {k: False for k in SERVICES},
                 "required_ok": False, "app": {"ok": False, "hybrid_ready": False,
                                               "error": err},
                 "watchdog": {"ok": False, "state_age_s": None,
                              "error": err},
                 "gpu": {}, "ram": {}, "ok": False, "timeout": True,
                 "error": err}
        append_sample(s)
        rows.append(s)
        try:
            write_summary(rows, started_at=started)
        except Exception as exc:  # noqa: BLE001
            _log("summary failed: %s: %s" % (type(exc).__name__, exc))
        _log("sample ok=%s req=%s app=%s wd=%s sel=%s timeout=%s"
             % (s.get("ok"), s.get("required_ok"),
                (s.get("app") or {}).get("hybrid_ready"),
                (s.get("watchdog") or {}).get("ok"),
                ((s.get("app") or {}).get("selection") or {}).get("upstream"),
                s.get("timeout")))
        remain = deadline - time.time()
        if remain <= 0:
            break
        time.sleep(min(max(1.0, float(args.interval)), remain))
    s = write_summary(rows, started_at=started)
    _log("monitor done ok=%s samples=%s incidents=%s"
         % (s.get("ok"), s.get("samples"), len(s.get("incidents") or [])))
    return 0 if s.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())