# -*- coding: utf-8 -*-
"""Aggregate real-run evidence into a scenario matrix (no new API calls)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

SAMPLES = [
    ("real_evidence_search", "docs/reports/native_live_evidence_r12.json",
     "native_live"),
    ("real_takeover_recursion", "docs/reports/app_native_takeover_r16.json",
     "native_live"),
    ("real_ambiguous_native_review",
     "docs/reports/app_native_takeover_native_review_r17.json", "native_live"),
    ("real_auto_canary", "docs/reports/app_native_auto_r18.json", "native_live"),
    ("real_default_auto", "docs/reports/app_native_default_auto_r22.json",
     "native_live"),
    ("real_scheduler_v2", "docs/reports/native_live_r4_scheduler.json",
     "native_live"),
    ("real_app_http_native", "docs/reports/app_native_http_r27.json",
     "native_live"),
    ("real_app_http_fullpower", "docs/reports/app_native_http_fullpower_r28.json",
     "native_live"),
    ("real_app_chat", "docs/reports/app_chat_r29.json", "native_live"),
    ("real_app_concurrency", "docs/reports/app_http_concurrency_r29.json",
     "concurrency"),
    ("real_app_concurrency5", "docs/reports/app_http_concurrency5_max2_r36.json",
     "concurrency"),
    ("real_audit_fail_trigger", "docs/reports/app_http_concurrency5_fifo_r35.json",
     "audit_negative"),
    ("real_app_tool_readonly", "docs/reports/app_tool_readonly_r34.json",
     "native_live"),
    ("real_orchestration_auto",
     "docs/reports/app_orchestration_auto_canary_r40.json", "native_live"),
    ("real_layering_r4", "docs/reports/native_live_r4.json", "native_live"),
    ("known_failure_audit_blocked",
     "docs/reports/app_native_takeover_audit_fail_r16.json", "known_negative"),
]


def _load(p):
    try:
        return json.loads((ROOT / p).read_text(encoding="utf-8"))
    except Exception:
        return {}


def main() -> int:
    rows = []
    for name, path, kind in SAMPLES:
        d = _load(path)
        engine = d.get("engine") or (d.get("native") or {}).get("control_plane")
        ok = bool(d.get("ok"))
        if kind == "audit_negative":
            rows.append({"name": name, "kind": kind, "path": path,
                         "ok": (not bool(d.get("all_published")))
                         and any(str(x.get("audit") or "") == "fail"
                                 for x in (d.get("rows") or [])),
                         "native_n": d.get("native_n"), "n": d.get("n"),
                         "wall_s": d.get("wall_s")})
        elif kind == "concurrency":
            rows.append({"name": name, "kind": kind, "path": path,
                         "ok": bool(d.get("all_done") and d.get("all_published")),
                         "native_n": d.get("native_n"), "n": d.get("n"),
                         "wall_s": d.get("wall_s")})
        elif kind == "known_negative":
            rows.append({"name": name, "kind": kind, "path": path,
                         "expected_negative": True,
                         "ok": (not ok) and str(d.get("audit")) == "fail",
                         "engine": engine, "elapsed_s": d.get("elapsed_s"),
                         "answer_chars": d.get("answer_chars")})
        else:
            rows.append({"name": name, "kind": kind, "path": path,
                         "ok": ok,
                         "engine": engine,
                         "status": d.get("status"),
                         "audit": d.get("audit"),
                         "published": d.get("published"),
                         "elapsed_s": d.get("elapsed_s"),
                         "answer_chars": d.get("answer_chars"),
                         "quality_score": ((d.get("native") or {}).get("quality")
                                           or {}).get("score")})
    offline = _load("docs/reports/scenario_matrix_r21.json")
    out = {"schema": "meta_dgtf.native.real_scenario_matrix.v1",
           "real_samples": rows,
           "real_passed": sum(1 for r in rows if r["ok"]),
           "real_total": len(rows),
           "offline_matrix": {"passed": offline.get("passed"),
                              "total": offline.get("total")},
           "note": ("真实运行证据聚合，不新增 API 调用；known_negative "
                    "表示预期的审计阻断，ok=true 表示按预期失败。")}
    p = ROOT / "docs/reports/real_scenario_matrix_r35.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in rows:
        print(("PASS " if r["ok"] else "FAIL ") + r["name"]
              + " engine=" + str(r.get("engine"))
              + " t=" + str(r.get("elapsed_s")))
    print("REAL SAMPLES %d/%d; offline %s/%s" % (
        out["real_passed"], out["real_total"],
        out["offline_matrix"]["passed"], out["offline_matrix"]["total"]))
    return 0 if out["real_passed"] == out["real_total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
