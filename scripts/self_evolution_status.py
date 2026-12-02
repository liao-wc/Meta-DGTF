# -*- coding: utf-8 -*-
"""受控递归自进化观测器：聚合 health/guard/pending/证据/余额，输出机器可读 gaps。

只读，不改源码、不重启、不执行修复；供每轮自进化选择最小缺口。
Usage:
  python scripts/self_evolution_status.py
  python scripts/self_evolution_status.py --out docs/reports/self_evolution_status_latest.json
"""
from __future__ import annotations
import argparse
import json
import ssl
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
B = "https://127.0.0.1:8765"
EVID = {
    "acceptance": ROOT / "docs" / "acceptance_latest.json",
    "app_selftest": ROOT / "docs" / "app_selftest_latest.json",
    "fast_gate": ROOT / "docs" / "fast_gate_latest.json",
    "ui_all_views": ROOT / "docs" / "ui_all_views_latest.json",
}
STALE_S = 6 * 3600


def _token() -> str:
    return (ROOT / "dgtf_memory" / ".access_token").read_text(
        encoding="utf-8").strip()


def _get(path: str):
    ctx = ssl._create_unverified_context()
    sep = "&" if "?" in path else "?"
    url = B + path + sep + "t=" + urllib.request.quote(_token())
    with urllib.request.urlopen(url, context=ctx, timeout=40) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return {}


def evidence_ages(now: float) -> dict:
    out = {}
    for name, path in EVID.items():
        try:
            out[name] = {
                "file": str(path.relative_to(ROOT)),
                "exists": path.is_file(),
                "age_h": round((now - path.stat().st_mtime) / 3600.0, 2)
                if path.is_file() else None,
            }
        except OSError:
            out[name] = {"file": str(path), "exists": False, "age_h": None}
    return out


def build_gaps(snapshot: dict) -> list:
    gaps = []
    h = snapshot.get("health") or {}
    warnings = h.get("warnings") or []
    if warnings:
        gaps.append({"severity": "high", "kind": "health_warnings",
                     "detail": warnings})
    bal = (h.get("balance_guard") or {}).get("amount_cny")
    if bal is not None and float(bal) < 1.0:
        gaps.append({"severity": "high", "kind": "balance_below_stop",
                     "detail": bal})
    auto = snapshot.get("autonomy") or {}
    pending = int(auto.get("pending_proposals") or 0)
    if pending:
        gaps.append({"severity": "high", "kind": "pending_proposals",
                     "detail": auto.get("pending_titles") or []})
    guard = snapshot.get("guard") or {}
    for a in guard.get("project_anomalies") or []:
        sev = "low" if str(a) == "evidence_stale" else "medium"
        gaps.append({"severity": sev, "kind": "guard_" + str(a)})
    ev = snapshot.get("evidence") or {}
    if not (ev.get("acceptance") or {}).get("exists"):
        gaps.append({"severity": "high", "kind": "acceptance_missing"})
    elif float((ev.get("acceptance") or {}).get("age_h") or 0) > STALE_S / 3600:
        gaps.append({"severity": "medium", "kind": "acceptance_stale"})
    for name in ("ui_all_views", "app_selftest", "fast_gate"):
        age = float((ev.get(name) or {}).get("age_h") or 0)
        if (ev.get(name) or {}).get("exists") and age > STALE_S / 3600:
            gaps.append({"severity": "low", "kind": name + "_stale",
                         "detail": round(age, 2)})
    for g in (auto.get("human_gates") or []):
        gaps.append({"severity": "info", "kind": "human_gate",
                     "detail": g, "external": True})
    for g in (auto.get("external_gates") or []):
        gaps.append({"severity": "info", "kind": "external_gate",
                     "detail": g, "external": True})
    return gaps


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    now = time.time()
    try:
        health = _get("/api/health?full=1")
    except Exception as exc:  # noqa: BLE001
        health = {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
    try:
        autonomy = _get("/api/sa/autonomy/status")
    except Exception as exc:  # noqa: BLE001
        autonomy = {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
    try:
        links = _get("/api/sa/links/coverage")
    except Exception:  # noqa: BLE001
        links = {}
    guard_path = ROOT / "dgtf_memory" / "autonomy" / "guard.json"
    guard = _json(guard_path)
    snap = {
        "schema": "dgtf.self_evolution.status.v1",
        "ts": now,
        "iso": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "health": health,
        "autonomy": autonomy,
        "links": (links.get("summary") if isinstance(links, dict) else {}),
        "guard": {"project_ok": guard.get("project_ok"),
                  "project_anomalies": guard.get("project_anomalies") or []},
        "evidence": evidence_ages(now),
    }
    # 修复目标选择：高严重度优先，其次 medium/low；external/info 不自动修。
    gaps = build_gaps(snap)
    snap["gaps"] = gaps
    snap["fixable_gaps"] = [g for g in gaps if not g.get("external")]
    snap["ok"] = not any(g["severity"] in ("high", "medium")
                         for g in snap["fixable_gaps"])
    if a.out:
        p = Path(a.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(snap, ensure_ascii=False, indent=1),
                     encoding="utf-8")
        print(json.dumps({"ok": snap["ok"], "out": str(p),
                          "fixable": len(snap["fixable_gaps"]),
                          "gaps": [g["kind"] for g in gaps]},
                         ensure_ascii=False))
    else:
        print(json.dumps(snap, ensure_ascii=False, indent=1)[:8000])
    return 0 if snap["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
