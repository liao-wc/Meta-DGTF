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
            req = urllib.request.Request(url)
            import ssl as _ssl
            _ctx = _ssl._create_unverified_context()
            with urllib.request.urlopen(req, timeout=2.0,
                                        context=_ctx) as resp:
                out["app"] = {"ok": 200 <= resp.status < 500,
                              "status": resp.status}
        except urllib.error.HTTPError as exc:
            # Auth/route errors still mean the HTTP service is alive.
            if exc.code in (401, 403, 404):
                out["app"] = {"ok": True, "status": exc.code,
                              "note": "http_alive"}
            else:
                out["app"] = {"ok": False, "status": exc.code,
                              "error": str(exc)[:160]}
                out["anomalies"].append({"kind": "app_down",
                                         "severity": "info",
                                         "detail": out["app"]["error"]})
        except Exception as exc:
            out["app"] = {"ok": False, "error": "%s: %s"
                          % (type(exc).__name__, str(exc)[:160])}
            out["anomalies"].append({"kind": "app_down", "severity": "info",
                                     "detail": out["app"]["error"]})
    else:
        out["app"] = {"ok": None}
    out["anomalies"] = out["anomalies"][:50]
    return out


def summary(sensors: dict) -> str:
    return (f"git={sensors.get('git', {}).get('branch', '')}"
            f" dirty={bool(sensors.get('git', {}).get('dirty'))}"
            f" anomalies={len(sensors.get('anomalies') or [])}")
