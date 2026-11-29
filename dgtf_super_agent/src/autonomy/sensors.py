# -*- coding: utf-8 -*-
"""Environment sensors: the autonomy loop's view of the project and process."""
from __future__ import annotations

import json
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path


def _git(root: Path, *args) -> str:
    try:
        r = subprocess.run(["git"] + list(args), cwd=str(root),
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=20)
        return (r.stdout or "").strip()
    except Exception:
        return ""








def _dsh_guard_health(p: Path) -> dict:
    """DSH 自己的守护巡检（[DSH守护自动巡检]）状态。

    DSH 既是被守护的执行端，也是巡检执行者；外层 autonomy 需要知道它
    是否 enabled、线程/派发是否停滞、上一轮回执是否失败。
    """
    import time as _t
    rec = {}
    receipt = {}
    try:
        rec = json.loads((p / "dgtf_memory" / "dsh_guard.json").read_text(
            encoding="utf-8", errors="replace"))
    except Exception:
        rec = {}
    try:
        receipt = json.loads((p / "dgtf_memory" / "guard_receipt.json").read_text(
            encoding="utf-8", errors="replace"))
    except Exception:
        receipt = {}
    now = _t.time()
    enabled = bool(rec.get("enabled"))
    try:
        interval = max(60, int(rec.get("interval") or 600))
    except Exception:
        interval = 600
    last_tick = float(rec.get("last_tick") or 0)
    age = (now - last_tick) if last_tick else None
    pending = str(rec.get("pending_dispatch") or "")
    last_error = str(rec.get("last_error") or "")
    try:
        next_due = float(rec.get("next_due_at") or 0)
    except Exception:  # noqa: BLE001
        next_due = 0.0
    stalled = bool(enabled and age is not None
                   and age > max(2 * interval, 900))
    # ★ 2026-11-19：last_error 可能是上一轮“回执超时”的历史记录；
    #   当 pending 为空、下一轮还没到期、巡检 tick 新鲜时，不能继续当 high 异常，
    #   否则会把已经在等待下一轮的巡检判定为“当前失败”（策略还会反复建修复目标）。
    waiting = bool(enabled and not pending and age is not None
                   and age <= max(2 * interval, 900)
                   and (next_due > now
                        or (next_due <= 0 and interval > 0)))
    error_active = bool(last_error and not waiting)
    return {"enabled": enabled, "interval": interval,
            "last_tick": last_tick, "age_s": (round(age, 1) if age is not None else None),
            "last_dispatch_at": float(rec.get("last_dispatch_at") or 0),
            "next_due_at": rec.get("next_due_at"),
            "checks": int(rec.get("checks") or 0),
            "last_result": str(rec.get("last_result") or "")[:300],
            "last_error": last_error[:300],
            "error_active": error_active,
            "last_error_historical": bool(last_error and not error_active),
            "pending_dispatch": pending,
            "completion_status": str(rec.get("completion_status")
                                     or receipt.get("status") or ""),
            "completion_report": str(rec.get("completion_report")
                                     or receipt.get("report") or "")[:300],
            "receipt_agent": str(receipt.get("agent") or ""),
            "stalled": stalled,
            "ok": bool(enabled and not stalled and not error_active)}


def _dsh_gui_running() -> bool:
    """DSH GUI（DeepSeek Harness.exe）是否在运行；任务忙时 RPC 会失败。"""
    try:
        r = subprocess.run(["tasklist", "/FO", "CSV", "/NH"],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=15,
                           creationflags=getattr(subprocess,
                                                "CREATE_NO_WINDOW", 0))
        return "DeepSeek Harness.exe" in (r.stdout or "")
    except Exception:  # noqa: BLE001
        return False


def _classify_dsh(d: dict, gui_running: bool) -> dict:
    """GUI 在运行但 App 的 DSH RPC 返回 not_dsh/unreachable → busy，而非 down。

    总守护无法重启用户正在用的 DSH GUI；把“忙”误报成 high 会反复生成
    “恢复 DSH 执行端”目标，也没有可执行动作。
    """
    out = dict(d or {})
    state = str(out.get("state") or "")
    ok = bool(out.get("ok"))
    out["gui_running"] = (None if gui_running is None
                          else bool(gui_running))
    if not ok and gui_running:
        out["app_state"] = state
        out["state"] = "busy"
        out["busy"] = True
        out["ok"] = True
    else:
        out["busy"] = False
    return out


_DSH_HEALTH_CHECKS = {"dsh_web", "dsh_headless"}


def _classify_app_checks(failed, gui_running: bool):
    """App health 中只有 DSH 相关检查失败且 GUI 在运行 → busy，不算真失败。"""
    failed = list(failed or [])
    if failed and gui_running and set(failed) <= _DSH_HEALTH_CHECKS:
        return [], failed, True
    return failed, [], False


def _dsh_health(p: Path) -> dict:
    """App 内的 DSH 健康快照；DSH 是默认大脑的可选执行端，必须被守护。"""
    try:
        tok = (p / "dgtf_memory" / ".access_token").read_text(
            encoding="utf-8").strip()
    except Exception:
        tok = ""
    base = "https://127.0.0.1:8765/api/dsh/health?deep=0"
    if tok:
        base += "&t=" + tok
    try:
        import ssl as _ssl
        req = urllib.request.Request(base)
        with urllib.request.urlopen(req, timeout=3.0,
                                    context=_ssl._create_unverified_context()) as resp:
            d = json.loads(resp.read(200000).decode("utf-8", "replace"))
        state = str(d.get("state") or "")
        ok = bool(d.get("ok")) or state == "busy"
        _gui = None if ok else _dsh_gui_running()
        return _classify_dsh({"ok": ok, "state": state,
                "base": str(d.get("base") or ""),
                "age_s": d.get("age_s"),
                "consecutive_fail": int(d.get("consecutive_fail") or 0),
                "last_error": d.get("last_error") or {},
                "autostart": d.get("autostart") or {},
                "rpc": d.get("rpc") or {}}, _gui)
    except Exception as exc:
        return {"ok": False, "state": "unreachable",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}


def _arch_health(p: Path, keep: int = 12) -> dict:
    """11 层运行健康：最近 super_agent_runs 的层/审计/发布/验收。"""
    runs_dir = p / "dgtf_memory" / "super_agent_runs"
    files = []
    try:
        files = sorted(runs_dir.glob("*/run.json"),
                       key=lambda f: f.stat().st_mtime, reverse=True)[:keep]
    except Exception:
        files = []
    rows = []
    anomalies = []
    for f in files:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        layers = d.get("layers") or []
        bad_layers = [str(x.get("layer")) for x in layers
                      if isinstance(x, dict)
                      and str(x.get("status")) == "error"]
        audit = d.get("audit") or {}
        pub = d.get("publication") or {}
        acc = d.get("acceptance") or {}
        row = {"run_id": str(d.get("run_id") or f.parent.name),
               "status": str(d.get("status") or ""),
               "audit": str(audit.get("status") or ""),
               "published": bool(pub.get("published")),
               "acceptance": str(acc.get("status") or ""),
               "bad_layers": bad_layers,
               "layers": len(layers)}
        rows.append(row)
    if rows:
        newest = rows[0]
        if newest.get("status") == "fail":
            anomalies.append({"kind": "arch_run_failed", "severity": "high",
                              "detail": "最新 11 层 run 失败：" + newest["run_id"]})
        if newest.get("audit") == "fail":
            anomalies.append({"kind": "arch_audit_failed", "severity": "high",
                              "detail": "最新 11 层审计失败：" + newest["run_id"]})
        if not newest.get("published"):
            anomalies.append({"kind": "arch_publish_blocked", "severity": "high",
                              "detail": "最新 11 层产物未发布：" + newest["run_id"]})
        if newest.get("acceptance") in ("fail", "blocked"):
            anomalies.append({"kind": "arch_acceptance_failed", "severity": "high",
                              "detail": "最新 11 层验收失败：" + newest["run_id"]})
        if newest.get("bad_layers"):
            anomalies.append({"kind": "arch_layer_error", "severity": "high",
                              "detail": "最新 run 层错误：" + ",".join(newest["bad_layers"]),
                              "run_id": newest["run_id"]})
    ok_n = sum(1 for r in rows if r.get("status") in ("pass", "warn", "degraded"))
    return {"ok": (not anomalies) if rows else None,
            "runs_n": len(rows), "ok_n": ok_n,
            "latest": rows[0] if rows else {},
            "recent": rows[:5], "anomalies": anomalies,
            "source": str(runs_dir)}


def _local_chain_degraded(health: dict) -> bool:
    """legacy local_chain 为 false 时是否算真实异常（by_design 抑制）。"""
    h = health if isinstance(health, dict) else {}
    lca = h.get("local_chain")
    lca = lca if isinstance(lca, dict) else {}
    la = h.get("local_autonomy")
    la = la if isinstance(la, dict) else {}
    return bool(lca.get("ok") is False
                and not (lca.get("by_design") or la.get("by_design")))


def collect(root=".", check_app: bool = True) -> dict:
    p = Path(root).resolve()
    out = {"schema": "meta_dgtf.autonomy.sensors.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "root": str(p), "anomalies": []}
    out["git"] = {"branch": _git(p, "rev-parse", "--abbrev-ref", "HEAD"),
                  "head": _git(p, "rev-parse", "--short", "HEAD"),
                  "dirty": _git(p, "status", "--porcelain")}
    if out["git"]["dirty"]:
        out["anomalies"].append({
            "kind": "git_dirty", "severity": "info",
            "detail": "工作区有未提交变更",
            "files": out["git"]["dirty"].splitlines()[:30]})
    for name, rel in (("acceptance", "docs/acceptance_latest.json"),
                      ("app_selftest", "docs/app_selftest_latest.json"),
                      ("fast_gate", "docs/fast_gate_latest.json")):
        try:
            data = json.loads((p / rel).read_text(encoding="utf-8"))
            ok = data.get("ok")
            if ok is None:
                ok = data.get("pass") is not None and int(data.get("fail") or 0) == 0
            out[name] = {"ok": bool(ok), "path": rel,
                         "summary": str(data.get("summary") or "")[:300]}
            if data.get("ok") is False or int(data.get("fail") or 0) > 0:
                out["anomalies"].append({"kind": name + "_failed",
                                         "severity": "high",
                                         "detail": str(data.get("summary") or "")[:300]})
        except Exception:
            out[name] = {"ok": None, "path": rel}
    try:
        man = json.loads((p / "capabilities" / "manifest.json").read_text(encoding="utf-8"))
        out["dependencies"] = {"all_ok": bool(man.get("all_ok")),
                               "target": man.get("target") or "",
                               "imports": man.get("imports") or {}}
        if not man.get("all_ok"):
            out["anomalies"].append({"kind": "dependencies_missing",
                                     "severity": "high",
                                     "detail": "capabilities/manifest.json all_ok=false"})
    except Exception:
        out["dependencies"] = {"all_ok": None}
    try:
        out["architecture"] = _arch_health(p)
        out["anomalies"].extend(out["architecture"].get("anomalies") or [])
    except Exception as exc:
        out["architecture"] = {"ok": None,
                               "error": "%s: %s" % (type(exc).__name__,
                                                    str(exc)[:160])}
    try:
        out["dsh_guard"] = _dsh_guard_health(p)
        if out["dsh_guard"].get("stalled"):
            out["anomalies"].append({
                "kind": "dsh_guard_stalled", "severity": "high",
                "detail": "DSH 守护巡检停滞 %ss" % out["dsh_guard"].get("age_s")})
        if out["dsh_guard"].get("error_active"):
            out["anomalies"].append({
                "kind": "dsh_guard_failed", "severity": "high",
                "detail": out["dsh_guard"]["last_error"][:200]})
        if out["dsh_guard"].get("enabled"):
            out["dsh_guard"]["status"] = "patrol"
    except Exception as exc:
        out["dsh_guard"] = {"ok": None, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:160])}
    if check_app:
        try:
            tok = ""
            try:
                tok = (p / "dgtf_memory" / ".access_token").read_text(
                    encoding="utf-8").strip()
            except Exception:
                tok = ""
            url = "https://127.0.0.1:8765/api/health"
            if tok:
                url += "?t=" + tok
            _t0 = time.time()
            req = urllib.request.Request(url)
            import ssl as _ssl
            _ctx = _ssl._create_unverified_context()
            with urllib.request.urlopen(req, timeout=8.0,
                                        context=_ctx) as resp:
                body = resp.read(200000)
                try:
                    health = json.loads(body.decode("utf-8", "replace"))
                except Exception:
                    health = {}
                # ★ 健康字段是 local_autonomy；旧代码读 local_chain 恒为空。
                _lca = (health.get("local_chain")
                        or health.get("local_autonomy") or {})
                _lca = _lca if isinstance(_lca, dict) else {}
                _la0 = health.get("local_autonomy")
                _la0 = _la0 if isinstance(_la0, dict) else {}
                _checks = health.get("checks")
                _failed_raw = ([k for k, v in _checks.items()
                                if v is False][:10]
                               if isinstance(_checks, dict) else [])
                _busy_checks = []
                _app_busy = False
                if (_failed_raw
                        and set(_failed_raw) <= _DSH_HEALTH_CHECKS):
                    _failed, _busy_checks, _app_busy = _classify_app_checks(
                        _failed_raw, _dsh_gui_running())
                else:
                    _failed = _failed_raw
                _warns = health.get("warnings")
                _lat = round((time.time() - _t0) * 1000, 1)
                out["app"] = {"ok": 200 <= resp.status < 500,
                              "status": resp.status,
                              "latency_ms": _lat,
                              "version": str(((health.get("app") or {})
                                              .get("version")) or ""),
                              "engine": str(((health.get("engine") or {})
                                             .get("version")) or ""),
                              "health_ok": (health.get("ok")
                                            if "ok" in health else None),
                              "health_busy": _app_busy,
                              "local_chain_ok": _lca.get("ok"),
                              "local_autonomy_by_design": bool(
                                  _la0.get("by_design")),
                              "hybrid_ready": bool(
                                  ((_la0.get("hybrid") or {}).get(
                                      "hybrid_ready"))),
                              "failed_checks": _failed,
                              "busy_checks": _busy_checks,
                              "warnings": (len(_warns)
                                           if isinstance(_warns, list) else 0),
                              "stale": bool(health.get("stale"))}
                if health.get("ok") is False and not _app_busy:
                    out["anomalies"].append({
                        "kind": "app_health_degraded", "severity": "med"})
                if _failed:
                    out["anomalies"].append({
                        "kind": "app_health_check_failed", "severity": "med",
                        "detail": ",".join(_failed)[:200]})
                if _local_chain_degraded(health):
                    out["anomalies"].append({
                        "kind": "local_chain_degraded", "severity": "med"})
                if health.get("stale"):
                    out["anomalies"].append({
                        "kind": "app_health_stale", "severity": "low"})
                if _lat > 3000:
                    out["anomalies"].append({
                        "kind": "app_slow", "severity": "med",
                        "detail": "health_latency_ms=%s" % _lat})
        except urllib.error.HTTPError as exc:
            # Auth/route errors still mean the HTTP service is alive.
            if exc.code in (401, 403, 404):
                out["app"] = {"ok": True, "status": exc.code,
                              "note": "http_alive"}
            else:
                out["app"] = {"ok": False, "status": exc.code,
                              "error": str(exc)[:160]}
                out["anomalies"].append({"kind": "app_down",
                                         "severity": "high",
                                         "detail": out["app"]["error"]})
        except Exception as exc:
            out["app"] = {"ok": False, "error": "%s: %s"
                          % (type(exc).__name__, str(exc)[:160])}
            out["anomalies"].append({"kind": "app_down", "severity": "high",
                                     "detail": out["app"]["error"]})
    else:
        out["app"] = {"ok": None}
    if check_app and (out.get("app") or {}).get("ok") is not False:
        out["dsh"] = _dsh_health(p)
        out["dsh"]["guard"] = out.get("dsh_guard") or {}
        if not out["dsh"].get("ok"):
            out["anomalies"].append({
                "kind": "dsh_down", "severity": "high",
                "detail": "DSH state=" + str(out["dsh"].get("state") or "")})
    else:
        out["dsh"] = {"ok": None, "state": "app_down"}
    # 项目全域健康（本地服务/worker/mission/证据/磁盘），60s 缓存；
    # App/DSH/11 层不重复探测，直接复用上面的结果。
    if check_app:
        try:
            from .project_health import snapshot as _project_snapshot
            out["project"] = _project_snapshot(p, sensors=out)
        except Exception as _pe:  # noqa: BLE001
            out["project"] = {"ok": None, "error": "%s: %s" % (
                type(_pe).__name__, str(_pe)[:200])}
    out["anomalies"] = out["anomalies"][:50]
    return out


def summary(sensors: dict) -> str:
    return (f"git={sensors.get('git', {}).get('branch', '')}"
            f" dirty={bool(sensors.get('git', {}).get('dirty'))}"
            f" anomalies={len(sensors.get('anomalies') or [])}")
