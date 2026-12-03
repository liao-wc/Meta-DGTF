# -*- coding: utf-8 -*-
"""SA body profile: measure the local computer's hardware and use it to size
local work. All benchmarks are small, local and reversible.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE_PATH = ROOT / "dgtf_memory" / "self" / "body_profile.json"
INTERVAL = 3600.0
NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def _run(cmd, timeout=30):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout,
                           creationflags=NO_WINDOW)
        return {"ok": r.returncode == 0, "out": (r.stdout or "")[-3000:],
                "err": (r.stderr or "")[-1000:]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}


def _gpu() -> list:
    r = _run(["powershell", "-NoProfile", "-Command",
              "Get-CimInstance Win32_VideoController | "
              "Select-Object Name,AdapterRAM,DriverVersion | ConvertTo-Json -Compress"], 25)
    if not r.get("ok"):
        return []
    try:
        obj = json.loads(r.get("out") or "[]")
        rows = obj if isinstance(obj, list) else [obj]
        return [{"name": x.get("Name"), "vram_mb": round(int(x.get("AdapterRAM") or 0) / (1024 ** 2), 1),
                 "driver": x.get("DriverVersion")} for x in rows if isinstance(x, dict)]
    except Exception:
        return []


def _cpu_bench() -> dict:
    t0 = time.time()
    n = 0
    h = hashlib.sha256
    while time.time() - t0 < 0.25:
        h(b"meta-dgtf").hexdigest()
        n += 1
    dt = max(0.001, time.time() - t0)
    return {"sha256_per_s": int(n / dt), "elapsed_s": round(dt, 3)}


def _disk_bench(size_mb=16) -> dict:
    cache = Path(os.getenv("DGTF_CACHE", r"D:\DGTF_cache"))
    cache.mkdir(parents=True, exist_ok=True)
    p = cache / "sa_body_bench.tmp"
    data = os.urandom(int(size_mb) * 1024 * 1024)
    try:
        t0 = time.time()
        p.write_bytes(data)
        write_s = max(0.001, time.time() - t0)
        t1 = time.time()
        read = p.read_bytes()
        read_s = max(0.001, time.time() - t1)
        return {"size_mb": size_mb,
                "write_mb_s": round(size_mb / write_s, 1),
                "read_mb_s": round(size_mb / read_s, 1),
                "verified": read == data}
    finally:
        try:
            p.unlink(missing_ok=True)
        except Exception:
            pass


def profile() -> dict:
    out = {"schema": "meta_dgtf.body_profile.v1", "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    try:
        import psutil
        vm = psutil.virtual_memory()
        out["cpu_count"] = psutil.cpu_count(logical=True)
        out["cpu_physical"] = psutil.cpu_count(logical=False)
        out["memory_gb"] = round(vm.total / (1024 ** 3), 2)
        out["memory_available_gb"] = round(vm.available / (1024 ** 3), 2)
        out["disk_d_free_gb"] = round(psutil.disk_usage("D:/").free / (1024 ** 3), 2)
        out["recommended_workers"] = max(2, min(8, int(psutil.cpu_count(logical=True) or 4) // 2))
    except Exception as exc:  # noqa: BLE001
        out["psutil_error"] = str(exc)[:200]
    out["cpu_bench"] = _cpu_bench()
    out["disk_bench"] = _disk_bench(16)
    out["gpu"] = _gpu()
    try:
        import pyautogui
        w, h = pyautogui.size()
        out["screen"] = {"width": int(w), "height": int(h)}
    except Exception:
        out["screen"] = {}
    # facts for long-term memory
    try:
        from dgtf_engine.sa import learning_agenda as la
        facts = {k: out.get(k) for k in ("cpu_count", "memory_gb", "disk_d_free_gb",
                                         "recommended_workers") if out.get(k) is not None}
        if out.get("cpu_bench"):
            facts["sha256_per_s"] = out["cpu_bench"].get("sha256_per_s")
        if out.get("disk_bench"):
            facts["disk_write_mb_s"] = out["disk_bench"].get("write_mb_s")
            facts["disk_read_mb_s"] = out["disk_bench"].get("read_mb_s")
        if out.get("gpu"):
            _gpus = [g for g in out["gpu"] if isinstance(g, dict)]
            _best = max(_gpus, key=lambda x: (int(x.get("vram_mb") or 0),
                                              "nvidia" in str(x.get("name") or "").lower()))
            facts["gpu"] = _best.get("name")
            out["primary_gpu"] = _best
        if facts:
            out["facts_recorded"] = la.record_facts("body", facts,
                                                    evidence=["hardware_body.profile"])
    except Exception as exc:  # noqa: BLE001
        out["facts_error"] = str(exc)[:200]
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def tick(force: bool = False) -> dict:
    try:
        d = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        d = {}
    last = float(d.get("_measured_epoch") or 0)
    if not force and last and time.time() - last < INTERVAL:
        return {"ok": True, "skipped": "not_due", "profile": d}
    p = profile()
    p["_measured_epoch"] = time.time()
    STATE_PATH.write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        from dgtf_super_agent.src import self_kernel
        self_kernel.append_journal({"type": "body_profile",
                                    "cpu": p.get("cpu_count"),
                                    "memory_gb": p.get("memory_gb"),
                                    "workers": p.get("recommended_workers"),
                                    "disk_write_mb_s": (p.get("disk_bench") or {}).get("write_mb_s")})
    except Exception:
        pass
    return {"ok": True, "profile": p}


def status() -> dict:
    try:
        d = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        d = {}
    return {"ok": True, "profile": d}


__all__ = ["profile", "tick", "status"]
