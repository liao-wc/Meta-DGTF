# -*- coding: utf-8 -*-
"""Summarize benchmark artifacts with Wilson 95% confidence intervals."""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REP = ROOT / "docs" / "reports"


def wilson(k, n, z=1.96):
    if n <= 0:
        return [0.0, 0.0]
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round(100 * (c - h) / d, 1), round(100 * (c + h) / d, 1)]


def latest(pattern):
    xs = sorted(REP.glob(pattern))
    return xs[-1] if xs else None


def add(rows, name, path, key="judge"):
    if not path:
        return
    d = json.loads(path.read_text(encoding="utf-8"))
    n = int(d.get("n") or len(d.get("rows") or []))
    k = int(d.get(key) or 0)
    lo, hi = wilson(k, n)
    rows.append({"name": name, "file": path.name, "n": n, "k": k,
                 "pct": round(100 * k / n, 1) if n else 0.0,
                 "ci95": [lo, hi]})


def main():
    rows = []
    ev = None
    for cand in reversed(sorted(REP.glob("agent_eval_loop_*.json"))):
        try:
            d0 = json.loads(cand.read_text(encoding="utf-8"))
        except Exception:
            continue
        if int(d0.get("total") or 0) >= 38:
            ev = cand
            d = d0
            break
    if ev:
        rows.append({"name": "internal_loop", "file": ev.name,
                     "n": d.get("total"), "k": d.get("pass"),
                     "pct": d.get("score"), "ci95": wilson(
                         int(d.get("pass") or 0), int(d.get("total") or 0))})
    _cands = list(REP.glob("refactor_batch*.json"))
    rb = max(_cands, key=lambda x: x.stat().st_mtime) if _cands else None
    if rb:
        d1 = json.loads(rb.read_text(encoding="utf-8"))
        rows.append({"name": "internal_refactor_batch", "file": rb.name,
                     "n": d1.get("n"), "k": d1.get("pass"),
                     "pct": round(100 * (d1.get("pass") or 0) /
                                  max(1, d1.get("n") or 1), 1),
                     "ci95": wilson(int(d1.get("pass") or 0),
                                    int(d1.get("n") or 1))})
    rr = latest("real_repo_refactor_*.json")
    if rr:
        d2 = json.loads(rr.read_text(encoding="utf-8"))
        rows.append({"name": "real_repo_refactor_batch", "file": rr.name,
                     "n": d2.get("n"), "k": d2.get("pass"),
                     "pct": round(100 * (d2.get("pass") or 0) /
                                  max(1, d2.get("n") or 1), 1),
                     "ci95": wilson(int(d2.get("pass") or 0),
                                    int(d2.get("n") or 1))})
    bs = latest("browser_real_site_*.json")
    if bs:
        d12 = json.loads(bs.read_text(encoding="utf-8"))
        rows.append({"name": "browser_real_site", "file": bs.name,
                     "n": d12.get("n"), "k": d12.get("pass"),
                     "pct": round(100 * (d12.get("pass") or 0) /
                                  max(1, d12.get("n") or 1), 1),
                     "ci95": wilson(int(d12.get("pass") or 0),
                                    int(d12.get("n") or 1))})
    bp = latest("browser_profile_*.json")
    if bp:
        d11 = json.loads(bp.read_text(encoding="utf-8"))
        rows.append({"name": "browser_profile", "file": bp.name,
                     "n": d11.get("n"), "k": d11.get("pass"),
                     "pct": round(100 * (d11.get("pass") or 0) /
                                  max(1, d11.get("n") or 1), 1),
                     "ci95": wilson(int(d11.get("pass") or 0),
                                    int(d11.get("n") or 1))})
    ba = latest("browser_auth_2*.json")
    if ba:
        d10 = json.loads(ba.read_text(encoding="utf-8"))
        rows.append({"name": "browser_auth", "file": ba.name,
                     "n": d10.get("n"), "k": d10.get("pass"),
                     "pct": round(100 * (d10.get("pass") or 0) /
                                  max(1, d10.get("n") or 1), 1),
                     "ci95": wilson(int(d10.get("pass") or 0),
                                    int(d10.get("n") or 1))})
    bm = latest("browser_multipage_*.json")
    if bm:
        d8 = json.loads(bm.read_text(encoding="utf-8"))
        rows.append({"name": "browser_multipage", "file": bm.name,
                     "n": d8.get("n"), "k": d8.get("pass"),
                     "pct": round(100 * (d8.get("pass") or 0) /
                                  max(1, d8.get("n") or 1), 1),
                     "ci95": wilson(int(d8.get("pass") or 0),
                                    int(d8.get("n") or 1))})
    bd = latest("browser_dynamic_*.json")
    if bd:
        d9 = json.loads(bd.read_text(encoding="utf-8"))
        rows.append({"name": "browser_dynamic", "file": bd.name,
                     "n": d9.get("n"), "k": d9.get("pass"),
                     "pct": round(100 * (d9.get("pass") or 0) /
                                  max(1, d9.get("n") or 1), 1),
                     "ci95": wilson(int(d9.get("pass") or 0),
                                    int(d9.get("n") or 1))})
    sw = latest("swebench_real_summary_*.json")
    if sw:
        d13 = json.loads(sw.read_text(encoding="utf-8"))
        rows.append({"name": "swebench_real_lite", "file": sw.name,
                     "n": d13.get("n"), "k": d13.get("pass"),
                     "pct": round(100 * (d13.get("pass") or 0) /
                                  max(1, d13.get("n") or 1), 1),
                     "ci95": wilson(int(d13.get("pass") or 0),
                                    int(d13.get("n") or 1))})
    gpa = latest("goal_partial_*.json")
    if gpa:
        d28 = json.loads(gpa.read_text(encoding="utf-8"))
        rows.append({"name": "goal_partial_resume", "file": gpa.name,
                     "n": d28.get("n"), "k": d28.get("pass"),
                     "pct": round(100 * (d28.get("pass") or 0) /
                                  max(1, d28.get("n") or 1), 1),
                     "ci95": wilson(int(d28.get("pass") or 0),
                                    int(d28.get("n") or 1))})
    grp = latest("goal_repair_*.json")
    if grp:
        d27 = json.loads(grp.read_text(encoding="utf-8"))
        rows.append({"name": "goal_repair_resume", "file": grp.name,
                     "n": d27.get("n"), "k": d27.get("pass"),
                     "pct": round(100 * (d27.get("pass") or 0) /
                                  max(1, d27.get("n") or 1), 1),
                     "ci95": wilson(int(d27.get("pass") or 0),
                                    int(d27.get("n") or 1))})
    ga = latest("goal_approval_*.json")
    if ga:
        d24 = json.loads(ga.read_text(encoding="utf-8"))
        rows.append({"name": "goal_approval_resume", "file": ga.name,
                     "n": d24.get("n"), "k": d24.get("pass"),
                     "pct": round(100 * (d24.get("pass") or 0) /
                                  max(1, d24.get("n") or 1), 1),
                     "ci95": wilson(int(d24.get("pass") or 0),
                                    int(d24.get("n") or 1))})
    lhc = latest("lock_audit_hashchain_*.json")
    if lhc:
        d85 = json.loads(lhc.read_text(encoding="utf-8"))
        rows.append({"name": "lock_audit_hashchain", "file": lhc.name,
                     "n": d85.get("n"), "k": d85.get("pass"),
                     "pct": round(100 * (d85.get("pass") or 0) /
                                  max(1, d85.get("n") or 1), 1),
                     "ci95": wilson(int(d85.get("pass") or 0),
                                    int(d85.get("n") or 1))})
    lva = latest("lock_audit_verify_api_*.json")
    if lva:
        d86 = json.loads(lva.read_text(encoding="utf-8"))
        rows.append({"name": "lock_audit_verify_api", "file": lva.name,
                     "n": d86.get("n"), "k": d86.get("pass"),
                     "pct": round(100 * (d86.get("pass") or 0) /
                                  max(1, d86.get("n") or 1), 1),
                     "ci95": wilson(int(d86.get("pass") or 0),
                                    int(d86.get("n") or 1))})
    laa = latest("lock_api_audit_*.json")
    if laa:
        d84 = json.loads(laa.read_text(encoding="utf-8"))
        rows.append({"name": "lock_api_audit", "file": laa.name,
                     "n": d84.get("n"), "k": d84.get("pass"),
                     "pct": round(100 * (d84.get("pass") or 0) /
                                  max(1, d84.get("n") or 1), 1),
                     "ci95": wilson(int(d84.get("pass") or 0),
                                    int(d84.get("n") or 1))})
    lae = latest("lock_api_endpoint_*.json")
    if lae:
        d83 = json.loads(lae.read_text(encoding="utf-8"))
        rows.append({"name": "lock_api_endpoint", "file": lae.name,
                     "n": d83.get("n"), "k": d83.get("pass"),
                     "pct": round(100 * (d83.get("pass") or 0) /
                                  max(1, d83.get("n") or 1), 1),
                     "ci95": wilson(int(d83.get("pass") or 0),
                                    int(d83.get("n") or 1))})
    lak = latest("lock_api_2*.json")
    if lak:
        d82 = json.loads(lak.read_text(encoding="utf-8"))
        rows.append({"name": "lock_api", "file": lak.name,
                     "n": d82.get("n"), "k": d82.get("pass"),
                     "pct": round(100 * (d82.get("pass") or 0) /
                                  max(1, d82.get("n") or 1), 1),
                     "ci95": wilson(int(d82.get("pass") or 0),
                                    int(d82.get("n") or 1))})
    wbk = latest("write_backoff_*.json")
    if wbk:
        d92 = json.loads(wbk.read_text(encoding="utf-8"))
        rows.append({"name": "write_backoff", "file": wbk.name,
                     "n": d92.get("n"), "k": d92.get("pass"),
                     "pct": round(100 * (d92.get("pass") or 0) /
                                  max(1, d92.get("n") or 1), 1),
                     "ci95": wilson(int(d92.get("pass") or 0),
                                    int(d92.get("n") or 1))})
    wrt = latest("write_retry_*.json")
    if wrt:
        d91 = json.loads(wrt.read_text(encoding="utf-8"))
        rows.append({"name": "write_retry", "file": wrt.name,
                     "n": d91.get("n"), "k": d91.get("pass"),
                     "pct": round(100 * (d91.get("pass") or 0) /
                                  max(1, d91.get("n") or 1), 1),
                     "ci95": wilson(int(d91.get("pass") or 0),
                                    int(d91.get("n") or 1))})
    wst2 = latest("write_stress_*.json")
    if wst2:
        d90 = json.loads(wst2.read_text(encoding="utf-8"))
        rows.append({"name": "write_stress", "file": wst2.name,
                     "n": d90.get("n"), "k": d90.get("pass"),
                     "pct": round(100 * (d90.get("pass") or 0) /
                                  max(1, d90.get("n") or 1), 1),
                     "ci95": wilson(int(d90.get("pass") or 0),
                                    int(d90.get("n") or 1))})
    wcp = latest("write_crossproc_*.json")
    if wcp:
        d89 = json.loads(wcp.read_text(encoding="utf-8"))
        rows.append({"name": "write_crossprocess", "file": wcp.name,
                     "n": d89.get("n"), "k": d89.get("pass"),
                     "pct": round(100 * (d89.get("pass") or 0) /
                                  max(1, d89.get("n") or 1), 1),
                     "ci95": wilson(int(d89.get("pass") or 0),
                                    int(d89.get("n") or 1))})
    wcc = latest("write_concurrency_*.json")
    if wcc:
        d88 = json.loads(wcc.read_text(encoding="utf-8"))
        rows.append({"name": "write_concurrency", "file": wcc.name,
                     "n": d88.get("n"), "k": d88.get("pass"),
                     "pct": round(100 * (d88.get("pass") or 0) /
                                  max(1, d88.get("n") or 1), 1),
                     "ci95": wilson(int(d88.get("pass") or 0),
                                    int(d88.get("n") or 1))})
    wru = latest("write_reuse_*.json")
    if wru:
        d81 = json.loads(wru.read_text(encoding="utf-8"))
        rows.append({"name": "write_reuse", "file": wru.name,
                     "n": d81.get("n"), "k": d81.get("pass"),
                     "pct": round(100 * (d81.get("pass") or 0) /
                                  max(1, d81.get("n") or 1), 1),
                     "ci95": wilson(int(d81.get("pass") or 0),
                                    int(d81.get("n") or 1))})
    wpl = latest("write_pidlock_*.json")
    if wpl:
        d80 = json.loads(wpl.read_text(encoding="utf-8"))
        rows.append({"name": "write_pidlock", "file": wpl.name,
                     "n": d80.get("n"), "k": d80.get("pass"),
                     "pct": round(100 * (d80.get("pass") or 0) /
                                  max(1, d80.get("n") or 1), 1),
                     "ci95": wilson(int(d80.get("pass") or 0),
                                    int(d80.get("n") or 1))})
    wto = latest("write_timeout_*.json")
    if wto:
        d79 = json.loads(wto.read_text(encoding="utf-8"))
        rows.append({"name": "write_timeout", "file": wto.name,
                     "n": d79.get("n"), "k": d79.get("pass"),
                     "pct": round(100 * (d79.get("pass") or 0) /
                                  max(1, d79.get("n") or 1), 1),
                     "ci95": wilson(int(d79.get("pass") or 0),
                                    int(d79.get("n") or 1))})
    wst = latest("write_stale_*.json")
    if wst:
        d78 = json.loads(wst.read_text(encoding="utf-8"))
        rows.append({"name": "write_stale", "file": wst.name,
                     "n": d78.get("n"), "k": d78.get("pass"),
                     "pct": round(100 * (d78.get("pass") or 0) /
                                  max(1, d78.get("n") or 1), 1),
                     "ci95": wilson(int(d78.get("pass") or 0),
                                    int(d78.get("n") or 1))})
    wlk = latest("write_lock_*.json")
    if wlk:
        d77 = json.loads(wlk.read_text(encoding="utf-8"))
        rows.append({"name": "write_lock", "file": wlk.name,
                     "n": d77.get("n"), "k": d77.get("pass"),
                     "pct": round(100 * (d77.get("pass") or 0) /
                                  max(1, d77.get("n") or 1), 1),
                     "ci95": wilson(int(d77.get("pass") or 0),
                                    int(d77.get("n") or 1))})
    rbl = latest("read_baseline_*.json")
    if rbl:
        d75 = json.loads(rbl.read_text(encoding="utf-8"))
        rows.append({"name": "read_baseline", "file": rbl.name,
                     "n": d75.get("n"), "k": d75.get("pass"),
                     "pct": round(100 * (d75.get("pass") or 0) /
                                  max(1, d75.get("n") or 1), 1),
                     "ci95": wilson(int(d75.get("pass") or 0),
                                    int(d75.get("n") or 1))})
    wgd = latest("write_guard_*.json")
    if wgd:
        d74 = json.loads(wgd.read_text(encoding="utf-8"))
        rows.append({"name": "write_guard", "file": wgd.name,
                     "n": d74.get("n"), "k": d74.get("pass"),
                     "pct": round(100 * (d74.get("pass") or 0) /
                                  max(1, d74.get("n") or 1), 1),
                     "ci95": wilson(int(d74.get("pass") or 0),
                                    int(d74.get("n") or 1))})
    gar = latest("goal_app_restart_*.json")
    if gar:
        d98 = json.loads(gar.read_text(encoding="utf-8"))
        rows.append({"name": "goal_app_restart", "file": gar.name,
                     "n": d98.get("n"), "k": d98.get("pass"),
                     "pct": round(100 * (d98.get("pass") or 0) /
                                  max(1, d98.get("n") or 1), 1),
                     "ci95": wilson(int(d98.get("pass") or 0),
                                    int(d98.get("n") or 1))})
    grs = latest("goal_restart_*.json")
    if grs:
        d96 = json.loads(grs.read_text(encoding="utf-8"))
        rows.append({"name": "goal_restart_resume", "file": grs.name,
                     "n": d96.get("n"), "k": d96.get("pass"),
                     "pct": round(100 * (d96.get("pass") or 0) /
                                  max(1, d96.get("n") or 1), 1),
                     "ci95": wilson(int(d96.get("pass") or 0),
                                    int(d96.get("n") or 1))})
    sex = latest("sa_chat_ext_2*.json")
    if sex:
        d103 = json.loads(sex.read_text(encoding="utf-8"))
        rows.append({"name": "sa_chat_ext", "file": sex.name,
                     "n": d103.get("n"), "k": d103.get("pass"),
                     "pct": round(100 * (d103.get("pass") or 0) /
                                  max(1, d103.get("n") or 1), 1),
                     "ci95": wilson(int(d103.get("pass") or 0),
                                    int(d103.get("n") or 1))})
    sab = latest("sa_chat_battery_2*.json")
    if sab:
        d102 = json.loads(sab.read_text(encoding="utf-8"))
        rows.append({"name": "sa_chat_battery", "file": sab.name,
                     "n": d102.get("n"), "k": d102.get("pass"),
                     "pct": round(100 * (d102.get("pass") or 0) /
                                  max(1, d102.get("n") or 1), 1),
                     "ci95": wilson(int(d102.get("pass") or 0),
                                    int(d102.get("n") or 1))})
    ges = latest("goal_external_state_*.json")
    if ges:
        d73 = json.loads(ges.read_text(encoding="utf-8"))
        rows.append({"name": "goal_external_state", "file": ges.name,
                     "n": d73.get("n"), "k": d73.get("pass"),
                     "pct": round(100 * (d73.get("pass") or 0) /
                                  max(1, d73.get("n") or 1), 1),
                     "ci95": wilson(int(d73.get("pass") or 0),
                                    int(d73.get("n") or 1))})
    gmr = latest("goal_multi_recover_*.json")
    if gmr:
        d72 = json.loads(gmr.read_text(encoding="utf-8"))
        rows.append({"name": "goal_multi_recover", "file": gmr.name,
                     "n": d72.get("n"), "k": d72.get("pass"),
                     "pct": round(100 * (d72.get("pass") or 0) /
                                  max(1, d72.get("n") or 1), 1),
                     "ci95": wilson(int(d72.get("pass") or 0),
                                    int(d72.get("n") or 1))})
    gl5r = latest("goal_long5_recover_*.json")
    if gl5r:
        d71 = json.loads(gl5r.read_text(encoding="utf-8"))
        rows.append({"name": "goal_long5_recover", "file": gl5r.name,
                     "n": d71.get("n"), "k": d71.get("pass"),
                     "pct": round(100 * (d71.get("pass") or 0) /
                                  max(1, d71.get("n") or 1), 1),
                     "ci95": wilson(int(d71.get("pass") or 0),
                                    int(d71.get("n") or 1))})
    gl5 = latest("goal_long5_2*.json")
    if gl5:
        d70 = json.loads(gl5.read_text(encoding="utf-8"))
        rows.append({"name": "goal_long_5steps", "file": gl5.name,
                     "n": d70.get("n"), "k": d70.get("pass"),
                     "pct": round(100 * (d70.get("pass") or 0) /
                                  max(1, d70.get("n") or 1), 1),
                     "ci95": wilson(int(d70.get("pass") or 0),
                                    int(d70.get("n") or 1))})
    gl = latest("goal_long_2*.json")
    if gl:
        d23 = json.loads(gl.read_text(encoding="utf-8"))
        rows.append({"name": "goal_long_3steps", "file": gl.name,
                     "n": d23.get("n"), "k": d23.get("pass"),
                     "pct": round(100 * (d23.get("pass") or 0) /
                                  max(1, d23.get("n") or 1), 1),
                     "ci95": wilson(int(d23.get("pass") or 0),
                                    int(d23.get("n") or 1))})
    otm = latest("one_target_multi_bbox_*.json")
    if otm:
        d60 = json.loads(otm.read_text(encoding="utf-8"))
        rows.append({"name": "one_target_multi_bbox", "file": otm.name,
                     "n": d60.get("n"), "k": d60.get("pass"),
                     "pct": round(100 * (d60.get("pass") or 0) /
                                  max(1, d60.get("n") or 1), 1),
                     "ci95": wilson(int(d60.get("pass") or 0),
                                    int(d60.get("n") or 1))})
    mbo = latest("multi_bbox_order_*.json")
    if mbo:
        d59 = json.loads(mbo.read_text(encoding="utf-8"))
        rows.append({"name": "multi_bbox_order", "file": mbo.name,
                     "n": d59.get("n"), "k": d59.get("pass"),
                     "pct": round(100 * (d59.get("pass") or 0) /
                                  max(1, d59.get("n") or 1), 1),
                     "ci95": wilson(int(d59.get("pass") or 0),
                                    int(d59.get("n") or 1))})
    fbt = latest("far_bbox_target_*.json")
    if fbt:
        d58 = json.loads(fbt.read_text(encoding="utf-8"))
        rows.append({"name": "far_bbox_target", "file": fbt.name,
                     "n": d58.get("n"), "k": d58.get("pass"),
                     "pct": round(100 * (d58.get("pass") or 0) /
                                  max(1, d58.get("n") or 1), 1),
                     "ci95": wilson(int(d58.get("pass") or 0),
                                    int(d58.get("n") or 1))})
    bxt = latest("bbox_target_bind_*.json")
    if bxt:
        d57 = json.loads(bxt.read_text(encoding="utf-8"))
        rows.append({"name": "bbox_target_bind", "file": bxt.name,
                     "n": d57.get("n"), "k": d57.get("pass"),
                     "pct": round(100 * (d57.get("pass") or 0) /
                                  max(1, d57.get("n") or 1), 1),
                     "ci95": wilson(int(d57.get("pass") or 0),
                                    int(d57.get("n") or 1))})
    bxe = latest("bbox_evidence_*.json")
    if bxe:
        d56 = json.loads(bxe.read_text(encoding="utf-8"))
        rows.append({"name": "bbox_evidence", "file": bxe.name,
                     "n": d56.get("n"), "k": d56.get("pass"),
                     "pct": round(100 * (d56.get("pass") or 0) /
                                  max(1, d56.get("n") or 1), 1),
                     "ci95": wilson(int(d56.get("pass") or 0),
                                    int(d56.get("n") or 1))})
    nln = latest("numeric_label_normalize_*.json")
    if nln:
        d55 = json.loads(nln.read_text(encoding="utf-8"))
        rows.append({"name": "numeric_label_normalize", "file": nln.name,
                     "n": d55.get("n"), "k": d55.get("pass"),
                     "pct": round(100 * (d55.get("pass") or 0) /
                                  max(1, d55.get("n") or 1), 1),
                     "ci95": wilson(int(d55.get("pass") or 0),
                                    int(d55.get("n") or 1))})
    nlc = latest("numeric_label_composite_*.json")
    if nlc:
        d54 = json.loads(nlc.read_text(encoding="utf-8"))
        rows.append({"name": "numeric_label_composite", "file": nlc.name,
                     "n": d54.get("n"), "k": d54.get("pass"),
                     "pct": round(100 * (d54.get("pass") or 0) /
                                  max(1, d54.get("n") or 1), 1),
                     "ci95": wilson(int(d54.get("pass") or 0),
                                    int(d54.get("n") or 1))})
    ntb = latest("numeric_target_bind_*.json")
    if ntb:
        d53 = json.loads(ntb.read_text(encoding="utf-8"))
        rows.append({"name": "numeric_target_bind", "file": ntb.name,
                     "n": d53.get("n"), "k": d53.get("pass"),
                     "pct": round(100 * (d53.get("pass") or 0) /
                                  max(1, d53.get("n") or 1), 1),
                     "ci95": wilson(int(d53.get("pass") or 0),
                                    int(d53.get("n") or 1))})
    ne = latest("numeric_evidence_*.json")
    if ne:
        d52 = json.loads(ne.read_text(encoding="utf-8"))
        rows.append({"name": "numeric_evidence", "file": ne.name,
                     "n": d52.get("n"), "k": d52.get("pass"),
                     "pct": round(100 * (d52.get("pass") or 0) /
                                  max(1, d52.get("n") or 1), 1),
                     "ci95": wilson(int(d52.get("pass") or 0),
                                    int(d52.get("n") or 1))})
    eb = latest("evidence_bind_*.json")
    if eb:
        d51 = json.loads(eb.read_text(encoding="utf-8"))
        rows.append({"name": "evidence_bind", "file": eb.name,
                     "n": d51.get("n"), "k": d51.get("pass"),
                     "pct": round(100 * (d51.get("pass") or 0) /
                                  max(1, d51.get("n") or 1), 1),
                     "ci95": wilson(int(d51.get("pass") or 0),
                                    int(d51.get("n") or 1))})
    mapc = latest("multi_agent_postcheck_*.json")
    if mapc:
        d50 = json.loads(mapc.read_text(encoding="utf-8"))
        rows.append({"name": "multi_agent_postcheck", "file": mapc.name,
                     "n": d50.get("n"), "k": d50.get("pass"),
                     "pct": round(100 * (d50.get("pass") or 0) /
                                  max(1, d50.get("n") or 1), 1),
                     "ci95": wilson(int(d50.get("pass") or 0),
                                    int(d50.get("n") or 1))})
    mar = latest("multi_agent_retry_*.json")
    if mar:
        d49 = json.loads(mar.read_text(encoding="utf-8"))
        rows.append({"name": "multi_agent_retry", "file": mar.name,
                     "n": d49.get("n"), "k": d49.get("pass"),
                     "pct": round(100 * (d49.get("pass") or 0) /
                                  max(1, d49.get("n") or 1), 1),
                     "ci95": wilson(int(d49.get("pass") or 0),
                                    int(d49.get("n") or 1))})
    ma4 = latest("multi_agent_4sub_*.json")
    if ma4:
        d48 = json.loads(ma4.read_text(encoding="utf-8"))
        rows.append({"name": "multi_agent_4sub", "file": ma4.name,
                     "n": d48.get("n"), "k": d48.get("pass"),
                     "pct": round(100 * (d48.get("pass") or 0) /
                                  max(1, d48.get("n") or 1), 1),
                     "ci95": wilson(int(d48.get("pass") or 0),
                                    int(d48.get("n") or 1))})
    mae = latest("multi_agent_eval_*.json")
    if mae:
        d18 = json.loads(mae.read_text(encoding="utf-8"))
        rows.append({"name": "multi_agent_critic", "file": mae.name,
                     "n": d18.get("n"), "k": d18.get("pass"),
                     "pct": round(100 * (d18.get("pass") or 0) /
                                  max(1, d18.get("n") or 1), 1),
                     "ci95": wilson(int(d18.get("pass") or 0),
                                    int(d18.get("n") or 1))})
    brc = latest("browser_real_cart_*.json")
    if brc:
        d26 = json.loads(brc.read_text(encoding="utf-8"))
        rows.append({"name": "browser_real_cart", "file": brc.name,
                     "n": d26.get("n"), "k": d26.get("pass"),
                     "pct": round(100 * (d26.get("pass") or 0) /
                                  max(1, d26.get("n") or 1), 1),
                     "ci95": wilson(int(d26.get("pass") or 0),
                                    int(d26.get("n") or 1))})
    brl = latest("browser_real_login_*.json")
    if brl:
        d25 = json.loads(brl.read_text(encoding="utf-8"))
        rows.append({"name": "browser_real_login", "file": brl.name,
                     "n": d25.get("n"), "k": d25.get("pass"),
                     "pct": round(100 * (d25.get("pass") or 0) /
                                  max(1, d25.get("n") or 1), 1),
                     "ci95": wilson(int(d25.get("pass") or 0),
                                    int(d25.get("n") or 1))})
    baur = latest("browser_auth_real_*.json")
    if baur:
        d22 = json.loads(baur.read_text(encoding="utf-8"))
        rows.append({"name": "browser_auth_real", "file": baur.name,
                     "n": d22.get("n"), "k": d22.get("pass"),
                     "pct": round(100 * (d22.get("pass") or 0) /
                                  max(1, d22.get("n") or 1), 1),
                     "ci95": wilson(int(d22.get("pass") or 0),
                                    int(d22.get("n") or 1))})
    bcf = latest("browser_cross_frame_*.json")
    if bcf:
        d101 = json.loads(bcf.read_text(encoding="utf-8"))
        rows.append({"name": "browser_cross_frame", "file": bcf.name,
                     "n": d101.get("n"), "k": d101.get("pass"),
                     "pct": round(100 * (d101.get("pass") or 0) /
                                  max(1, d101.get("n") or 1), 1),
                     "ci95": wilson(int(d101.get("pass") or 0),
                                    int(d101.get("n") or 1))})
    bnf = latest("browser_nested_frame_*.json")
    if bnf:
        d100 = json.loads(bnf.read_text(encoding="utf-8"))
        rows.append({"name": "browser_nested_frame", "file": bnf.name,
                     "n": d100.get("n"), "k": d100.get("pass"),
                     "pct": round(100 * (d100.get("pass") or 0) /
                                  max(1, d100.get("n") or 1), 1),
                     "ci95": wilson(int(d100.get("pass") or 0),
                                    int(d100.get("n") or 1))})
    bfr = latest("browser_frame_*.json")
    if bfr:
        d99 = json.loads(bfr.read_text(encoding="utf-8"))
        rows.append({"name": "browser_frame", "file": bfr.name,
                     "n": d99.get("n"), "k": d99.get("pass"),
                     "pct": round(100 * (d99.get("pass") or 0) /
                                  max(1, d99.get("n") or 1), 1),
                     "ci95": wilson(int(d99.get("pass") or 0),
                                    int(d99.get("n") or 1))})
    btb = latest("browser_target_blank_*.json")
    if btb:
        d94 = json.loads(btb.read_text(encoding="utf-8"))
        rows.append({"name": "browser_target_blank", "file": btb.name,
                     "n": d94.get("n"), "k": d94.get("pass"),
                     "pct": round(100 * (d94.get("pass") or 0) /
                                  max(1, d94.get("n") or 1), 1),
                     "ci95": wilson(int(d94.get("pass") or 0),
                                    int(d94.get("n") or 1))})
    bmf = latest("browser_multitab_form_*.json")
    if bmf:
        d93 = json.loads(bmf.read_text(encoding="utf-8"))
        rows.append({"name": "browser_multitab_form", "file": bmf.name,
                     "n": d93.get("n"), "k": d93.get("pass"),
                     "pct": round(100 * (d93.get("pass") or 0) /
                                  max(1, d93.get("n") or 1), 1),
                     "ci95": wilson(int(d93.get("pass") or 0),
                                    int(d93.get("n") or 1))})
    bmt = latest("browser_multitab_2*.json")
    if bmt:
        d69 = json.loads(bmt.read_text(encoding="utf-8"))
        rows.append({"name": "browser_multitab", "file": bmt.name,
                     "n": d69.get("n"), "k": d69.get("pass"),
                     "pct": round(100 * (d69.get("pass") or 0) /
                                  max(1, d69.get("n") or 1), 1),
                     "ci95": wilson(int(d69.get("pass") or 0),
                                    int(d69.get("n") or 1))})
    bcp = latest("browser_cookie_profile_*.json")
    if bcp:
        d21 = json.loads(bcp.read_text(encoding="utf-8"))
        rows.append({"name": "browser_cookie_profile", "file": bcp.name,
                     "n": d21.get("n"), "k": d21.get("pass"),
                     "pct": round(100 * (d21.get("pass") or 0) /
                                  max(1, d21.get("n") or 1), 1),
                     "ci95": wilson(int(d21.get("pass") or 0),
                                    int(d21.get("n") or 1))})
    vp = latest("visual_probe_2*.json")
    if vp:
        d29 = json.loads(vp.read_text(encoding="utf-8"))
        rows.append({"name": "visual_probe", "file": vp.name,
                     "n": d29.get("n"), "k": d29.get("pass"),
                     "pct": round(100 * (d29.get("pass") or 0) /
                                  max(1, d29.get("n") or 1), 1),
                     "ci95": wilson(int(d29.get("pass") or 0),
                                    int(d29.get("n") or 1))})
    cv = latest("context_visual_*.json")
    if cv:
        d41 = json.loads(cv.read_text(encoding="utf-8"))
        rows.append({"name": "context_visual", "file": cv.name,
                     "n": d41.get("n"), "k": d41.get("pass"),
                     "pct": round(100 * (d41.get("pass") or 0) /
                                  max(1, d41.get("n") or 1), 1),
                     "ci95": wilson(int(d41.get("pass") or 0),
                                    int(d41.get("n") or 1))})
    ctx = latest("context_select_*.json")
    if ctx:
        d40 = json.loads(ctx.read_text(encoding="utf-8"))
        rows.append({"name": "context_select", "file": ctx.name,
                     "n": d40.get("n"), "k": d40.get("pass"),
                     "pct": round(100 * (d40.get("pass") or 0) /
                                  max(1, d40.get("n") or 1), 1),
                     "ci95": wilson(int(d40.get("pass") or 0),
                                    int(d40.get("n") or 1))})
    tar = latest("text_ambiguous_real_*.json")
    if tar:
        d39 = json.loads(tar.read_text(encoding="utf-8"))
        rows.append({"name": "text_ambiguous_real", "file": tar.name,
                     "n": d39.get("n"), "k": d39.get("pass"),
                     "pct": round(100 * (d39.get("pass") or 0) /
                                  max(1, d39.get("n") or 1), 1),
                     "ci95": wilson(int(d39.get("pass") or 0),
                                    int(d39.get("n") or 1))})
    tam = latest("text_ambiguous_2*.json")
    if tam:
        d38 = json.loads(tam.read_text(encoding="utf-8"))
        rows.append({"name": "text_ambiguous", "file": tam.name,
                     "n": d38.get("n"), "k": d38.get("pass"),
                     "pct": round(100 * (d38.get("pass") or 0) /
                                  max(1, d38.get("n") or 1), 1),
                     "ci95": wilson(int(d38.get("pass") or 0),
                                    int(d38.get("n") or 1))})
    trr = latest("text_relocate_real_*.json")
    if trr:
        d37 = json.loads(trr.read_text(encoding="utf-8"))
        rows.append({"name": "text_relocate_real", "file": trr.name,
                     "n": d37.get("n"), "k": d37.get("pass"),
                     "pct": round(100 * (d37.get("pass") or 0) /
                                  max(1, d37.get("n") or 1), 1),
                     "ci95": wilson(int(d37.get("pass") or 0),
                                    int(d37.get("n") or 1))})
    trl = latest("text_relocate_2*.json")
    if trl:
        d36 = json.loads(trl.read_text(encoding="utf-8"))
        rows.append({"name": "text_relocate", "file": trl.name,
                     "n": d36.get("n"), "k": d36.get("pass"),
                     "pct": round(100 * (d36.get("pass") or 0) /
                                  max(1, d36.get("n") or 1), 1),
                     "ci95": wilson(int(d36.get("pass") or 0),
                                    int(d36.get("n") or 1))})
    pcl = latest("probe_click_loop_*.json")
    if pcl:
        d35 = json.loads(pcl.read_text(encoding="utf-8"))
        rows.append({"name": "probe_click_loop", "file": pcl.name,
                     "n": d35.get("n"), "k": d35.get("pass"),
                     "pct": round(100 * (d35.get("pass") or 0) /
                                  max(1, d35.get("n") or 1), 1),
                     "ci95": wilson(int(d35.get("pass") or 0),
                                    int(d35.get("n") or 1))})
    cfb = latest("click_fallback_*.json")
    if cfb:
        d34 = json.loads(cfb.read_text(encoding="utf-8"))
        rows.append({"name": "click_fallback", "file": cfb.name,
                     "n": d34.get("n"), "k": d34.get("pass"),
                     "pct": round(100 * (d34.get("pass") or 0) /
                                  max(1, d34.get("n") or 1), 1),
                     "ci95": wilson(int(d34.get("pass") or 0),
                                    int(d34.get("n") or 1))})
    pfb = latest("probe_fallback_*.json")
    if pfb:
        d33 = json.loads(pfb.read_text(encoding="utf-8"))
        rows.append({"name": "probe_fallback", "file": pfb.name,
                     "n": d33.get("n"), "k": d33.get("pass"),
                     "pct": round(100 * (d33.get("pass") or 0) /
                                  max(1, d33.get("n") or 1), 1),
                     "ci95": wilson(int(d33.get("pass") or 0),
                                    int(d33.get("n") or 1))})
    spq = latest("sequence_probe_*.json")
    if spq:
        d32 = json.loads(spq.read_text(encoding="utf-8"))
        rows.append({"name": "sequence_probe", "file": spq.name,
                     "n": d32.get("n"), "k": d32.get("pass"),
                     "pct": round(100 * (d32.get("pass") or 0) /
                                  max(1, d32.get("n") or 1), 1),
                     "ci95": wilson(int(d32.get("pass") or 0),
                                    int(d32.get("n") or 1))})
    pcp = latest("probe_click_policy_*.json")
    if pcp:
        d31 = json.loads(pcp.read_text(encoding="utf-8"))
        rows.append({"name": "probe_click_policy", "file": pcp.name,
                     "n": d31.get("n"), "k": d31.get("pass"),
                     "pct": round(100 * (d31.get("pass") or 0) /
                                  max(1, d31.get("n") or 1), 1),
                     "ci95": wilson(int(d31.get("pass") or 0),
                                    int(d31.get("n") or 1))})
    vpr = latest("visual_probe_real_*.json")
    if vpr:
        d30 = json.loads(vpr.read_text(encoding="utf-8"))
        rows.append({"name": "visual_probe_real", "file": vpr.name,
                     "n": d30.get("n"), "k": d30.get("pass"),
                     "pct": round(100 * (d30.get("pass") or 0) /
                                  max(1, d30.get("n") or 1), 1),
                     "ci95": wilson(int(d30.get("pass") or 0),
                                    int(d30.get("n") or 1))})
    bpre = latest("browser_probe_real_*.json")
    if bpre:
        d19 = json.loads(bpre.read_text(encoding="utf-8"))
        rows.append({"name": "browser_probe_real", "file": bpre.name,
                     "n": d19.get("n"), "k": d19.get("pass"),
                     "pct": round(100 * (d19.get("pass") or 0) /
                                  max(1, d19.get("n") or 1), 1),
                     "ci95": wilson(int(d19.get("pass") or 0),
                                    int(d19.get("n") or 1))})
    bpr = latest("browser_probe_2*.json")
    if bpr:
        d17 = json.loads(bpr.read_text(encoding="utf-8"))
        rows.append({"name": "browser_probe", "file": bpr.name,
                     "n": d17.get("n"), "k": d17.get("pass"),
                     "pct": round(100 * (d17.get("pass") or 0) /
                                  max(1, d17.get("n") or 1), 1),
                     "ci95": wilson(int(d17.get("pass") or 0),
                                    int(d17.get("n") or 1))})
    bnv = latest("browser_nav_*.json")
    if bnv:
        d15 = json.loads(bnv.read_text(encoding="utf-8"))
        rows.append({"name": "browser_nav", "file": bnv.name,
                     "n": d15.get("n"), "k": d15.get("pass"),
                     "pct": round(100 * (d15.get("pass") or 0) /
                                  max(1, d15.get("n") or 1), 1),
                     "ci95": wilson(int(d15.get("pass") or 0),
                                    int(d15.get("n") or 1))})
    bse = latest("browser_session_*.json")
    if bse:
        d14 = json.loads(bse.read_text(encoding="utf-8"))
        rows.append({"name": "browser_session", "file": bse.name,
                     "n": d14.get("n"), "k": d14.get("pass"),
                     "pct": round(100 * (d14.get("pass") or 0) /
                                  max(1, d14.get("n") or 1), 1),
                     "ci95": wilson(int(d14.get("pass") or 0),
                                    int(d14.get("n") or 1))})
    bt = latest("browser_task_*.json")
    if bt:
        d7 = json.loads(bt.read_text(encoding="utf-8"))
        rows.append({"name": "browser_task_local", "file": bt.name,
                     "n": d7.get("n"), "k": d7.get("pass"),
                     "pct": round(100 * (d7.get("pass") or 0) /
                                  max(1, d7.get("n") or 1), 1),
                     "ci95": wilson(int(d7.get("pass") or 0),
                                    int(d7.get("n") or 1))})
    srp = latest("swe_replay_*.json")
    if srp:
        d95 = json.loads(srp.read_text(encoding="utf-8"))
        rows.append({"name": "swe_replay", "file": srp.name,
                     "n": d95.get("n"), "k": d95.get("pass"),
                     "pct": round(100 * (d95.get("pass") or 0) /
                                  max(1, d95.get("n") or 1), 1),
                     "ci95": wilson(int(d95.get("pass") or 0),
                                    int(d95.get("n") or 1))})
    dcs = latest("django_consumers_*.json")
    if dcs:
        d97 = json.loads(dcs.read_text(encoding="utf-8"))
        rows.append({"name": "django_consumer_migration", "file": dcs.name,
                     "n": d97.get("n"), "k": d97.get("pass"),
                     "pct": round(100 * (d97.get("pass") or 0) /
                                  max(1, d97.get("n") or 1), 1),
                     "ci95": wilson(int(d97.get("pass") or 0),
                                    int(d97.get("n") or 1))})
    dht = latest("django_hetero_*.json")
    if dht:
        d87 = json.loads(dht.read_text(encoding="utf-8"))
        rows.append({"name": "django_hetero_migration", "file": dht.name,
                     "n": d87.get("n"), "k": d87.get("pass"),
                     "pct": round(100 * (d87.get("pass") or 0) /
                                  max(1, d87.get("n") or 1), 1),
                     "ci95": wilson(int(d87.get("pass") or 0),
                                    int(d87.get("n") or 1))})
    dm15 = latest("django_migration15_*.json")
    if dm15:
        d76 = json.loads(dm15.read_text(encoding="utf-8"))
        rows.append({"name": "django_migration15", "file": dm15.name,
                     "n": d76.get("n"), "k": d76.get("pass"),
                     "pct": round(100 * (d76.get("pass") or 0) /
                                  max(1, d76.get("n") or 1), 1),
                     "ci95": wilson(int(d76.get("pass") or 0),
                                    int(d76.get("n") or 1))})
    dm = latest("django_migration_*.json")
    if dm:
        d20 = json.loads(dm.read_text(encoding="utf-8"))
        rows.append({"name": "django_migration", "file": dm.name,
                     "n": d20.get("n"), "k": d20.get("pass"),
                     "pct": round(100 * (d20.get("pass") or 0) /
                                  max(1, d20.get("n") or 1), 1),
                     "ci95": wilson(int(d20.get("pass") or 0),
                                    int(d20.get("n") or 1))})
    sr = latest("second_repo_refactor_*.json")
    if sr:
        d6 = json.loads(sr.read_text(encoding="utf-8"))
        rows.append({"name": "second_repo_refactor", "file": sr.name,
                     "n": d6.get("n"), "k": d6.get("pass"),
                     "pct": round(100 * (d6.get("pass") or 0) /
                                  max(1, d6.get("n") or 1), 1),
                     "ci95": wilson(int(d6.get("pass") or 0),
                                    int(d6.get("n") or 1))})
    mf = latest("multi_file_refactor_*.json")
    if mf:
        d5 = json.loads(mf.read_text(encoding="utf-8"))
        rows.append({"name": "multi_file_refactor", "file": mf.name,
                     "n": d5.get("n"), "k": d5.get("pass"),
                     "pct": round(100 * (d5.get("pass") or 0) /
                                  max(1, d5.get("n") or 1), 1),
                     "ci95": wilson(int(d5.get("pass") or 0),
                                    int(d5.get("n") or 1))})
    vgf = latest("visual_gate_fallback_*.json")
    if vgf:
        d47 = json.loads(vgf.read_text(encoding="utf-8"))
        rows.append({"name": "visual_gate_fallback", "file": vgf.name,
                     "n": d47.get("n"), "k": d47.get("pass"),
                     "pct": round(100 * (d47.get("pass") or 0) /
                                  max(1, d47.get("n") or 1), 1),
                     "ci95": wilson(int(d47.get("pass") or 0),
                                    int(d47.get("n") or 1))})
    vgd = latest("vision_gate_degraded_*.json")
    if vgd:
        d46 = json.loads(vgd.read_text(encoding="utf-8"))
        rows.append({"name": "vision_gate_degraded", "file": vgd.name,
                     "n": d46.get("n"), "k": d46.get("pass"),
                     "pct": round(100 * (d46.get("pass") or 0) /
                                  max(1, d46.get("n") or 1), 1),
                     "ci95": wilson(int(d46.get("pass") or 0),
                                    int(d46.get("n") or 1))})
    vgs = latest("vision_gate_stress_*.json")
    if vgs:
        d45 = json.loads(vgs.read_text(encoding="utf-8"))
        rows.append({"name": "vision_gate_stress", "file": vgs.name,
                     "n": d45.get("n"), "k": d45.get("pass"),
                     "pct": round(100 * (d45.get("pass") or 0) /
                                  max(1, d45.get("n") or 1), 1),
                     "ci95": wilson(int(d45.get("pass") or 0),
                                    int(d45.get("n") or 1))})
    vgr = latest("visual_gate_real_*.json")
    if vgr:
        d44 = json.loads(vgr.read_text(encoding="utf-8"))
        rows.append({"name": "visual_gate_real", "file": vgr.name,
                     "n": d44.get("n"), "k": d44.get("pass"),
                     "pct": round(100 * (d44.get("pass") or 0) /
                                  max(1, d44.get("n") or 1), 1),
                     "ci95": wilson(int(d44.get("pass") or 0),
                                    int(d44.get("n") or 1))})
    vg = latest("visual_gate_2*.json")
    if vg:
        d43 = json.loads(vg.read_text(encoding="utf-8"))
        rows.append({"name": "visual_gate", "file": vg.name,
                     "n": d43.get("n"), "k": d43.get("pass"),
                     "pct": round(100 * (d43.get("pass") or 0) /
                                  max(1, d43.get("n") or 1), 1),
                     "ci95": wilson(int(d43.get("pass") or 0),
                                    int(d43.get("n") or 1))})
    grp = latest("ground_repair_*.json")
    if grp:
        d68 = json.loads(grp.read_text(encoding="utf-8"))
        rows.append({"name": "ground_repair", "file": grp.name,
                     "n": d68.get("n"), "k": d68.get("pass"),
                     "pct": round(100 * (d68.get("pass") or 0) /
                                  max(1, d68.get("n") or 1), 1),
                     "ci95": wilson(int(d68.get("pass") or 0),
                                    int(d68.get("n") or 1))})
    gec = latest("grounding_evidence_chain_*.json")
    if gec:
        d67 = json.loads(gec.read_text(encoding="utf-8"))
        rows.append({"name": "grounding_evidence_chain", "file": gec.name,
                     "n": d67.get("n"), "k": d67.get("pass"),
                     "pct": round(100 * (d67.get("pass") or 0) /
                                  max(1, d67.get("n") or 1), 1),
                     "ci95": wilson(int(d67.get("pass") or 0),
                                    int(d67.get("n") or 1))})
    gvt = latest("ground_verify_tolerance_*.json")
    if gvt:
        d66 = json.loads(gvt.read_text(encoding="utf-8"))
        rows.append({"name": "ground_verify_tolerance", "file": gvt.name,
                     "n": d66.get("n"), "k": d66.get("pass"),
                     "pct": round(100 * (d66.get("pass") or 0) /
                                  max(1, d66.get("n") or 1), 1),
                     "ci95": wilson(int(d66.get("pass") or 0),
                                    int(d66.get("n") or 1))})
    gvf = latest("ground_verify_2*.json")
    if gvf:
        d65 = json.loads(gvf.read_text(encoding="utf-8"))
        rows.append({"name": "ground_verify", "file": gvf.name,
                     "n": d65.get("n"), "k": d65.get("pass"),
                     "pct": round(100 * (d65.get("pass") or 0) /
                                  max(1, d65.get("n") or 1), 1),
                     "ci95": wilson(int(d65.get("pass") or 0),
                                    int(d65.get("n") or 1))})
    pbx = latest("parse_bbox_*.json")
    if pbx:
        d64 = json.loads(pbx.read_text(encoding="utf-8"))
        rows.append({"name": "parse_bbox", "file": pbx.name,
                     "n": d64.get("n"), "k": d64.get("pass"),
                     "pct": round(100 * (d64.get("pass") or 0) /
                                  max(1, d64.get("n") or 1), 1),
                     "ci95": wilson(int(d64.get("pass") or 0),
                                    int(d64.get("n") or 1))})
    bii = latest("bbox_iou_independent_*.json")
    if bii:
        d63 = json.loads(bii.read_text(encoding="utf-8"))
        rows.append({"name": "bbox_iou_independent", "file": bii.name,
                     "n": d63.get("n"), "k": d63.get("pass"),
                     "pct": round(100 * (d63.get("pass") or 0) /
                                  max(1, d63.get("n") or 1), 1),
                     "ci95": wilson(int(d63.get("pass") or 0),
                                    int(d63.get("n") or 1))})
    biou = latest("bbox_iou_2*.json")
    if biou:
        d62 = json.loads(biou.read_text(encoding="utf-8"))
        rows.append({"name": "bbox_iou", "file": biou.name,
                     "n": d62.get("n"), "k": d62.get("pass"),
                     "pct": round(100 * (d62.get("pass") or 0) /
                                  max(1, d62.get("n") or 1), 1),
                     "ci95": wilson(int(d62.get("pass") or 0),
                                    int(d62.get("n") or 1))})
    vvb = latest("vision_verify_bbox_*.json")
    if vvb:
        d61 = json.loads(vvb.read_text(encoding="utf-8"))
        rows.append({"name": "vision_verify_bbox", "file": vvb.name,
                     "n": d61.get("n"), "k": d61.get("pass"),
                     "pct": round(100 * (d61.get("pass") or 0) /
                                  max(1, d61.get("n") or 1), 1),
                     "ci95": wilson(int(d61.get("pass") or 0),
                                    int(d61.get("n") or 1))})
    vv = latest("vision_verify_2*.json")
    if vv:
        d42 = json.loads(vv.read_text(encoding="utf-8"))
        rows.append({"name": "vision_verify", "file": vv.name,
                     "n": d42.get("n"), "k": d42.get("pass"),
                     "pct": round(100 * (d42.get("pass") or 0) /
                                  max(1, d42.get("n") or 1), 1),
                     "ci95": wilson(int(d42.get("pass") or 0),
                                    int(d42.get("n") or 1))})
    vr = latest("vision_relational_*.json")
    if vr:
        d16 = json.loads(vr.read_text(encoding="utf-8"))
        rows.append({"name": "vision_relational", "file": vr.name,
                     "n": d16.get("n"), "k": d16.get("pass"),
                     "pct": round(100 * (d16.get("pass") or 0) /
                                  max(1, d16.get("n") or 1), 1),
                     "ci95": wilson(int(d16.get("pass") or 0),
                                    int(d16.get("n") or 1))})
    vt = latest("vision_tasks_*.json")
    if vt:
        d3 = json.loads(vt.read_text(encoding="utf-8"))
        rows.append({"name": "vision_tasks_local", "file": vt.name,
                     "n": d3.get("n"), "k": d3.get("pass"),
                     "pct": round(100 * (d3.get("pass") or 0) /
                                  max(1, d3.get("n") or 1), 1),
                     "ci95": wilson(int(d3.get("pass") or 0),
                                    int(d3.get("n") or 1))})
    sf = latest("simpleqa_full_*.json")
    if sf:
        d4 = json.loads(sf.read_text(encoding="utf-8"))
        rows.append({"name": "simpleqa_full_adaptive", "file": sf.name,
                     "n": d4.get("n"), "k": d4.get("judge"),
                     "pct": d4.get("judge_pct"),
                     "ci95": d4.get("judge_ci95")})
    add(rows, "simpleqa_old_prompt_n400",
        latest("agent_simpleqa_400_raw_*.json"))
    add(rows, "simpleqa_official_n20_offset400",
        REP / "agent_simpleqa_20261203_032036.json")
    add(rows, "simpleqa_official_n50_offset450",
        REP / "agent_simpleqa_20261203_034132.json")
    add(rows, "simpleqa_official_n100_offset500",
        REP / "agent_simpleqa_20261203_034928.json")
    add(rows, "simpleqa_official_n100_offset600",
        REP / "agent_simpleqa_20261203_035650.json")
    add(rows, "simpleqa_official_n100_offset800",
        REP / "agent_simpleqa_20261203_041255.json")
    off = [r for r in rows if r["name"].startswith("simpleqa_official")]
    if off:
        n = sum(r["n"] for r in off)
        k = sum(r["k"] for r in off)
        rows.append({"name": "simpleqa_official_prompt_combined",
                     "file": "n=%d" % len(off), "n": n, "k": k,
                     "pct": round(100 * k / n, 1) if n else 0.0,
                     "ci95": wilson(k, n)})
    out = {"schema": "dgtf.benchmark.summary.v1", "rows": rows}
    (REP / "BENCHMARK_SUMMARY.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    md = ["# Benchmark 汇总（Wilson 95% CI）", "",
          "| benchmark | n | pass | pct | 95% CI | file |",
          "|---|---|---|---|---|---|"]
    for r in rows:
        md.append("| %s | %s | %s | %s%% | %s-%s%% | %s |" % (
            r["name"], r["n"], r["k"], r["pct"], r["ci95"][0],
            r["ci95"][1], r["file"]))
    md += ["", "说明：CI 基于二项 Wilson 区间；不同子集不可直接合并。"]
    (REP / "BENCHMARK_SUMMARY.md").write_text("\n".join(md) + "\n",
                                              encoding="utf-8")
    print(json.dumps({"ok": True, "rows": len(rows),
                      "out": str(REP / "BENCHMARK_SUMMARY.md")},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
