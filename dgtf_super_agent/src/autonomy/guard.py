# -*- coding: utf-8 -*-
"""Outer autonomy supervisor for the 11-layer runtime and the App.

The autonomy loop is not only a goal runner: it owns the health of the
architecture it drives.  This guard:
- watches the latest 11-layer runs (sensors.architecture);
- watches App /api/health (sensors.app);
- restarts the App headless when it is down and the cooldown allows;
- leaves 11-layer repair as explicit goals for the policy/runner, never does
  silent code edits from the guard.

★ 2026-11-19：升级为 App 的“总守护”（chief guardian）。
- 每次 supervise 刷新 heartbeat/lease，外部看守（app_service_supervisor）
  以 lease 判断总守护是否在线，在线时把 App 重启权让给它；
- App 连续失败指数退避，达到阈值进入 degraded，每 30 分钟才再试一次，
  避免重启风暴；
- 事件写 guard_events.jsonl，guard.json 保留可审计快照。
- 边界：只管健康与安全重启；不做策略决策、不静默改代码、不碰审批/签署。
"""
from __future__ import annotations

import json
import os
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROLE = "app_chief_guardian"
LEASE_S = 120.0
MAX_APP_ATTEMPTS = 5
ESCALATE_COOLDOWN_S = 1800.0
LOCAL_LLM_REPAIR_COOLDOWN_S = 300.0
BGE_REPAIR_COOLDOWN_S = 180.0
TSA_REPAIR_COOLDOWN_S = 180.0
VERSION_CHECK_INTERVAL_S = 60.0
VERSION_ENTER_COOLDOWN_S = 300.0
AUTOPILOT_CYCLE_INTERVAL_S = 600.0


def _state_path(root: Path) -> Path:
    return root / "dgtf_memory" / "autonomy" / "guard.json"


def _load_state(root: Path) -> dict:
    try:
        return json.loads(_state_path(root).read_text(encoding="utf-8"))
    except Exception:
        return {}


def _events_path(root: Path) -> Path:
    return root / "dgtf_memory" / "autonomy" / "guard_events.jsonl"


def _event(root: Path, rec: dict) -> None:
    try:
        p = _events_path(root)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001
        pass


def _app_pid(port: int = 8765) -> int:
    """从监听端口反查 App PID（netstat -ano；不引入 psutil 依赖）。"""
    try:
        r = subprocess.run(["netstat", "-ano", "-p", "tcp"],
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=5)
        for line in (r.stdout or "").splitlines():
            parts = line.split()
            if len(parts) < 5:
                continue
            if parts[1].endswith(":" + str(port)) and parts[3].upper() in (
                    "LISTENING", "侦听"):
                try:
                    pid = int(parts[4])
                except Exception:  # noqa: BLE001
                    continue
                if pid > 0:
                    return pid
    except Exception:  # noqa: BLE001
        return 0
    return 0


def _pid_alive(pid) -> bool:
    """跨权限级别检查进程是否存活（Windows 用 OpenProcess，避免 os.kill 的坑）。"""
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
            h = ctypes.windll.kernel32.OpenProcess(
                0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                return False
            code = wintypes.DWORD()
            ok = ctypes.windll.kernel32.GetExitCodeProcess(
                h, ctypes.byref(code))
            ctypes.windll.kernel32.CloseHandle(h)
            return bool(ok) and int(code.value) == 259  # STILL_ACTIVE
        except Exception:  # noqa: BLE001
            return False
    try:
        os.kill(pid, 0)
        return True
    except Exception:  # noqa: BLE001
        return False


def _save_state(root: Path, st: dict) -> None:
    p = _state_path(root)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(st, ensure_ascii=False, indent=1),
                     encoding="utf-8")
    except Exception:
        pass


def _pythonw() -> str:
    exe = Path(sys.executable)
    for cand in (exe.with_name("pythonw.exe"), exe):
        if cand.is_file():
            return str(cand)
    return str(exe)


def _default_launcher(root: Path) -> dict:
    server = root / "dgtf_app" / "server.py"
    if not server.is_file():
        return {"ok": False, "error": "server.py_missing"}
    cmd = [_pythonw(), str(server), "--port", "8765"]
    # 保留 App 的 stdout/stderr，否则外部启动的 App 崩溃时没有任何 traceback，
    # “总守护”只能看到 down/restart，无法定位根因。
    out = err = None
    try:
        logdir = root / "dgtf_memory"
        logdir.mkdir(parents=True, exist_ok=True)
        out = (logdir / "chief_app_out.log").open("ab")
        err = (logdir / "chief_app_err.log").open("ab")
    except Exception:  # noqa: BLE001
        out = err = subprocess.DEVNULL
    try:
        p = subprocess.Popen(
            cmd, cwd=str(root), stdout=out, stderr=err,
            stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return {"ok": True, "pid": int(getattr(p, "pid", 0) or 0),
                "log": str(root / "dgtf_memory" / "chief_app_out.log")}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__,
                                                  str(exc)[:200])}
    finally:
        for _fh in (out, err):
            try:
                if _fh is not subprocess.DEVNULL:
                    _fh.close()
            except Exception:  # noqa: BLE001
                pass




def _dsh_exe():
    import os as _os
    cands = [_os.getenv("DGTF_DSH_EXE", "")]
    local = _os.getenv("LOCALAPPDATA", "")
    if local:
        cands += [str(Path(local) / "Programs" / "DeepSeek Harness"
                       / "DeepSeek Harness.exe"),
                  str(Path(local) / "DeepSeek Harness"
                       / "DeepSeek Harness.exe")]
    for c in cands:
        if c and Path(c).is_file():
            return str(c)
    return ""


def _dsh_process_running() -> bool:
    try:
        r = subprocess.run(["tasklist", "/FO", "CSV", "/NH"],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=15,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return "DeepSeek Harness.exe" in (r.stdout or "")
    except Exception:
        return False


def _creation_ms(info: dict) -> int:
    """解析 CIM CreationDate（/Date(ms)/）；失败返回 0。"""
    try:
        s = str((info or {}).get("CreationDate") or "")
        if "/Date(" in s:
            return int(s.split("/Date(", 1)[1].split(")", 1)[0])
    except Exception:  # noqa: BLE001
        pass
    return 0


def _alert(root: Path, rec: dict) -> None:
    """总守护告警落盘（alerts.jsonl），供人/其它会话审计不稳定事件。"""
    try:
        p = Path(root) / "dgtf_memory" / "autonomy" / "alerts.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": time.time(), "role": ROLE,
                                **dict(rec or {})},
                               ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001
        pass


def _ensure_open_action(root: Path, signature: str, action: str) -> dict:
    """把总守护无法自解的外部阻塞写成 SA 改进动作（同 signature 仅一条 open）。"""
    p = Path(root) / "dgtf_memory" / "improvement_actions.jsonl"
    try:
        if p.is_file():
            for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                try:
                    row = json.loads(line)
                except Exception:  # noqa: BLE001
                    continue
                if (str(row.get("signature")) == str(signature)
                        and str(row.get("status")) == "open"):
                    return {"ok": True, "existing": True,
                            "id": row.get("id")}
    except Exception:  # noqa: BLE001
        pass
    rec = {"id": "guardian-%d" % int(time.time() * 1000),
           "proposal_id": "", "signature": str(signature),
           "action": str(action)[:1000], "status": "open",
           "at": time.time(), "source": "guardian"}
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return {"ok": True, "existing": False, "id": rec["id"]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:200])}


def _open_guardian_signatures(root: Path) -> set:
    """当前仍有 open 的总守护动作（用于保持低频归因扫描，支撑自动闭环）。"""
    p = Path(root) / "dgtf_memory" / "improvement_actions.jsonl"
    out = set()
    try:
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                row = json.loads(line)
            except Exception:  # noqa: BLE001
                continue
            sig = str(row.get("signature") or "")
            if sig.startswith("guardian:") and row.get("status") == "open":
                out.add(sig)
    except Exception:  # noqa: BLE001
        pass
    return out


def _restart_rate_limit_present(root: Path) -> bool:
    """App 是否已实现重启限流（供自动关闭 restart_rate_limit 动作）。"""
    try:
        text = (Path(root) / "dgtf_app" / "server.py").read_text(
            encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        return False
    return any(token in text for token in (
        "DGTF_RESTART_LIMIT", "rate_limited", "restart_rate_limit"))


def _resolve_guardian_action(root: Path, signature: str) -> dict:
    """外部条件消失 30min 后，自动关闭总守护创建的 open 动作（幂等）。"""
    p = Path(root) / "dgtf_memory" / "improvement_actions.jsonl"
    if not p.is_file():
        return {"ok": True, "resolved": False}
    rows = []
    hit = None
    try:
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                row = json.loads(line)
            except Exception:  # noqa: BLE001
                continue
            if (str(row.get("signature")) == str(signature)
                    and str(row.get("status")) == "open"):
                row["status"] = "done"
                row["resolved_at"] = time.time()
                row["resolved_by"] = "guardian_auto"
                hit = row
            rows.append(row)
        if hit is not None:
            p.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n"
                                 for x in rows), encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:200])}
    return {"ok": True, "resolved": bool(hit),
            "id": (hit or {}).get("id")}


def _process_info(pid) -> dict:
    """Windows 取进程 ParentProcessId/Name/CommandLine；只在外部重启时调用。"""
    try:
        pid = int(pid or 0)
    except Exception:  # noqa: BLE001
        return {}
    if pid <= 0 or os.name != "nt":
        return {}
    ps = ("Get-CimInstance Win32_Process -Filter \"ProcessId=%d\" | "
          "Select-Object ProcessId,ParentProcessId,Name,CommandLine,"
          "CreationDate | ConvertTo-Json -Compress" % pid)
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=8,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        out = (r.stdout or "").strip()
        return json.loads(out) if out else {}
    except Exception:  # noqa: BLE001
        return {}


def _default_mission_launcher(root: Path) -> dict:
    """按需拉起 mission_worker（内核用常驻 OS 锁，重复启动会自行退出）。"""
    script = root / "scripts" / "mission_worker.py"
    if not script.is_file():
        return {"ok": False, "error": "mission_worker_missing"}
    cmd = [_pythonw(), str(script), "--interval", "2", "--slot", "0",
           "--idle-exit", "120"]
    try:
        p = subprocess.Popen(
            cmd, cwd=str(root), stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return {"ok": True, "pid": int(getattr(p, "pid", 0) or 0)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:200])}


def _legacy_0_5b_retired(root: Path) -> bool:
    """hybrid 打法下 0.5B 旧本地链退役：默认不再拉起 8772。

    显式在 mode 文件写 legacy_0_5b=true 才保留旧兜底。
    """
    try:
        p = root / "dgtf_memory" / "hybrid_chain_mode.json"
        d = json.loads(p.read_text(encoding="utf-8") or "{}")
        return str(d.get("mode") or "").lower() == "hybrid" and not bool(
            d.get("legacy_0_5b", False))
    except Exception:  # noqa: BLE001
        return False


def _default_local_llm_launcher(root: Path) -> dict:
    """本地 LLM 8772 掉线兜底拉起（App 侧 watchdog 之外的最后一道）。"""
    py = root / "local_model" / "envs" / "dgtf_llm_env" / "Scripts" / "python.exe"
    svc = root / "dgtf_local_llm" / "service.py"
    if not py.is_file() or not svc.is_file():
        return {"ok": False, "error": "local_llm_env_missing"}
    log = root / "dgtf_memory" / "chief_local_llm.log"
    env = dict(os.environ)
    env.update({"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
                "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"})
    try:
        log.parent.mkdir(parents=True, exist_ok=True)
        f = log.open("a", encoding="utf-8", errors="replace")
        f.write("\n[chief] start " + time.strftime("%Y-%m-%d %H:%M:%S") + "\n")
        f.flush()
        p = subprocess.Popen(
            [str(py), str(svc), "--port", "8772"], cwd=str(root), env=env,
            stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return {"ok": True, "pid": int(getattr(p, "pid", 0) or 0),
                "log": str(log)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:200])}


def _process_cmdlines(needle: str) -> list:
    """按命令行子串找进程（只用于降频/防重复启动，读操作）。"""
    try:
        ps = ("Get-CimInstance Win32_Process | Where-Object { "
              "$_.CommandLine -like '*%s*' } | Select-Object ProcessId,"
              "ParentProcessId,Name,CommandLine | ConvertTo-Json -Compress"
              % str(needle))
        r = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        out = (r.stdout or "").strip()
        if not out:
            return []
        data = json.loads(out)
        if isinstance(data, dict):
            return [data]
        return list(data or [])
    except Exception:  # noqa: BLE001
        return []


def _bge_process_running() -> bool:
    return bool(_process_cmdlines("rag_embed_service.py"))


def _automation_scan() -> dict:
    """只读扫描：无头浏览器进程 + BGE 实例数，用于外部重启归因。"""
    try:
        ps = ("Get-CimInstance Win32_Process | Where-Object { "
              "$_.CommandLine -match '--headless|rag_embed_service|msedgedriver' } | "
              "Select-Object ProcessId,ParentProcessId,Name,CommandLine | "
              "ConvertTo-Json -Compress")
        r = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        out = (r.stdout or "").strip()
        rows = json.loads(out) if out else []
        if isinstance(rows, dict):
            rows = [rows]
    except Exception:  # noqa: BLE001
        rows = []
    return _parse_automation_rows(rows)


def _parse_automation_rows(rows) -> dict:
    """解析进程行：headless 浏览器 / Selenium driver / BGE 实例数。"""
    headless = []
    drivers = []
    bge = 0
    for x in rows or []:
        if not isinstance(x, dict):
            continue
        cmd = str(x.get("CommandLine") or "")
        name = str(x.get("Name") or "").lower()
        if "rag_embed_service.py" in cmd:
            bge += 1
        _ppid = x.get("ParentProcessId")
        _pi = _process_info(_ppid) if _ppid else {}
        _common = {"pid": x.get("ProcessId"), "parent": _ppid,
                   "parent_name": str(_pi.get("Name") or "")[:80],
                   "parent_cmd": str(_pi.get("CommandLine") or "")[:240],
                   "name": x.get("Name"), "cmd": cmd[:240]}
        if "--headless" in cmd and (name.startswith("msedge")
                                    or name.startswith("chrome")):
            headless.append(dict(_common))
        # 只按可执行文件名识别，避免扫描命令自身包含 msedgedriver 字样而自命中。
        if name.startswith("msedgedriver"):
            drivers.append(dict(_common))
    return {"headless": headless[:5], "drivers": drivers[:5],
            "bge_procs": bge}


def _default_bge_launcher(root: Path) -> dict:
    """BGE 8771 掉线兜底拉起（App watchdog 之外的最后一层）。"""
    py = root / "local_model" / "envs" / "dgtf_llm_env" / "Scripts" / "python.exe"
    svc = root / "dgtf_app" / "rag_embed_service.py"
    if not py.is_file() or not svc.is_file():
        return {"ok": False, "error": "bge_env_missing"}
    log = root / "dgtf_memory" / "chief_bge.log"
    env = dict(os.environ)
    env.update({"PYTHONUTF8": "1", "HF_HUB_OFFLINE": "1",
                "TRANSFORMERS_OFFLINE": "1"})
    try:
        log.parent.mkdir(parents=True, exist_ok=True)
        f = log.open("a", encoding="utf-8", errors="replace")
        f.write("\n[chief] bge start " + time.strftime("%Y-%m-%d %H:%M:%S") + "\n")
        f.flush()
        p = subprocess.Popen(
            [str(py), str(svc)], cwd=str(root), env=env,
            stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return {"ok": True, "pid": int(getattr(p, "pid", 0) or 0),
                "log": str(log)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:200])}


def _default_tsa_launcher(root: Path) -> dict:
    """TSA LAN 8788 掉线兜底：复用 dgtf_app.tsa_autostart.ensure_lan_tsa。"""
    script = root / "scripts" / "tsa_lan_server.py"
    autostart = root / "dgtf_app" / "tsa_autostart.py"
    if not script.is_file() or not autostart.is_file():
        return {"ok": False, "error": "tsa_launcher_missing"}
    code = ("import sys;sys.path.insert(0, 'dgtf_app');"
            "from tsa_autostart import ensure_lan_tsa;"
            "print(ensure_lan_tsa())")
    log = root / "dgtf_memory" / "chief_tsa.log"
    try:
        log.parent.mkdir(parents=True, exist_ok=True)
        f = log.open("a", encoding="utf-8", errors="replace")
        f.write("\n[chief] tsa ensure " + time.strftime("%Y-%m-%d %H:%M:%S") + "\n")
        f.flush()
        p = subprocess.Popen(
            [_pythonw(), "-c", code], cwd=str(root),
            stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return {"ok": True, "pid": int(getattr(p, "pid", 0) or 0),
                "log": str(log)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:200])}


_EVIDENCE_REFRESH = {
    "docs/app_version_latest.json": ["scripts/app_version_check.py"],
    "docs/outputs_audit_latest.json": [
        "scripts/outputs_library_audit.py", "--json-out",
        "docs/outputs_audit_latest.json"],
    "docs/proposals_self_review_latest.json": [
        "scripts/review_pending_proposals.py", "--json-out",
        "docs/proposals_self_review_latest.json"],
    "docs/proposals_reassess_latest.json": [
        "scripts/reassess_audit_proposals.py"],
    "docs/file_integrity_latest.json": ["scripts/file_integrity_check.py"],
    # 重证据：app_full_check 同时刷新 app_audit + ui_audit，12h 冷却。
    "docs/app_audit_latest.json": [
        "scripts/app_full_check.py", "--json-out",
        "docs/app_audit_latest.json"],
}

_EVIDENCE_COOLDOWN = {
    "docs/app_version_latest.json": 600.0,
    "docs/app_audit_latest.json": 7200.0,
    "docs/outputs_audit_latest.json": 7200.0,
    "docs/proposals_self_review_latest.json": 7200.0,
    "docs/proposals_reassess_latest.json": 7200.0,
    "docs/file_integrity_latest.json": 7200.0,
}


def _default_evidence_launcher(root: Path, rel: str) -> dict:
    """过期/漂移的快速证据：只读/可重算脚本后台刷新（不碰 App 代码）。"""
    parts = _EVIDENCE_REFRESH.get(str(rel))
    if not parts:
        return {"ok": False, "error": "no_refresh_recipe"}
    cmd = [sys.executable]
    for x in parts:
        cmd.append(str(root / x) if str(x).startswith("scripts/")
                   else str(x))
    try:
        p = subprocess.Popen(
            cmd, cwd=str(root), stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return {"ok": True, "pid": int(getattr(p, "pid", 0) or 0),
                "rel": rel}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:200])}


def _app_token(root: Path) -> str:
    try:
        return (Path(root) / "dgtf_memory" / ".access_token").read_text(
            encoding="utf-8", errors="replace").strip()
    except Exception:  # noqa: BLE001
        return ""


def _default_version_info(root: Path) -> dict:
    """App 版本检测：当前进程版本/最新文件版本/available。"""
    url = "https://127.0.0.1:8765/api/app/version"
    tok = _app_token(root)
    if tok:
        url += "?t=" + tok
    try:
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen(url, timeout=6, context=ctx) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:160])}


def _default_app_restart(root: Path) -> dict:
    """安全触发 App 自带重启（进入新版本）；busy 时返回 409。"""
    url = "https://127.0.0.1:8765/api/app/restart"
    tok = _app_token(root)
    if tok:
        url += "?t=" + tok
    req = urllib.request.Request(
        url, data=b"{}", method="POST",
        headers={"Content-Type": "application/json"})
    try:
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen(req, timeout=8, context=ctx) as r:
            body = r.read().decode("utf-8", "replace")
            try:
                data = json.loads(body)
            except Exception:  # noqa: BLE001
                data = {"raw": body[:200]}
            return {"ok": bool(data.get("ok")), "status": int(r.status),
                    "data": data}
    except urllib.error.HTTPError as exc:
        try:
            data = json.loads(exc.read().decode("utf-8", "replace"))
        except Exception:  # noqa: BLE001
            data = {}
        return {"ok": False, "status": int(exc.code), "data": data}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "status": 0, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:160])}


def _default_autopilot_cycle(root: Path) -> dict:
    """总守护巡检触发 App 安全闭环 + 提案修复（App 侧后台线程执行）。"""
    url = "https://127.0.0.1:8765/api/agent/autopilot/action"
    tok = _app_token(root)
    if tok:
        url += "?t=" + tok
    req = urllib.request.Request(
        url, data=json.dumps({"action": "cycle"}).encode("utf-8"),
        method="POST", headers={"Content-Type": "application/json"})
    try:
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen(req, timeout=8, context=ctx) as r:
            body = r.read().decode("utf-8", "replace")
            try:
                data = json.loads(body)
            except Exception:  # noqa: BLE001
                data = {"raw": body[:200]}
            return {"ok": bool(data.get("ok")), "status": int(r.status),
                    "started": bool(data.get("started")), "data": data}
    except urllib.error.HTTPError as exc:
        try:
            data = json.loads(exc.read().decode("utf-8", "replace"))
        except Exception:  # noqa: BLE001
            data = {}
        return {"ok": False, "status": int(exc.code), "data": data}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "status": 0, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:160])}


def _default_boot_check_launcher(root: Path) -> dict:
    """启动链证据过期时只读刷新 docs/boot_readiness_latest.json。"""
    script = root / "scripts" / "boot_readiness_check.py"
    if not script.is_file():
        return {"ok": False, "error": "boot_check_script_missing"}
    try:
        p = subprocess.Popen(
            [sys.executable, str(script), "--json-out",
             "docs/boot_readiness_latest.json"],
            cwd=str(root), stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return {"ok": True, "pid": int(getattr(p, "pid", 0) or 0)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:200])}


def _default_dsh_launcher(root: Path) -> dict:
    if _dsh_process_running():
        return {"ok": False, "reason": "gui_running"}
    exe = _dsh_exe()
    if not exe:
        return {"ok": False, "reason": "dsh_exe_not_found"}
    try:
        p = subprocess.Popen([exe], cwd=str(root),
                             stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL,
                             stdin=subprocess.DEVNULL,
                             creationflags=getattr(subprocess,
                                                   "CREATE_NO_WINDOW", 0))
        return {"ok": True, "pid": int(getattr(p, "pid", 0) or 0)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:200])}


def supervise(root=".", sensors: dict = None, launcher=None,
              cooldown_s: float = 300.0, repair_enabled=None,
              dsh_launcher=None, mission_launcher=None,
              local_llm_launcher=None, bge_launcher=None,
              tsa_launcher=None, boot_check_launcher=None,
              bge_probe=None, evidence_launcher=None,
              automation_scanner=None, version_client=None,
              restart_client=None, autopilot_client=None) -> dict:
    """Observe 11 layers + App; repair only the safe, reversible part.

    ★ 2026-11-19：App 总守护（chief guardian）契约。
    - 每次调用刷新 heartbeat/lease；外部看守据此判断总守护是否在线；
    - App 连续失败指数退避，超过阈值进入 degraded，每 30 分钟才再试；
    - 重启/升级事件写 guard_events.jsonl，guard.json 保留可审计快照；
    - 边界：只管健康与安全重启，不做策略决策、不静默改代码、不碰审批。
    """
    r = Path(root).resolve()
    s = dict(sensors or {})
    now = time.time()
    st = _load_state(r)
    actions = []
    app = dict(s.get("app") or {})
    app_ok = app.get("ok") is True
    app_down = (app.get("ok") is False)
    if repair_enabled is None:
        repair_enabled = os.getenv("DGTF_AUTONOMY_APP_REPAIR", "1") not in (
            "0", "false", "off", "no")
    attempts = int(st.get("app_attempts") or 0)
    if app_ok:
        attempts = 0
        st["degraded"] = False
        st["last_app_error"] = ""
    elif app_down:
        st["last_app_error"] = str(app.get("error") or "")[:300]
    st["role"] = ROLE
    st["heartbeat_ts"] = now
    st["lease_until"] = now + LEASE_S
    st["app_attempts"] = attempts
    st["degraded"] = bool(st.get("degraded"))
    st["app_pid_changes"] = int(st.get("app_pid_changes") or 0)
    st["external_app_pid_changes"] = int(
        st.get("external_app_pid_changes") or 0)
    st["app_outages"] = int(st.get("app_outages") or 0)
    st["app_pid_change_history"] = [
        float(x) for x in (st.get("app_pid_change_history") or [])
        if float(x) > now - 86400][-100:]
    st["app_outage_history"] = [
        float(x) for x in (st.get("app_outage_history") or [])
        if float(x) > now - 86400][-100:]
    # App 身份/重启追踪：即使健康检查没抓到短暂 downtime，PID 变化也能记到。
    _pid = 0
    try:
        _pid = int(app.get("pid") or 0)
    except Exception:  # noqa: BLE001
        _pid = 0
    if not _pid:
        _pid = _app_pid()
    # ★ 2026-11-19：端口还开着但 /api/health 超时，多半是 App 忙/卡，不是“死了”。
    #   此时**不要**拉起第二个 App（单实例锁会让新进程直接退出，只剩重启风暴）；
    #   把 kill/重启交给 supervisor 的 18-tick 卡死判定，端口真正关闭后总守护再重启。
    _port_open = app.get("port_open")
    if _port_open is None:
        _port_open = bool(_pid)
    _port_open = bool(_port_open)
    st["app_port_open"] = _port_open
    if app_down and _port_open:
        st["app_busy_ticks"] = int(st.get("app_busy_ticks") or 0) + 1
        st["last_app_busy_ts"] = now
    elif app_ok:
        st["app_busy_ticks"] = 0
    _old_pid = int(st.get("app_pid") or 0)
    if _pid:
        if _old_pid and _pid != _old_pid:
            st["app_pid_changes"] = int(st.get("app_pid_changes") or 0) + 1
            st["last_app_pid_change_ts"] = now
            try:
                _last_restart = float(st.get("last_app_restart") or 0)
            except Exception:  # noqa: BLE001
                _last_restart = 0.0
            _external = not (_last_restart
                             and 0 <= now - _last_restart <= 90)
            st["app_pid_change_history"] = list(
                st.get("app_pid_change_history") or [])[-99:] + [now]
            _src = {}
            if _external:
                st["external_app_pid_changes"] = int(
                    st.get("external_app_pid_changes") or 0) + 1
                st["external_pid_change_history"] = list(
                    st.get("external_pid_change_history") or [])[-99:] + [now]
                st["last_external_app_pid_change_ts"] = now
                # 外部重启来源：新 App 的父进程命令行（若父进程还活着）。
                _app_info = _process_info(_pid) or {}
                _ppid = 0
                try:
                    _ppid = int(_app_info.get("ParentProcessId") or 0)
                except Exception:  # noqa: BLE001
                    _ppid = 0
                _parent = _process_info(_ppid) if _ppid else {}
                # PID 可能被复用（旧 App 退出后同 pid 变成 powershell）；
                # 父进程创建时间必须不晚于新 App，否则丢弃父进程详情。
                _app_ms = _creation_ms(_app_info)
                _par_ms = _creation_ms(_parent)
                if (_parent and _app_ms and _par_ms
                        and _par_ms > _app_ms):
                    _parent = {}
                _src = {"ppid": _ppid,
                        "parent_name": str((_parent or {}).get("Name")
                                           or "")[:120],
                        "parent_cmd": str((_parent or {}).get("CommandLine")
                                          or "")[:700]}
                st["last_external_app_source"] = {
                    "ts": now, "new_pid": _pid, **_src}
            _event(r, {"ts": now, "role": ROLE, "event": "app_pid_changed",
                       "old_pid": _old_pid, "new_pid": _pid,
                       "external": _external,
                       "source": _src if _external else {},
                       "last_restart_age_s": (
                           round(now - _last_restart, 1)
                           if _last_restart else None)})
        if _pid != _old_pid or not st.get("app_pid_since"):
            st["app_pid_since"] = now
        st["app_pid"] = _pid
    st["app_uptime_s"] = (round(now - float(st.get("app_pid_since") or now), 1)
                          if st.get("app_pid") else None)
    # 稳定性台账：只记录“两次 tick 之间仍可观测到”的 downtime；
    # 短于采样间隔的外部重启看不见，但会体现在 supervisor/App 重启日志里。
    if app_ok:
        if st.get("app_down_since"):
            try:
                _down_s = max(0.0, now - float(st.get("app_down_since")))
            except Exception:  # noqa: BLE001
                _down_s = 0.0
            st["last_outage_s"] = round(_down_s, 1)
            st["last_app_up_ts"] = now
            st["app_down_since"] = 0
            if _down_s >= 30.0:
                st["long_outages"] = int(st.get("long_outages") or 0) + 1
            _event(r, {"ts": now, "role": ROLE, "event": "app_up",
                       "outage_s": st["last_outage_s"]})
    elif app_down:
        if not st.get("app_down_since"):
            st["app_down_since"] = now
            st["app_outages"] = int(st.get("app_outages") or 0) + 1
            st["app_outage_history"] = list(
                st.get("app_outage_history") or [])[-99:] + [now]
            _event(r, {"ts": now, "role": ROLE, "event": "app_down",
                       "error": str(app.get("error") or "")[:200]})
    # 动态稳定性：最近 1h 的 pid 变化/outage 计数与 flapping 标记。
    _prev_flap = bool(st.get("app_flapping"))
    st["app_pid_changes_1h"] = _recent_count(
        st.get("app_pid_change_history"), now, 3600)
    st["app_outages_1h"] = _recent_count(
        st.get("app_outage_history"), now, 3600)
    st["external_pid_changes_1h"] = _recent_count(
        st.get("external_pid_change_history"), now, 3600)
    st["app_flapping"] = bool(st["app_pid_changes_1h"] >= 4
                              or st["app_outages_1h"] >= 2)
    if st["app_flapping"] and not _prev_flap:
        _event(r, {"ts": now, "role": ROLE, "event": "app_flapping",
                   "pid_changes_1h": st["app_pid_changes_1h"],
                   "outages_1h": st["app_outages_1h"]})
        st["alerts_total"] = int(st.get("alerts_total") or 0) + 1
        st["last_alert_ts"] = now
        st["last_flap_alert_ts"] = now
        st["last_flap_alert_ts"] = now
        _alert(r, {"kind": "app_flapping",
                   "severity": ("high" if st["app_pid_changes_1h"] >= 8
                                else "med"),
                   "detail": "pid_changes_1h=%s outages_1h=%s" % (
                       st["app_pid_changes_1h"],
                       st["app_outages_1h"]),
                   "source": st.get("last_external_app_source") or {}})
    elif st["app_flapping"]:
        # 持续 flapping：每 30 分钟重复告警一次，避免只记录跳变后失声。
        try:
            _last_flap_alert = float(st.get("last_flap_alert_ts") or 0)
        except Exception:  # noqa: BLE001
            _last_flap_alert = 0.0
        if now - _last_flap_alert >= 1800:
            st["last_flap_alert_ts"] = now
            st["flapping_alerts"] = int(st.get("flapping_alerts") or 0) + 1
            st["alerts_total"] = int(st.get("alerts_total") or 0) + 1
            st["last_alert_ts"] = now
            _alert(r, {"kind": "app_flapping_sustained",
                       "severity": ("high" if st["app_pid_changes_1h"] >= 8
                                    else "med"),
                       "detail": "pid_changes_1h=%s outages_1h=%s" % (
                           st["app_pid_changes_1h"],
                           st["app_outages_1h"]),
                       "source": st.get("last_external_app_source") or {}})
    elif _prev_flap and not st["app_flapping"]:
        _event(r, {"ts": now, "role": ROLE, "event": "app_flapping_clear",
                   "pid_changes_1h": st["app_pid_changes_1h"],
                   "outages_1h": st["app_outages_1h"]})
    # 限流动作闭环：App 已实现重启限流（代码含标记）则自动关闭该动作。
    if (now - float(st.get("last_rate_limit_check") or 0) >= 300):
        st["last_rate_limit_check"] = now
        if ("guardian:restart_rate_limit" in _open_guardian_signatures(r)
                and _restart_rate_limit_present(r)):
            _rlr = _resolve_guardian_action(
                r, "guardian:restart_rate_limit")
            if _rlr.get("resolved"):
                actions.append({"action": "resolve_restart_rate_limit",
                                "result": _rlr, "ts": now})
                _event(r, {"ts": now, "role": ROLE,
                           "event": "restart_rate_limit_implemented",
                           "result": _rlr})
    # 规则兜底：重启风暴无法自解时，升级为“App 重启端点限流”的可执行改进动作。
    _hot_now = int(st.get("app_pid_changes_1h") or 0) >= 8
    if _hot_now:
        st["last_restart_hot_seen"] = now
        if now - float(st.get("last_rate_limit_action") or 0) >= 3600:
            st["last_rate_limit_action"] = now
            _ensure_open_action(
                r, "guardian:restart_rate_limit",
                "App 1h 内重启 %d 次（外部自动化触发）。建议为 /api/app/restart "
                "增加 1h 限流（如 3 次/h，保留 busy 409 语义），并停止外部 "
                "Selenium/无头会话；需 App 版本协调。" % int(
                    st.get("app_pid_changes_1h") or 0))
    elif (st.get("last_restart_hot_seen")
          and (now - float(st.get("last_restart_hot_seen") or 0) >= 3600)
          and "guardian:restart_rate_limit"
          in _open_guardian_signatures(r)):
        _rlq = _resolve_guardian_action(
            r, "guardian:restart_rate_limit")
        if _rlq.get("resolved"):
            actions.append({"action": "resolve_restart_rate_limit_quiet",
                            "result": _rlq, "ts": now})
            _event(r, {"ts": now, "role": ROLE,
                       "event": "restart_rate_limit_quiet_resolved",
                       "result": _rlq})
    # 自动化归因：flapping 时每 5min 只读扫描无头浏览器/BGE 进程数。
    _scan_iv = (60.0 if (int(st.get("headless_count") or 0) > 0
                         or int(st.get("selenium_procs") or 0) > 0)
                else 300.0)
    _need_scan = bool(
        st["app_flapping"]
        or int(st.get("bge_procs") or 0) > 2
        or int(st.get("headless_count") or 0) > 0
        or int(st.get("selenium_procs") or 0) > 0
        or _open_guardian_signatures(r))
    if _need_scan and (
            now - float(st.get("automation_scan_ts") or 0) >= _scan_iv):
        try:
            _scan = (automation_scanner or _automation_scan)()
        except Exception:  # noqa: BLE001
            _scan = {}
        st["automation_scan_ts"] = now
        _hl = list((_scan or {}).get("headless") or [])[:5]
        _drv = list((_scan or {}).get("drivers") or [])[:5]
        st["headless_browsers"] = _hl
        st["headless_count"] = len(_hl)
        st["selenium_drivers"] = _drv
        st["selenium_procs"] = len(_drv)
        _auto_hit = bool(_hl or _drv)
        try:
            _bge_n = int((_scan or {}).get("bge_procs") or 0)
        except Exception:  # noqa: BLE001
            _bge_n = 0
        st["bge_procs"] = _bge_n
        if _auto_hit:
            st["last_headless_seen"] = now
        elif (now - float(st.get("last_headless_seen") or 0) >= 1800):
            _rr = _resolve_guardian_action(
                r, "guardian:headless_automation")
            if _rr.get("resolved"):
                _event(r, {"ts": now, "role": ROLE,
                           "event": "action_auto_resolved",
                           "signature": "guardian:headless_automation",
                           "result": _rr})
        if _bge_n > 2:
            st["last_bge_dup_seen"] = now
        elif (now - float(st.get("last_bge_dup_seen") or 0) >= 1800):
            _rr2 = _resolve_guardian_action(r, "guardian:bge_duplicate")
            if _rr2.get("resolved"):
                _event(r, {"ts": now, "role": ROLE,
                           "event": "action_auto_resolved",
                           "signature": "guardian:bge_duplicate",
                           "result": _rr2})
        if _auto_hit and now - float(
                st.get("last_headless_alert") or 0) >= 1800:
            st["last_headless_alert"] = now
            st["alerts_total"] = int(st.get("alerts_total") or 0) + 1
            st["last_alert_ts"] = now
            _alert(r, {"kind": "headless_automation", "severity": "med",
                       "detail": "headless=%d drivers=%d pids=%s parents=%s" % (
                           len(_hl), len(_drv),
                           [x.get("pid") for x in (_hl + _drv)],
                           [x.get("parent_name") or x.get("parent")
                            for x in (_hl + _drv)])})
        if _auto_hit:
            # 动作与告警冷却解耦：一检测到就升级，告警仍按 30min 降噪。
            _all = _hl + _drv
            _pars = [x.get("parent_cmd") or x.get("parent_name")
                     for x in _all][:2]
            _ensure_open_action(
                r, "guardian:headless_automation",
                "外部 Selenium/无头浏览器正在高频重启 App"
                "（headless=%d drivers=%d pids=%s, parents=%s），"
                "总守护无法终止其它会话进程；需人工停止/限制该自动化会话，"
                "或授权在 /api/app/restart 加 1h 限流。" % (
                    len(_hl), len(_drv), [x.get("pid") for x in _all],
                    _pars))
        if _bge_n > 2 and now - float(
                st.get("last_bge_dup_alert") or 0) >= 1800:
            st["last_bge_dup_alert"] = now
            _alert(r, {"kind": "bge_duplicate", "severity": "med",
                       "detail": "bge_procs=%d" % _bge_n})
            _ensure_open_action(
                r, "guardian:bge_duplicate",
                "检测到 BGE rag_embed_service.py 重复实例（bge_procs=%d）："
                "App 与外部会话同时拉起会拖慢 8771；需外部会话收敛或统一 "
                "BGE 启动入口。" % _bge_n)
    # 指数退避：300s → 600 → 1200 → 2400；degraded 后固定 30 分钟一次。
    eff_cooldown = float(cooldown_s) * (2 ** min(attempts, 4))
    if st["degraded"]:
        eff_cooldown = max(float(cooldown_s), ESCALATE_COOLDOWN_S)
    last = float(st.get("last_app_restart") or 0)
    # 规则兜底：外部重启风暴期，App 刚 down 的几秒内先让外部重启动作完成，
    # 总守护不抢跑；超过宽限仍由总守护恢复，避免“双启动”竞争。
    _hot = bool(st.get("app_flapping")
                or int(st.get("app_pid_changes_1h") or 0) >= 8)
    try:
        _down_age = (now - float(st.get("app_down_since") or now)
                     if app_down else 0.0)
    except Exception:  # noqa: BLE001
        _down_age = 0.0
    _grace = 8.0 if _hot else 0.0
    if (app_down and not _port_open and repair_enabled
            and (now - last) >= eff_cooldown
            and _down_age >= _grace):
        launch = launcher or _default_launcher
        try:
            res = launch(r)
        except Exception as exc:  # noqa: BLE001
            res = {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:200])}
        st["last_app_restart"] = now
        st["last_app_result"] = res
        st["app_attempts"] = attempts + 1
        st["app_restarts"] = int(st.get("app_restarts") or 0) + 1
        if not res.get("ok"):
            st["last_app_error"] = str(res.get("error") or "")[:300]
        actions.append({"action": "restart_app", "result": res,
                        "attempt": st["app_attempts"], "ts": now})
        _event(r, {"ts": now, "role": ROLE, "event": "restart_app",
                   "attempt": st["app_attempts"], "result": res})
        if st["app_attempts"] >= MAX_APP_ATTEMPTS and not st["degraded"]:
            st["degraded"] = True
            st["last_escalation_ts"] = now
            actions.append({"action": "escalate", "reason": "app_restart_storm",
                            "attempts": st["app_attempts"], "ts": now})
            _event(r, {"ts": now, "role": ROLE, "event": "escalate",
                       "reason": "app_restart_storm",
                       "attempts": st["app_attempts"]})
    dsh = dict(s.get("dsh") or {})
    # 只重启“真的下线”的 DSH：端口还在、只是 RPC 超时（GUI 正在用的 DSH）
    # 不自动重启，否则会把用户/巡检会话打断，且 launcher 也会拒绝 gui_running。
    # sensors.dsh 不一定带 port_ok；GUI 正在用时无论如何都不自动重启 DSH。
    dsh_gui = bool(dsh.get("ok") is False and _dsh_process_running())
    st["dsh_gui_running"] = dsh_gui
    dsh_down = (dsh.get("ok") is False and dsh.get("port_ok") is not True
                and not dsh_gui)
    if (repair_enabled and app_ok and dsh_down
            and (now - float(st.get("last_dsh_restart") or 0)) >= float(cooldown_s)):
        launch_dsh = dsh_launcher or _default_dsh_launcher
        try:
            res_d = launch_dsh(r)
        except Exception as exc:  # noqa: BLE001
            res_d = {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:200])}
        st["last_dsh_restart"] = now
        st["last_dsh_result"] = res_d
        st["dsh_restarts"] = int(st.get("dsh_restarts") or 0) + 1
        actions.append({"action": "restart_dsh", "result": res_d, "ts": now})
        _event(r, {"ts": now, "role": ROLE, "event": "restart_dsh",
                   "result": res_d})
    project = dict(s.get("project") or {})
    st["project_ok"] = project.get("ok")
    _proj_anoms = project.get("anomalies") or []
    st["project_anomalies"] = [a.get("kind") for a in _proj_anoms][:12]
    # ★ 2026-11-30 运维交接：维护任务新鲜度由总守护接管（只读检查 + 告警，6h 去重）。
    #   检查项见 autonomy/ops_watch.py（五个维护动作最近一次落盘时间）。
    try:
        from . import ops_watch as _ops_watch
        _ops = _ops_watch.collect(r)
        st["ops_watch"] = _ops
        _ops_seen = st.get("ops_alert_ts")
        if not isinstance(_ops_seen, dict):
            _ops_seen = {}
        for _it in (_ops.get("issues") or []):
            _okey = str(_it.get("name") or _it.get("kind") or "?")
            if now - float(_ops_seen.get(_okey) or 0) >= 6 * 3600:
                _alert(r, {"kind": "ops_watch", "severity": "med",
                           "detail": _it.get("detail") or _okey})
                actions.append({"action": "ops_watch_alert",
                                "detail": _it.get("detail"), "ts": now})
                _ops_seen[_okey] = now
        st["ops_alert_ts"] = _ops_seen
    except Exception as exc:  # noqa: BLE001
        st["ops_watch"] = {"ok": False,
                           "error": "%s: %s" % (type(exc).__name__, exc)}
    # 总守护巡检：安全闭环 + 提案修复（与 App autopilot 同一套安全策略）。
    _auto_cycle_client = autopilot_client
    _auto_cycle_ok = bool(
        _auto_cycle_client or (r / "dgtf_app" / "server.py").is_file())
    if (repair_enabled and app_ok and _auto_cycle_ok
            and (now - float(st.get("last_autopilot_cycle") or 0))
            >= AUTOPILOT_CYCLE_INTERVAL_S):
        st["last_autopilot_cycle"] = now
        try:
            _ac = (_auto_cycle_client or _default_autopilot_cycle)(r)
        except Exception as exc:  # noqa: BLE001
            _ac = {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:160])}
        st["autopilot_cycles"] = int(st.get("autopilot_cycles") or 0) + 1
        actions.append({"action": "autopilot_cycle", "result": _ac,
                        "ts": now})
        _event(r, {"ts": now, "role": ROLE,
                   "event": "autopilot_cycle", "result": _ac})
    # 本地 LLM 8772 掉线：App/local_chain watchdog 之外的安全兜底。
    if (repair_enabled and app_ok and not _legacy_0_5b_retired(r)
            and any(a.get("kind") == "local_llm_down" for a in _proj_anoms)
            and (now - float(st.get("last_local_llm_repair") or 0))
            >= LOCAL_LLM_REPAIR_COOLDOWN_S):
        _llm = local_llm_launcher or _default_local_llm_launcher
        try:
            _lres = _llm(r)
        except Exception as exc:  # noqa: BLE001
            _lres = {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:200])}
        st["last_local_llm_repair"] = now
        st["local_llm_repairs"] = int(st.get("local_llm_repairs") or 0) + 1
        actions.append({"action": "repair_local_llm",
                        "result": _lres, "ts": now})
        _event(r, {"ts": now, "role": ROLE,
                   "event": "repair_local_llm", "result": _lres})
    # BGE 8771 掉线：App watchdog 之外的安全兜底；rag_embed worker 存活时不重复启动。
    _rag_ok = False
    try:
        _workers = ((project.get("components") or {}).get("workers") or [])
        _rag_ok = any(w.get("name") == "rag_embed" and w.get("ok")
                      for w in _workers)
    except Exception:  # noqa: BLE001
        _rag_ok = False
    _bge_alive = False
    if any(a.get("kind") == "bge_down" for a in _proj_anoms):
        try:
            _bge_alive = bool((bge_probe or _bge_process_running)())
        except Exception:  # noqa: BLE001
            _bge_alive = False
    if (repair_enabled and app_ok and not _rag_ok and not _bge_alive
            and any(a.get("kind") == "bge_down" for a in _proj_anoms)
            and (now - float(st.get("last_bge_repair") or 0))
            >= BGE_REPAIR_COOLDOWN_S):
        _bge = bge_launcher or _default_bge_launcher
        try:
            _bres = _bge(r)
        except Exception as exc:  # noqa: BLE001
            _bres = {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:200])}
        st["last_bge_repair"] = now
        st["bge_repairs"] = int(st.get("bge_repairs") or 0) + 1
        actions.append({"action": "repair_bge", "result": _bres, "ts": now})
        _event(r, {"ts": now, "role": ROLE,
                   "event": "repair_bge", "result": _bres})
    # TSA LAN 8788 掉线：TSA worker 不存活时兜底拉起（复用官方 autostart）。
    _tsa_ok = False
    try:
        _workers = ((project.get("components") or {}).get("workers") or [])
        _tsa_ok = any(w.get("name") == "tsa_lan" and w.get("ok")
                      for w in _workers)
    except Exception:  # noqa: BLE001
        _tsa_ok = False
    if (repair_enabled and app_ok and not _tsa_ok
            and any(a.get("kind") == "tsa_down" for a in _proj_anoms)
            and (now - float(st.get("last_tsa_repair") or 0))
            >= TSA_REPAIR_COOLDOWN_S):
        _tsa = tsa_launcher or _default_tsa_launcher
        try:
            _tres = _tsa(r)
        except Exception as exc:  # noqa: BLE001
            _tres = {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:200])}
        st["last_tsa_repair"] = now
        st["tsa_repairs"] = int(st.get("tsa_repairs") or 0) + 1
        actions.append({"action": "repair_tsa", "result": _tres, "ts": now})
        _event(r, {"ts": now, "role": ROLE,
                   "event": "repair_tsa", "result": _tres})
    # 启动链证据过期：只读刷新（6h 冷却），保持 boot readiness 证据新鲜。
    _boot_ev = (((project.get("components") or {}).get("evidence") or {})
                .get("docs/boot_readiness_latest.json") or {})
    if (repair_enabled and app_ok and _boot_ev
            and _boot_ev.get("fresh") is False
            and (now - float(st.get("last_boot_check") or 0)) >= 21600):
        _bcl = boot_check_launcher or _default_boot_check_launcher
        try:
            _bres = _bcl(r)
        except Exception as exc:  # noqa: BLE001
            _bres = {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:200])}
        st["last_boot_check"] = now
        st["boot_checks"] = int(st.get("boot_checks") or 0) + 1
        actions.append({"action": "refresh_boot_readiness",
                        "result": _bres, "ts": now})
        _event(r, {"ts": now, "role": ROLE,
                   "event": "refresh_boot_readiness", "result": _bres})
    # 过期/漂移的快速证据自动刷新（每项 6h 冷却，每 tick 最多一项）。
    _ev = ((project.get("components") or {}).get("evidence") or {})
    _drift = any(a.get("kind") == "app_version_drift"
                 for a in _proj_anoms)
    _refresh_ts = dict(st.get("evidence_refresh_ts") or {})
    if repair_enabled and _ev:
        for _rel in _EVIDENCE_REFRESH:
            _row = _ev.get(_rel) or {}
            _stale = _row.get("fresh") is False
            _failed = (not _stale and _row.get("ok") is False)
            _need = (_stale or _failed
                     or (_rel == "docs/app_version_latest.json" and _drift))
            if not _need:
                continue
            _cd = _EVIDENCE_COOLDOWN.get(_rel, 21600.0)
            if _failed:
                # 失败证据 30min 快速重试，不占满原冷却，利于瞬态恢复。
                _cd = min(_cd, 1800.0)
            if (now - float(_refresh_ts.get(_rel) or 0)) < _cd:
                continue
            _el = evidence_launcher or _default_evidence_launcher
            try:
                _eres = _el(r, _rel)
            except Exception as exc:  # noqa: BLE001
                _eres = {"ok": False, "error": "%s: %s" % (
                    type(exc).__name__, str(exc)[:200])}
            _refresh_ts[_rel] = now
            st["evidence_refresh_ts"] = _refresh_ts
            st["evidence_refreshes"] = int(
                st.get("evidence_refreshes") or 0) + 1
            actions.append({"action": "refresh_evidence", "rel": _rel,
                            "result": _eres, "ts": now})
            _event(r, {"ts": now, "role": ROLE,
                       "event": "refresh_evidence", "rel": _rel,
                       "result": _eres})
            break
    # 队列有 pending 但 mission_worker 不在：安全拉起一个（常驻锁防重复）。
    if (repair_enabled
            and any(a.get("kind") == "mission_worker_needed"
                    for a in _proj_anoms)
            and (now - float(st.get("last_mission_worker_start") or 0)) >= 120):
        _ml = mission_launcher or _default_mission_launcher
        try:
            _mres = _ml(r)
        except Exception as exc:  # noqa: BLE001
            _mres = {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:200])}
        st["last_mission_worker_start"] = now
        st["mission_worker_starts"] = int(st.get("mission_worker_starts") or 0) + 1
        actions.append({"action": "start_mission_worker",
                        "result": _mres, "ts": now})
        _event(r, {"ts": now, "role": ROLE,
                   "event": "start_mission_worker", "result": _mres})
    # 版本自动进入：检测到 App 新版本（文件版本 != 进程版本）时安全重启进入。
    if repair_enabled and app_ok and (
            now - float(st.get("last_version_check") or 0)
            >= VERSION_CHECK_INTERVAL_S):
        st["last_version_check"] = now
        try:
            _vi = (version_client or _default_version_info)(r)
        except Exception as exc:  # noqa: BLE001
            _vi = {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:160])}
        if not isinstance(_vi, dict):
            _vi = {}
        _latest = str(_vi.get("latest") or "")
        _cur = str(_vi.get("current") or "")
        _backend = bool(_vi.get("backend_changed"))
        _pend = dict(st.get("version_enter_pending") or {})
        if _vi.get("ok") and _pend:
            _pend_kind = str(_pend.get("kind") or "version")
            _backend_loaded = (not _backend) or _pend_kind != "backend"
            if (_cur and str(_pend.get("to")) == _cur
                    and _backend_loaded):
                st["version_enters"] = int(
                    st.get("version_enters") or 0) + 1
                st["last_version_entered_at"] = now
                st["version_enter_pending"] = {}
                st["version_deferred_to"] = ""
                _rts = dict(st.get("evidence_refresh_ts") or {})
                _rts["docs/app_version_latest.json"] = 0.0
                st["evidence_refresh_ts"] = _rts
                actions.append({"action": "auto_enter_version_ok",
                                "from": _pend.get("from"), "to": _cur,
                                "ts": now})
                _event(r, {"ts": now, "role": ROLE,
                           "event": "auto_enter_version_ok",
                           "from": _pend.get("from"), "to": _cur})
            elif (now - float(_pend.get("at") or 0) >= 600):
                st["version_enter_pending"] = {}
                _event(r, {"ts": now, "role": ROLE,
                           "event": "auto_enter_version_timeout",
                           "to": _pend.get("to"), "current": _cur})
        _need_enter = bool(
            _latest and (_latest != _cur
                         or (_backend and _latest == _cur)))
        if (_vi.get("ok") and _vi.get("available") and _need_enter
                and not st.get("version_enter_pending")):
            st["version_latest_seen"] = _latest
            if _hot:
                # 外部重启风暴期不额外加重启；外部 Stop/Start 也会载入新版本。
                if st.get("version_deferred_to") != _latest:
                    st["version_deferred_to"] = _latest
                    actions.append({"action": "auto_enter_version_deferred",
                                    "from": _cur, "to": _latest, "ts": now})
                    _event(r, {"ts": now, "role": ROLE,
                               "event": "auto_enter_version_deferred",
                               "from": _cur, "to": _latest})
            elif (now - float(st.get("last_version_enter") or 0)
                    >= VERSION_ENTER_COOLDOWN_S):
                try:
                    _vr = (restart_client or _default_app_restart)(r)
                except Exception as exc:  # noqa: BLE001
                    _vr = {"ok": False, "error": "%s: %s" % (
                        type(exc).__name__, str(exc)[:160])}
                st["last_version_enter"] = now
                st["version_enter_attempts"] = int(
                    st.get("version_enter_attempts") or 0) + 1
                actions.append({"action": "auto_enter_version",
                                "from": _cur, "to": _latest,
                                "result": _vr, "ts": now})
                _event(r, {"ts": now, "role": ROLE,
                           "event": "auto_enter_version",
                           "from": _cur, "to": _latest,
                           "result": _vr})
                _busy = bool(
                    (_vr.get("data") or {}).get("busy")
                    or int(_vr.get("status") or 0) == 409)
                if _busy:
                    # busy 时只短退避 30s，避免任务一忙就把进入新版本推迟 5min。
                    st["last_version_enter"] = (
                        now - VERSION_ENTER_COOLDOWN_S + 30.0)
                    st["version_busy_retries"] = int(
                        st.get("version_busy_retries") or 0) + 1
                    _event(r, {"ts": now, "role": ROLE,
                               "event": "auto_enter_version_busy",
                               "from": _cur, "to": _latest,
                               "active": (_vr.get("data") or {}).get("active")})
                elif _vr.get("ok"):
                    st["version_enter_pending"] = {
                        "from": _cur, "to": _latest, "at": now,
                        "kind": ("backend" if _latest == _cur
                                 else "version")}
    arch = dict(s.get("architecture") or {})
    arch_bad = [a for a in (arch.get("anomalies") or [])
                if str(a.get("kind") or "").startswith("arch_")]
    if arch_bad:
        actions.append({"action": "arch_repair_required",
                        "anomalies": arch_bad[:8], "ts": now})
        _event(r, {"ts": now, "role": ROLE,
                   "event": "arch_repair_required",
                   "anomalies": arch_bad[:8]})
    st["last_ts"] = now
    st["last_actions"] = actions[-12:]
    st["last_app_ok"] = app.get("ok")
    st["last_dsh_ok"] = dsh.get("ok")
    st["last_arch_ok"] = arch.get("ok")
    st["last_sensor_error"] = str(s.get("error") or "")[:300]
    _save_state(r, st)
    return {"role": ROLE, "online": True, "degraded": bool(st.get("degraded")),
            "heartbeat_ts": now, "lease_until": now + LEASE_S,
            "actions": actions, "state": {
                "app_down": app_down,
                "arch_ok": arch.get("ok"),
                "last_app_restart": st.get("last_app_restart", 0),
                "last_dsh_restart": st.get("last_dsh_restart", 0),
                "dsh_ok": dsh.get("ok"),
                "app_repair_enabled": repair_enabled,
                "app_attempts": st.get("app_attempts"),
                "degraded": bool(st.get("degraded")),
                "app_outages": int(st.get("app_outages") or 0),
                "last_outage_s": st.get("last_outage_s"),
                "app_down_since": st.get("app_down_since") or 0,
                "app_pid": int(st.get("app_pid") or 0),
                "app_pid_changes": int(st.get("app_pid_changes") or 0),
                "external_app_pid_changes": int(
                    st.get("external_app_pid_changes") or 0),
                "last_external_app_pid_change_ts": st.get(
                    "last_external_app_pid_change_ts"),
                "last_external_app_source": st.get(
                    "last_external_app_source"),
                "app_uptime_s": st.get("app_uptime_s"),
                "app_port_open": bool(st.get("app_port_open")),
                "app_busy_ticks": int(st.get("app_busy_ticks") or 0),
                "project_ok": st.get("project_ok"),
                "project_anomalies": st.get("project_anomalies") or [],
                "mission_worker_starts": int(st.get("mission_worker_starts") or 0),
                "local_llm_repairs": int(st.get("local_llm_repairs") or 0),
                "bge_repairs": int(st.get("bge_repairs") or 0),
                "tsa_repairs": int(st.get("tsa_repairs") or 0),
                "boot_checks": int(st.get("boot_checks") or 0),
                "autopilot_cycles": int(
                    st.get("autopilot_cycles") or 0),
                "evidence_refreshes": int(
                    st.get("evidence_refreshes") or 0),
                "headless_count": int(st.get("headless_count") or 0),
                "selenium_procs": int(st.get("selenium_procs") or 0),
                "bge_procs": int(st.get("bge_procs") or 0),
                "version_enters": int(st.get("version_enters") or 0),
                "version_busy_retries": int(
                    st.get("version_busy_retries") or 0),
                "version_latest_seen": st.get("version_latest_seen") or "",
                "app_pid_changes_1h": int(st.get("app_pid_changes_1h") or 0),
                "external_pid_changes_1h": int(
                    st.get("external_pid_changes_1h") or 0),
                "app_outages_1h": int(st.get("app_outages_1h") or 0),
                "app_flapping": bool(st.get("app_flapping")),
                "alerts_total": int(st.get("alerts_total") or 0),
                "flapping_alerts": int(st.get("flapping_alerts") or 0),
                "dsh_gui_running": bool(st.get("dsh_gui_running"))}}


def _recent_count(history, now: float, window_s: float) -> int:
    """历史时间戳中最近 window_s 内的数量（容错）。"""
    n = 0
    try:
        for t in history or []:
            try:
                age = now - float(t)
            except Exception:  # noqa: BLE001
                continue
            if 0 <= age <= window_s:
                n += 1
    except Exception:  # noqa: BLE001
        return 0
    return n


def next_interval(base: float = 15.0, result: dict = None) -> float:
    """动态节拍：正常回 base；降级/App down 5s；项目异常 10s。"""
    try:
        base = float(base or 15.0)
    except Exception:  # noqa: BLE001
        base = 15.0
    r = dict(result or {})
    st = dict(r.get("state") or {})
    if r.get("degraded") or st.get("app_down"):
        return max(3.0, min(base, 5.0))
    # flapping 期间提速：更快抓到外部重启的父进程命令行，也更快恢复。
    if st.get("app_flapping") or r.get("app_flapping"):
        return max(3.0, min(base, 5.0))
    # 只有 project_ok=False（high 异常）才提速；low（如 mission_circuit_open/
    # evidence_stale）不应该让节拍长期翻倍。
    if r.get("project_ok") is False or st.get("project_ok") is False:
        return max(5.0, min(base, 10.0))
    return max(5.0, base)


def status(root=".") -> dict:
    """总守护状态快照（App/巡检/测试共用）。"""
    r = Path(root).resolve()
    st = _load_state(r)
    now = time.time()
    hb = float(st.get("heartbeat_ts") or 0)
    age = (now - hb) if hb else None
    return {"ok": True, "role": st.get("role") or ROLE,
            "heartbeat_ts": hb, "heartbeat_age_s": age,
            "lease_until": float(st.get("lease_until") or 0),
            "online": bool(hb and age is not None and age <= LEASE_S * 2),
            "degraded": bool(st.get("degraded")),
            "app_ok": st.get("last_app_ok"),
            "app_restarts": int(st.get("app_restarts") or 0),
            "dsh_restarts": int(st.get("dsh_restarts") or 0),
            "app_attempts": int(st.get("app_attempts") or 0),
            "app_outages": int(st.get("app_outages") or 0),
            "last_outage_s": st.get("last_outage_s"),
            "app_pid": int(st.get("app_pid") or 0),
            "app_pid_changes": int(st.get("app_pid_changes") or 0),
            "external_app_pid_changes": int(
                st.get("external_app_pid_changes") or 0),
            "last_external_app_pid_change_ts": st.get(
                "last_external_app_pid_change_ts"),
            "last_external_app_source": st.get(
                "last_external_app_source"),
            "app_uptime_s": st.get("app_uptime_s"),
            "app_port_open": bool(st.get("app_port_open")),
            "app_busy_ticks": int(st.get("app_busy_ticks") or 0),
            "project_ok": st.get("project_ok"),
            "project_anomalies": st.get("project_anomalies") or [],
            "mission_worker_starts": int(st.get("mission_worker_starts") or 0),
            "local_llm_repairs": int(st.get("local_llm_repairs") or 0),
            "bge_repairs": int(st.get("bge_repairs") or 0),
            "tsa_repairs": int(st.get("tsa_repairs") or 0),
            "boot_checks": int(st.get("boot_checks") or 0),
            "autopilot_cycles": int(
                st.get("autopilot_cycles") or 0),
            "evidence_refreshes": int(st.get("evidence_refreshes") or 0),
            "headless_count": int(st.get("headless_count") or 0),
            "selenium_procs": int(st.get("selenium_procs") or 0),
            "bge_procs": int(st.get("bge_procs") or 0),
            "version_enters": int(st.get("version_enters") or 0),
            "version_busy_retries": int(
                st.get("version_busy_retries") or 0),
            "version_latest_seen": st.get("version_latest_seen") or "",
            "app_pid_changes_1h": int(st.get("app_pid_changes_1h") or 0),
            "external_pid_changes_1h": int(
                st.get("external_pid_changes_1h") or 0),
            "app_outages_1h": int(st.get("app_outages_1h") or 0),
            "app_flapping": bool(st.get("app_flapping")),
            "alerts_total": int(st.get("alerts_total") or 0),
            "flapping_alerts": int(st.get("flapping_alerts") or 0),
            "dsh_gui_running": bool(st.get("dsh_gui_running")),
            "last_actions": st.get("last_actions") or [],
            "last_error": st.get("last_app_error") or ""}
