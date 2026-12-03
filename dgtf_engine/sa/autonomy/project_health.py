# -*- coding: utf-8 -*-
"""项目全域健康快照：给 SA 总守护提供 App/DSH 之外的“渗透范围”。

覆盖：本地 LLM/BGE/shim/TSA、常驻 worker、mission 队列与僵尸 claim 锁、
App 版本/完整性证据、磁盘；App/DSH/11 层沿用 autonomy.sensors 的结果。
结果按 root 缓存 60s，避免每 15s tick 重复探测。
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import time
import urllib.request
from pathlib import Path

TTL_S = 60.0
_CACHE: dict = {}


def _pid_alive(pid) -> bool:
    try:
        pid = int(pid or 0)
    except Exception:  # noqa: BLE001
        return False
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
            if not h:
                return False
            code = wintypes.DWORD()
            ok = ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
            ctypes.windll.kernel32.CloseHandle(h)
            return bool(ok) and int(code.value) == 259
        except Exception:  # noqa: BLE001
            return False
    try:
        os.kill(pid, 0)
        return True
    except Exception:  # noqa: BLE001
        return False


def _read_pid(path: Path) -> int:
    try:
        return int((path.read_text(encoding="utf-8", errors="replace")
                    .strip().splitlines()[0] or 0))
    except Exception:  # noqa: BLE001
        return 0


def _port_open(port: int, timeout: float = 0.6) -> bool:
    s = socket.socket()
    s.settimeout(timeout)
    try:
        return s.connect_ex(("127.0.0.1", int(port))) == 0
    except Exception:  # noqa: BLE001
        return False
    finally:
        s.close()


def _http_json(url: str, timeout: float = 1.8):
    t0 = time.time()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            body = r.read(200000).decode("utf-8", "replace")
            try:
                data = json.loads(body)
            except Exception:  # noqa: BLE001
                data = {}
            return {"ok": 200 <= int(r.status) < 500, "status": int(r.status),
                    "latency_ms": round((time.time() - t0) * 1000, 1),
                    "data": data if isinstance(data, dict) else {}}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "status": 0,
                "latency_ms": round((time.time() - t0) * 1000, 1),
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}


def _rss_mb(pid):
    """Windows 进程 WorkingSet（MB）；拿不到返回 None。"""
    try:
        pid = int(pid or 0)
    except Exception:  # noqa: BLE001
        return None
    if pid <= 0 or os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class PMC(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        h = ctypes.windll.kernel32.OpenProcess(0x0400 | 0x0010, False, pid)
        if not h:
            return None
        pmc = PMC()
        pmc.cb = ctypes.sizeof(PMC)
        ok = ctypes.windll.psapi.GetProcessMemoryInfo(
            h, ctypes.byref(pmc), pmc.cb)
        ctypes.windll.kernel32.CloseHandle(h)
        if not ok:
            return None
        return round(float(pmc.WorkingSetSize) / 1048576.0, 1)
    except Exception:  # noqa: BLE001
        return None


_CPU_LAST = {}


def _cpu_pct(pid):
    """Windows 进程 CPU%（两次采样差分；首次用进程生命周期平均）。"""
    try:
        pid = int(pid or 0)
    except Exception:  # noqa: BLE001
        return None
    if pid <= 0 or os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        h = ctypes.windll.kernel32.OpenProcess(0x0400 | 0x0010, False, pid)
        if not h:
            return None
        k = wintypes.FILETIME()
        u = wintypes.FILETIME()
        c = wintypes.FILETIME()
        e = wintypes.FILETIME()
        ok = ctypes.windll.kernel32.GetProcessTimes(
            h, ctypes.byref(c), ctypes.byref(e),
            ctypes.byref(k), ctypes.byref(u))
        ctypes.windll.kernel32.CloseHandle(h)
        if not ok:
            return None
        total = (((k.dwHighDateTime << 32) | k.dwLowDateTime)
                 + ((u.dwHighDateTime << 32) | u.dwLowDateTime)) / 1e7
        created = (((c.dwHighDateTime << 32) | c.dwLowDateTime) / 1e7
                   - 11644473600)
        now = time.time()
        prev = _CPU_LAST.get(pid)
        _CPU_LAST[pid] = (now, total)
        if prev:
            dt = now - prev[0]
            if dt > 0:
                return round(max(0.0, (total - prev[1]) / dt * 100.0), 1)
        elapsed = max(0.1, now - created)
        return round(max(0.0, total / elapsed * 100.0), 1)
    except Exception:  # noqa: BLE001
        return None


def _worker(root: Path, name: str, pid_file: str) -> dict:
    pid = _read_pid(root / pid_file)
    ok = bool(pid and _pid_alive(pid))
    note = ""
    # BGE 由 App/守护/外部会话拉起时不一定刷新 rag_embed.pid；
    # 8771 端口在听说明服务可用，不能因 pid 文件旧而报 worker_down。
    if not ok and name == "rag_embed" and _port_open(8771):
        ok = True
        note = "port_open"
    # ★ 2026-11-28 运维：agent_daemon 的 pid 登记会被 App 的
    # stop_agent_daemon()（无本进程句柄时）删掉，但外部脚本拉起的 daemon 其实还活着
    # —— 实测 28008 一直在跑、pid 文件却被删，guard 常驻误报 worker_down。
    # 兜底：daemon 每轮都会写 agent_daemon.log（间隔 60s），日志新鲜即视为在跑。
    if not ok and name == "agent_daemon":
        try:
            log = root / "dgtf_memory" / "agent_daemon.log"
            if time.time() - log.stat().st_mtime <= 180:
                ok = True
                note = "log_fresh"
        except OSError:
            pass
    return {"name": name, "pid": pid, "ok": ok, "note": note,
            "rss_mb": _rss_mb(pid), "cpu_pct": _cpu_pct(pid)}


def _chief(root: Path) -> dict:
    try:
        hb = json.loads((root / "dgtf_memory" / "autonomy" /
                         "guardian_heartbeat.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        hb = {}
    ts = float(hb.get("ts") or 0)
    age = (time.time() - ts) if ts else None
    pid = int(hb.get("pid") or 0)
    # 总守护自己调用时（刚重启、心跳还没覆盖旧 pid）不把自己判成 down。
    if pid and pid == os.getpid() and not hb.get("stopped"):
        return {"name": "autonomy_chief", "pid": pid,
                "age_s": (round(age, 1) if age is not None else None),
                "ok": True}
    return {"name": "autonomy_chief", "pid": hb.get("pid"),
            "age_s": (round(age, 1) if age is not None else None),
            "ok": bool(ts and age is not None and age <= 90
                       and not hb.get("stopped")
                       and _pid_alive(hb.get("pid")))}


def _restarts(root: Path) -> dict:
    """总守护的重启/flapping 台账（读 guard.json），供全域风险视图使用。"""
    try:
        g = json.loads((root / "dgtf_memory" / "autonomy" / "guard.json")
                       .read_text(encoding="utf-8", errors="replace"))
    except Exception:  # noqa: BLE001
        return {"available": False}
    def _i(key):
        try:
            return int(g.get(key) or 0)
        except Exception:  # noqa: BLE001
            return 0
    _scan_ts = 0.0
    try:
        _scan_ts = float(g.get("automation_scan_ts") or 0)
    except Exception:  # noqa: BLE001
        _scan_ts = 0.0
    return {"available": True,
            "pid_changes_1h": _i("app_pid_changes_1h"),
            "external_pid_changes_1h": _i(
                "external_pid_changes_1h"),
            "outages_1h": _i("app_outages_1h"),
            "flapping": bool(g.get("app_flapping")),
            "external_pid_changes": _i("external_app_pid_changes"),
            "app_pid_changes": _i("app_pid_changes"),
            "app_outages": _i("app_outages"),
            "headless_count": _i("headless_count"),
            "selenium_procs": _i("selenium_procs"),
            "bge_procs": _i("bge_procs"),
            "automation_scan_ts": _scan_ts,
            "automation_scan_age_s": (round(time.time() - _scan_ts, 1)
                                      if _scan_ts else None)}


def _missions(root: Path) -> dict:
    d = root / "dgtf_memory" / "super_agent_missions"
    counts = {"queued": 0, "running": 0, "done": 0, "failed": 0,
              "blocked": 0, "other": 0}
    stale = []
    failed_24h = 0
    now = time.time()
    rows = []
    try:
        files = sorted(d.glob("mission-*.json"),
                       key=lambda p: p.stat().st_mtime, reverse=True)[:300]
    except Exception:  # noqa: BLE001
        files = []
    for p in files:
        try:
            row = json.loads(p.read_text(encoding="utf-8", errors="replace"))
        except Exception:  # noqa: BLE001
            continue
        st = str(row.get("status") or "other")
        counts[st if st in counts else "other"] += 1
        rows.append(row)
        upd = float(row.get("heartbeat") or row.get("updated")
                    or row.get("created") or 0)
        max_wall = float(row.get("max_wall") or 180)
        if st == "running" and upd and now - upd > max(300.0, max_wall * 2):
            stale.append({"id": row.get("id"),
                          "goal": str(row.get("goal") or "")[:120],
                          "age_s": round(now - upd, 1)})
        if st == "failed" and upd and now - upd < 86400:
            failed_24h += 1
    claim = d / ".claim.lock"
    claim_pid = _read_pid(claim)
    claim_ok = bool(claim_pid and _pid_alive(claim_pid))
    return {"counts": counts, "failed_24h": failed_24h,
            "stale_running": stale[:5], "stale_n": len(stale),
            "claim_lock_pid": claim_pid, "claim_lock_ok": claim_ok,
            "claim_lock_stale": bool(claim_pid and not claim_ok),
            "sampled": len(rows)}


def _queue(root: Path) -> dict:
    """任务队列健康：唯一队列 engine_runner（内存任务表）；旧文件仅兼容兜底。"""
    tasks = None
    try:
        from dgtf_app import engine_runner as _er
        tasks = list(_er.list_tasks())
    except Exception:  # noqa: BLE001
        tasks = None
    if tasks is None:
        p = root / "dgtf_memory" / "super_agent_queue.json"
        try:
            data = json.loads(p.read_text(encoding="utf-8",
                                          errors="replace"))
            tasks = list(data.get("tasks") or []) if isinstance(data, dict) else []
        except Exception:  # noqa: BLE001
            return {"available": False, "queued": 0, "running": 0,
                    "done": 0, "error": 0, "oldest_queued_s": None}
    counts = {"queued": 0, "running": 0, "done": 0, "error": 0}
    now = time.time()
    oldest = 0.0
    for row in tasks:
        st = str(row.get("status") or "")
        if st in counts:
            counts[st] += 1
        if st == "queued":
            try:
                _created = row.get("created_at") or row.get("created") or now
                oldest = max(oldest, now - float(_created))
            except Exception:  # noqa: BLE001
                pass
    return {"available": True, **counts,
            "oldest_queued_s": (round(oldest, 1) if oldest else 0.0)}


def _actions(root: Path) -> dict:
    """改进动作积压：improvement_actions.jsonl 的 open/done 与最老 open 年龄。"""
    p = root / "dgtf_memory" / "improvement_actions.jsonl"
    counts = {"open": 0, "done": 0, "other": 0}
    now = time.time()
    oldest = 0.0
    ext_open = 0
    ext_sigs = []
    ext_oldest = 0.0
    try:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception:  # noqa: BLE001
        return {"available": False, **counts, "oldest_open_s": None}
    for line in lines:
        try:
            row = json.loads(line)
        except Exception:  # noqa: BLE001
            continue
        st = str(row.get("status") or "other")
        counts[st if st in counts else "other"] += 1
        if st == "open":
            try:
                _age = now - float(
                    row.get("created") or row.get("updated")
                    or row.get("at") or now)
                oldest = max(oldest, _age)
            except Exception:  # noqa: BLE001
                _age = 0.0
            if str(row.get("signature") or "").startswith("guardian:"):
                ext_open += 1
                ext_sigs.append(str(row.get("signature"))[:80])
                ext_oldest = max(ext_oldest, _age)
    return {"available": True, **counts,
            "oldest_open_s": (round(oldest, 1) if oldest else 0.0),
            "open_external": ext_open,
            "open_external_signatures": ext_sigs[-5:],
            "oldest_external_open_s": (round(ext_oldest, 1)
                                       if ext_oldest else 0.0)}


def _evidence(root: Path) -> dict:
    out = {}
    for rel, max_age in (
            ("docs/app_version_latest.json", 7200),
            ("docs/file_integrity_latest.json", 7200),
            ("docs/app_audit_latest.json", 7200),
            ("docs/outputs_audit_latest.json", 7200),
            ("docs/proposals_self_review_latest.json", 7200),
            ("docs/proposals_reassess_latest.json", 7200),
            ("docs/fast_gate_latest.json", 21600),
            ("docs/engine_header_latest.json", 21600),
            ("docs/app_selftest_latest.json", 21600),
            ("docs/acceptance_latest.json", 21600),
            ("docs/ui_all_views_latest.json", 21600),
            ("docs/ui_audit_latest.json", 7200),
            ("docs/boot_readiness_latest.json", 21600)):
        p = root / rel
        try:
            d = json.loads(p.read_text(encoding="utf-8", errors="replace"))
            age = time.time() - p.stat().st_mtime
            file_ok = bool(d.get("ok"))
            fresh = age <= max_age
            out[rel] = {"ok": bool(file_ok and fresh),
                        "file_ok": file_ok, "fresh": fresh,
                        "age_s": round(age, 1)}
            if rel == "docs/app_version_latest.json":
                out[rel]["version"] = str(d.get("version") or "")
        except Exception as exc:  # noqa: BLE001
            out[rel] = {"ok": False, "file_ok": False, "fresh": False,
                        "error": "%s: %s" % (
                            type(exc).__name__, str(exc)[:120])}
    return out


def snapshot(root=".", sensors: dict = None, force: bool = False) -> dict:
    r = Path(root).resolve()
    key = str(r)
    now = time.time()
    if not force:
        hit = _CACHE.get(key)
        if hit and now - hit["ts"] < TTL_S:
            return hit["data"]
    anomalies = []
    comps = {}
    s = dict(sensors or {})
    app = dict(s.get("app") or {})
    dsh = dict(s.get("dsh") or {})
    arch = dict(s.get("architecture") or {})
    _gpid = 0
    try:
        _gj = json.loads((r / "dgtf_memory" / "autonomy" / "guard.json")
                         .read_text(encoding="utf-8", errors="replace"))
        _gpid = int(_gj.get("app_pid") or 0)
    except Exception:  # noqa: BLE001
        _gpid = 0
    _app_rss = _rss_mb(_gpid)
    _app_cpu = _cpu_pct(_gpid)
    comps["app"] = {
        "ok": app.get("ok"), "version": app.get("version"),
        "rss_mb": _app_rss, "cpu_pct": _app_cpu,
        "health_ok": app.get("health_ok"),
        "health_busy": app.get("health_busy"),
        "local_chain_ok": app.get("local_chain_ok"),
        "failed_checks": list(app.get("failed_checks") or [])[:8],
        "busy_checks": list(app.get("busy_checks") or [])[:8],
        "warnings": app.get("warnings"), "stale": app.get("stale")}
    comps["dsh"] = {"ok": dsh.get("ok"), "state": dsh.get("state")}
    comps["architecture"] = {"ok": arch.get("ok")}
    _legacy_retired = bool(app.get("local_autonomy_by_design")
                          or app.get("hybrid_ready"))
    if app.get("local_chain_ok") is False and not _legacy_retired:
        anomalies.append({"kind": "local_chain_degraded",
                          "severity": "med"})
    if ((app.get("health_ok") is False
         and not app.get("health_busy"))
            or app.get("failed_checks")):
        anomalies.append({"kind": "app_health_degraded",
                          "severity": "med"})
    if app.get("stale"):
        anomalies.append({"kind": "app_health_stale",
                          "severity": "low"})
    # BGE 在模型加载/重复实例竞争时健康检查可能 >2s；放宽到 5s 避免误报 down。
    bge = _http_json("http://127.0.0.1:8771/health", timeout=5.0)
    llm = _http_json("http://127.0.0.1:8772/health")
    shim = _port_open(8773)
    tsa = _port_open(8788)
    comps["bge_8771"] = {"ok": bge["ok"],
                         "latency_ms": bge.get("latency_ms")}
    comps["local_llm_8772"] = {
        "ok": llm["ok"],
        "latency_ms": llm.get("latency_ms"),
        "ready": (llm.get("data") or {}).get("status") == "ready"}
    comps["shim_8773"] = {"ok": bool(shim)}
    comps["tsa_8788"] = {"ok": bool(tsa)}
    _slow = []
    for _name, _r in (("bge", bge), ("local_llm", llm)):
        try:
            _ms = float(_r.get("latency_ms") or 0)
        except Exception:  # noqa: BLE001
            _ms = 0.0
        if _r.get("ok") and _ms > 2000:
            _slow.append("%s=%sms" % (_name, _ms))
    if _slow:
        anomalies.append({"kind": "service_slow", "severity": "low",
                          "detail": ",".join(_slow)})
    if not llm["ok"] and not _legacy_retired:
        anomalies.append({"kind": "local_llm_down", "severity": "med"})
    if not bge["ok"]:
        anomalies.append({"kind": "bge_down", "severity": "low"})
    if not shim and not _legacy_retired:
        anomalies.append({"kind": "llm_shim_down", "severity": "low"})
    if not tsa:
        anomalies.append({"kind": "tsa_down", "severity": "low"})
    workers = [
        _worker(r, "agent_daemon", "dgtf_memory/agent_daemon.app.pid"),
        _worker(r, "app_supervisor", "dgtf_memory/app_supervisor.pid"),
        _worker(r, "mission_worker", "dgtf_memory/super_agent_mission_worker.lock"),
        _worker(r, "rag_embed", "dgtf_memory/rag_embed.pid"),
        _worker(r, "tsa_lan", "dgtf_memory/tsa_lan.pid"),
        _chief(r),
    ]
    comps["workers"] = workers
    _wrss = round(sum(float(w.get("rss_mb") or 0) for w in workers), 1)
    _wcpu = round(sum(float(w.get("cpu_pct") or 0) for w in workers), 1)
    comps["workers_rss_mb"] = _wrss
    comps["workers_cpu_pct"] = _wcpu
    if _app_rss and _app_rss > 2000:
        anomalies.append({"kind": "app_memory_high", "severity": "med",
                          "detail": "rss_mb=%s" % _app_rss})
    if _app_cpu is not None and float(_app_cpu) > 90:
        anomalies.append({"kind": "app_cpu_high", "severity": "med",
                          "detail": "cpu_pct=%s" % _app_cpu})
    if _wrss > 4000:
        anomalies.append({"kind": "workers_memory_high", "severity": "low",
                          "detail": "rss_mb=%s" % _wrss})
    restarts = _restarts(r)
    comps["restarts"] = restarts
    try:
        _age_raw = restarts.get("automation_scan_age_s")
        _scan_age = (float(_age_raw) if _age_raw is not None else 99999.0)
        if (int(restarts.get("headless_count") or 0) > 0
                and _scan_age < 900):
            anomalies.append({"kind": "headless_automation",
                              "severity": "low",
                              "detail": "count=%s" % restarts.get(
                                  "headless_count")})
        if (int(restarts.get("selenium_procs") or 0) > 0
                and _scan_age < 900):
            anomalies.append({"kind": "selenium_automation",
                              "severity": "low",
                              "detail": "selenium=%s" % restarts.get(
                                  "selenium_procs")})
        if int(restarts.get("bge_procs") or 0) > 2:
            anomalies.append({"kind": "bge_duplicate", "severity": "low",
                              "detail": "bge_procs=%s" % restarts.get(
                                  "bge_procs")})
    except Exception:  # noqa: BLE001
        pass
    if int(restarts.get("pid_changes_1h") or 0) >= 8:
        anomalies.append({
            "kind": "app_restart_hot", "severity": "high",
            "detail": "pid_changes_1h=%s outages_1h=%s" % (
                restarts.get("pid_changes_1h"),
                restarts.get("outages_1h"))})
    elif restarts.get("flapping"):
        anomalies.append({
            "kind": "app_flapping", "severity": "med",
            "detail": "pid_changes_1h=%s outages_1h=%s" % (
                restarts.get("pid_changes_1h"),
                restarts.get("outages_1h"))})
    # mission_worker 是“按需启动、空闲退出”的 worker：空闲时锁文件里是死 pid
    # 属正常，不据此报警；只有队列里真有待办而 worker 不在时才报。
    missions = _missions(r)
    comps["missions"] = missions
    _mw_ok = next((bool(w.get("ok")) for w in workers
                   if w.get("name") == "mission_worker"), False)
    for w in workers:
        if w.get("name") == "mission_worker":
            continue
        if not w.get("ok"):
            anomalies.append({"kind": "worker_down", "severity": "med",
                              "detail": w.get("name")})
    if int((missions.get("counts") or {}).get("queued") or 0) > 0 and not _mw_ok:
        anomalies.append({"kind": "mission_worker_needed",
                          "severity": "med"})
    if missions.get("stale_n"):
        anomalies.append({"kind": "mission_stale", "severity": "high",
                          "detail": str(missions.get("stale_n"))})
    if int((missions.get("counts") or {}).get("blocked") or 0) > 0:
        anomalies.append({"kind": "mission_circuit_open", "severity": "low",
                          "detail": str((missions.get("counts") or {}).get("blocked"))})
    # claim.lock 是常驻 OS 锁文件，内容是最后一次持有者 pid；进程退出后
    # 内容仍是旧 pid 属正常，不做异常（claim_next 用 msvcrt/fcntl 锁）。
    actions = _actions(r)
    comps["actions"] = actions
    try:
        _ex = int(actions.get("open_external") or 0)
        if _ex > 0:
            _sev = "med" if float(
                actions.get("oldest_external_open_s") or 0) >= 3600 else "low"
            anomalies.append({
                "kind": ("external_automation_unresolved" if _sev == "med"
                         else "external_automation_action"),
                "severity": _sev,
                "detail": ",".join(
                    actions.get("open_external_signatures") or [])})
    except Exception:  # noqa: BLE001
        pass
    if int(actions.get("open") or 0) > 20:
        anomalies.append({"kind": "actions_backlog", "severity": "low",
                          "detail": str(actions.get("open"))})
    if float(actions.get("oldest_open_s") or 0) > 7 * 86400:
        anomalies.append({"kind": "actions_stale", "severity": "med",
                          "detail": "oldest_s=%s" % actions.get("oldest_open_s")})
    queue = _queue(r)
    comps["queue"] = queue
    if int(queue.get("queued") or 0) > 0:
        oldest = float(queue.get("oldest_queued_s") or 0)
        if oldest > 600:
            anomalies.append({"kind": "queue_stalled", "severity": "med",
                              "detail": "oldest=%ss" % round(oldest, 1)})
        if int(queue.get("queued") or 0) > 20:
            anomalies.append({"kind": "queue_backlog", "severity": "low",
                              "detail": str(queue.get("queued"))})
    try:
        from .sa_subsystems import _sa_subsystems
        _sa = _sa_subsystems(r)
    except Exception:  # noqa: BLE001
        _sa = {"error": "sa_subsystems_failed"}
    comps["sa_subsystems"] = _sa
    try:
        _wf = _sa.get("workflow") or {}
        if int(_wf.get("stale_running") or 0) > 0:
            anomalies.append({"kind": "workflow_stale", "severity": "med",
                              "detail": str(_wf.get("stale_running"))})
        if int(_wf.get("failed_24h") or 0) >= 3:
            anomalies.append({"kind": "workflow_failed", "severity": "low",
                              "detail": str(_wf.get("failed_24h"))})
        _tt = _sa.get("team_tasks") or {}
        if int(_tt.get("stale") or 0) > 0:
            anomalies.append({"kind": "team_tasks_stale", "severity": "low",
                              "detail": str(_tt.get("stale"))})
        _jb = _sa.get("jobs") or {}
        if int(_jb.get("stale") or 0) > 0:
            anomalies.append({"kind": "jobs_stale", "severity": "low",
                              "detail": str(_jb.get("stale"))})
        _sb = _sa.get("subagents") or {}
        if int(_sb.get("stale") or 0) > 0:
            anomalies.append({"kind": "subagents_stale", "severity": "low",
                              "detail": str(_sb.get("stale"))})
        _cp = _sa.get("context_policy") or {}
        if _cp.get("present") and not _cp.get("ok"):
            anomalies.append({"kind": "context_policy_invalid",
                              "severity": "med"})
        _cfg = _sa.get("config") or {}
        if _cfg.get("present") and not _cfg.get("ok"):
            anomalies.append({"kind": "sa_config_invalid", "severity": "med"})
        _dsh = _sa.get("dsh_state") or {}
        _rd = _dsh.get("recovery") or {}
        if _rd.get("present") and _rd.get("last_ok") is False:
            anomalies.append({"kind": "dsh_recovery_failed",
                              "severity": "med",
                              "detail": str(_rd.get("reason") or "")[:120]})
        _gd = _dsh.get("guard") or {}
        try:
            _ga = float(_gd.get("last_tick_age_s") or 0)
        except Exception:  # noqa: BLE001
            _ga = 0.0
        if _gd.get("enabled") and _ga > 90000:
            anomalies.append({"kind": "dsh_guard_stale",
                              "severity": "low",
                              "detail": "last_tick_age_s=%s" % round(_ga)})
        if int(_sa.get("approvals_pending") or 0) > 0:
            anomalies.append({"kind": "approvals_pending", "severity": "low",
                              "detail": str(_sa.get("approvals_pending"))})
        _sp = _sa.get("spill") or {}
        if float(_sp.get("mb") or 0) > 1000:
            anomalies.append({"kind": "spill_large", "severity": "low",
                              "detail": "mb=%s" % _sp.get("mb")})
    except Exception:  # noqa: BLE001
        pass
    evidence = _evidence(r)
    comps["evidence"] = evidence
    _live_ver = str(app.get("version") or "").strip()
    _doc_ver = str((evidence.get("docs/app_version_latest.json") or {})
                   .get("version") or "").strip()
    if _live_ver and _doc_ver and _live_ver != _doc_ver:
        anomalies.append({"kind": "app_version_drift", "severity": "med",
                          "detail": "live=%s doc=%s" % (_live_ver, _doc_ver)})
    for rel, row in evidence.items():
        if not row.get("fresh", False):
            anomalies.append({"kind": "evidence_stale", "severity": "low",
                              "detail": rel})
        elif not row.get("file_ok", False):
            anomalies.append({"kind": "evidence_failed", "severity": "low",
                              "detail": rel})
    try:
        free_gb = shutil.disk_usage(str(r)).free / (1024 ** 3)
    except Exception:  # noqa: BLE001
        free_gb = 0.0
    comps["disk"] = {"free_gb": round(free_gb, 1)}
    if free_gb < 2.0:
        anomalies.append({"kind": "disk_low", "severity": "high",
                          "detail": "%.1fGB" % free_gb})
    high = [a for a in anomalies if a.get("severity") == "high"]
    data = {"ok": not high, "ts": round(now, 1),
            "components": comps, "anomalies": anomalies}
    _CACHE[key] = {"ts": now, "data": data}
    return data
