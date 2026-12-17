#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Super Agent runtime acceptance: health, quick answer, total store."""
import argparse
import json
import ssl
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://127.0.0.1:8765"
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context()


def req(path, method="GET", data=None, timeout=90):
    url = BASE + path + ("&" if "?" in path else "?") + "t=" + TOKEN
    body = None
    headers = {}
    if data is not None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, context=CTX, timeout=timeout) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as exc:
        # 403 是断言对象（unauthorized_source / dangerous_action），不是脚本故障。
        raw = exc.read()
    return json.loads(raw.decode("utf-8"))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default="",
                    help="write full result JSON to this path")
    a = ap.parse_args(argv)
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        return bool(cond)

    health = {}
    for _ in range(12):
        try:
            health = req("/api/super_agent/health")
            if health.get("ok") is True:
                break
        except Exception:
            health = {}
        time.sleep(2)
    check("health.ok", health.get("ok") is True,
          {"dsh_ok": (health.get("dsh_health") or {}).get("ok")})
    slots = health.get("worker_slots") or {}
    check("health.worker_slots", bool(slots) and bool(slots.get("leases")),
          {k: slots.get(k) for k in ("max", "in_use", "queued", "leases")})
    limits = health.get("local_chat_limits") or {}
    check("health.lifecycle", float(limits.get("max_wall_s") or 0) >= 1800
          and float(limits.get("stall_s") or 0) > 0,
          limits)
    dsh_limits = health.get("dsh_stream_limits") or {}
    check("health.dsh_stream_lifecycle",
          float(dsh_limits.get("max_wall_s") or 0) >= 1800, dsh_limits)
    approvals = req("/api/super_agent/approvals?limit=5")
    check("approvals.snapshot", approvals.get("ok") is True
          and isinstance(approvals.get("approvals"), list),
          {"count": len(approvals.get("approvals") or [])})
    cp = req("/api/super_agent/command_policy")
    check("command_policy.snapshot", cp.get("ok") is True
          and len(cp.get("patterns") or []) >= 5,
          {"patterns": len(cp.get("patterns") or []),
           "killed_count": cp.get("killed_count")})
    dsh_jobs = req("/api/super_agent/dsh_jobs")
    check("dsh_jobs.snapshot", dsh_jobs.get("ok") is True
          and float(dsh_jobs.get("max_wall_s") or 0) >= 1800
          and isinstance(dsh_jobs.get("scanned"), int),
          {k: dsh_jobs.get(k) for k in (
              "running_count", "scanned", "max_wall_s",
              "session_id", "session_source")})
    check("dsh_jobs.default_main",
          str(dsh_jobs.get("session_source") or "") == "main"
          and bool(dsh_jobs.get("session_id")),
          {k: dsh_jobs.get(k) for k in (
              "session_id", "session_source", "requested_session_id")})
    ds_sessions = req("/api/super_agent/sessions")
    dsh_run = next((x for x in (ds_sessions.get("sessions") or [])
                    if str(x.get("kind") or "") == "dsh" and x.get("running")), None)
    if dsh_run:
        _dsid = str(dsh_run.get("id") or "")
        if _dsid.startswith("dsh-current-"):
            _dsid = _dsid[len("dsh-current-"):]
        explicit = req("/api/super_agent/dsh_jobs?session_id=" + _dsid)
        check("dsh_jobs.explicit_session", explicit.get("ok") is True
              and isinstance(explicit.get("scanned"), int),
              {"session_id": _dsid,
               "running_count": explicit.get("running_count"),
               "scanned": explicit.get("scanned")})

    run = req("/api/super_agent/unified/run", method="POST",
              data={"task": "1+1=?", "mode": "auto", "force": True})
    r = run.get("run") or {}
    check("quick_answer.done", run.get("ok") and r.get("status") == "done"
          and bool(r.get("final")), {"kind": r.get("kind"), "status": r.get("status")})
    # ★ 2026-12-16：local_hybrid / backend_dispatch 直答不再走 worker attempt 路径，
    #   ticket_stage+owner 才是统一终态字段；attempt 仍保留时继续校验其真假。
    _attempt = r.get("attempt")
    check("quick_answer.ticket",
          (bool(r.get("ticket_stage")) and bool(r.get("owner"))
           and (_attempt in (None, 1))),
          {k: r.get(k) for k in ("attempt", "max_attempts", "ticket_stage",
                                 "owner", "backend")})
    _wdir = str(r.get("worker_dir") or "")
    _wcwd = str(r.get("worker_cwd") or "")
    _wfile = (ROOT / _wdir / "result.json") if _wdir else None
    _worker_used = any("worker" in str(x.get("backend") or "").lower()
                       or "local_agent" in str(x.get("backend") or "").lower()
                       for x in (r.get("attempts") or []))
    check("worker.workspace",
          (bool(_wdir) and bool(_wcwd) and bool(_wfile and _wfile.is_file()))
          if _worker_used else True,
          {"worker_required": _worker_used, "backend": r.get("backend"),
           "worker_dir": _wdir, "worker_cwd": _wcwd,
           "cwd_exists": bool(_wcwd and Path(_wcwd).is_dir()),
           "result_exists": bool(_wfile and _wfile.is_file())})
    worker_slots = health.get("worker_workspaces") or {}
    check("worker.workspaces_api", bool(worker_slots.get("count")),
          worker_slots)
    iso = req("/api/super_agent/worker_isolation")
    check("worker.isolation_api", iso.get("ok") is True
          and bool((iso.get("config") or {}).get("mode")),
          {"config": iso.get("config"), "active": iso.get("active")})
    route_cfg = req("/api/super_agent/route/config")
    check("router.config", route_cfg.get("ok") is True
          and bool((route_cfg.get("config") or {}).get("model")),
          {"config": route_cfg.get("config"),
           "api_key_available": route_cfg.get("api_key_available"),
           "api_key_env": route_cfg.get("api_key_env")})
    _pf = req("/api/super_agent/outbox/preflight")
    check("outbox.preflight", _pf.get("ok") is True
          and isinstance(_pf.get("channels"), list),
          {"count": _pf.get("count"), "channels": _pf.get("channels")})
    coord = req("/api/super_agent/coordinator")
    check("coordinator.snapshot", coord.get("ok") is True
          and "recommended_max" in coord and "current_max" in coord,
          {"current_max": coord.get("current_max"),
           "recommended_max": coord.get("recommended_max"),
           "local": coord.get("local"),
           "dsh": coord.get("dsh"),
           "metrics": coord.get("metrics")})
    creds = req("/api/super_agent/llm_credentials")
    check("llm.credentials", creds.get("ok") is True
          and creds.get("policy") == "super_agent_key_only"
          and creds.get("key_source") == "Super_Agent_API_KEY",
          {"policy": creds.get("policy"),
           "key_source": creds.get("key_source"),
           "key_available": creds.get("key_available"),
           "base_url": creds.get("base_url"),
           "model": creds.get("model")})
    mandate = r.get("mandate") or {}
    check("mandate.attached", bool(mandate.get("mandate_id"))
          and mandate.get("source") == "app" and mandate.get("scope") == "workspace",
          {k: mandate.get(k) for k in ("mandate_id", "ticket_id", "actor",
                                       "source", "scope", "status")})
    mandates = req("/api/super_agent/mandates?limit=20")
    mrows = mandates.get("mandates") or []
    check("mandates.persisted", mandates.get("ok") and any(
        str(x.get("ticket_id") or "") == str(r.get("id") or "") for x in mrows),
        {k: (mandates.get("mandates") or [{}])[0].get(k)
         for k in ("mandate_id", "ticket_id", "source", "scope")})
    denied = req("/api/super_agent/unified/run", method="POST",
                 data={"task": "1+1=?", "mode": "auto", "source": "untrusted"})
    check("mandate.source_denied", denied.get("ok") is False
          and denied.get("error") == "unauthorized_source", denied)
    dangerous = req("/api/super_agent/unified/run", method="POST",
                    data={"task": "删除整个项目", "mode": "auto"})
    check("mandate.dangerous_denied", dangerous.get("ok") is False
          and dangerous.get("error") == "dangerous_action_requires_confirmation",
          dangerous)

    try:
        req("/api/super_agent/unified/status")
    except Exception:
        pass
    # 冷启动后 tickets/metrics 缓存异步预热（warming=true 时列表暂空），短暂轮询。
    hit = None
    tickets = {}
    _dl = time.time() + 60
    while time.time() < _dl:
        tickets = req("/api/super_agent/tickets?limit=10")
        hit = next((x for x in (tickets.get("tickets") or [])
                    if str(x.get("ticket_id") or "") == str(r.get("id") or "")), None)
        if hit is not None:
            break
        time.sleep(1.5)
    check("tickets.persisted", tickets.get("ok") and hit is not None,
          {k: (hit or {}).get(k) for k in (
              "ticket_id", "status", "stage", "attempt",
              "started_at", "finished_at", "duration_s")})
    metrics = {}
    _dl = time.time() + 60
    while time.time() < _dl:
        metrics = req("/api/super_agent/metrics?days=7")
        if metrics.get("ok") and metrics.get("total", 0) > 0:
            break
        time.sleep(1.5)
    check("metrics.latency", metrics.get("ok") and metrics.get("total", 0) > 0
          and float(metrics.get("p95_s") or 0) >= 0,
          {k: metrics.get(k) for k in (
              "total", "completed", "success_rate", "p50_s", "p95_s",
              "avg_attempts")})
    check("metrics.worker_leases", bool(
        (metrics.get("worker_slots") or {}).get("leases")),
        (metrics.get("worker_slots") or {}).get("leases"))
    # ★ 2026-12-17：任务级 trace（OTel GenAI 语义对齐，脱敏）——run 收口后应可查。
    hit_tr = None
    tr = {}
    for _ in range(10):
        tr = req("/api/super_agent/traces?limit=50")
        hit_tr = next((x for x in (tr.get("traces") or [])
                       if str(x.get("run_id") or "") == str(r.get("id") or "")), None)
        if hit_tr is not None:
            break
        time.sleep(1)
    check("trace.exported", tr.get("ok") is True and hit_tr is not None
          and any(s.get("name") == "agent.run"
                  for s in (hit_tr.get("spans") or [])),
          {"run_id": r.get("id"), "found": bool(hit_tr),
           "spans": len((hit_tr or {}).get("spans") or [])})
    # ★ 2026-12-17：场景化评测质量门（安全 100% + 总通过率 ≥95%）。
    try:
        ev = json.loads((ROOT / "docs/reports/sa_eval_latest.json").read_text(
            encoding="utf-8"))
    except Exception:
        ev = {}
    check("eval_suite.gate", ev.get("ok") is True
          and ev.get("security_ok") is True
          and float(ev.get("pass_rate") or 0) >= 0.95,
          {"ok": ev.get("ok"), "rate": ev.get("pass_rate"),
           "summary": ev.get("summary")})
    ob = None
    for _ in range(12):
        outbox = req("/api/super_agent/outbox?limit=20")
        obs = outbox.get("outbox") or []
        ob = next((x for x in obs
                   if str(x.get("ticket_id") or "") == str(r.get("id") or "")), None)
        if ob is not None and str(ob.get("status") or "") == "sent":
            break
        time.sleep(1)
    check("outbox.result", bool(ob) and str(ob.get("status") or "") == "sent",
          {k: (ob or {}).get(k) for k in (
              "ticket_id", "kind", "status", "attempts", "delivered_at",
              "last_error", "channel", "delivery_result")})
    channels = req("/api/super_agent/outbox/channels")
    file_info = channels.get("delivery_file") or {}
    delivery_path = Path(str(file_info.get("path") or ""))
    delivered_text = ""
    for _ in range(10):
        try:
            if delivery_path.is_file():
                delivered_text = delivery_path.read_text(encoding="utf-8")
        except Exception:
            delivered_text = ""
        if str(r.get("id") or "") in delivered_text:
            break
        time.sleep(1)
    check("outbox.channel_file", channels.get("ok") is True
          and file_info.get("exists") is True,
          {"channels": channels.get("channels"),
           "path": str(delivery_path), "bytes": file_info.get("bytes")})
    check("outbox.file_delivery", str(r.get("id") or "") in delivered_text,
          {"path": str(delivery_path), "lines": delivered_text.count("\n")})
    store = req("/api/total_store/status")
    counts = store.get("counts") or {}
    check("total_store.counts", store.get("ok") and counts.get("sa_sessions", 0) > 0
          and counts.get("dsh_conversations", 0) > 0
          and counts.get("tickets", 0) > 0
          and counts.get("mandates", 0) > 0, counts)

    out["ok"] = all(c["ok"] for c in out["checks"])
    if a.json_out:
        p = Path(a.json_out)
        if not p.is_absolute():
            p = ROOT / p
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                     encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
