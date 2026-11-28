# -*- coding: utf-8 -*-
"""发版就绪审计：只读现有证据，零云、零行为修改。"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _read_json(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return {}


def _read_text_any(p) -> str:
    b = Path(p).read_bytes()
    if b"\x00" in b[:200]:
        return b.decode("utf-16", errors="replace")
    return b.decode("utf-8", errors="replace")


def _selftest():
    # ★ 新证据源：docs/app_selftest_latest.json（app_selftest_gate 写入）；
    #   旧的 _audit_tmp/selftest_*.out 只是历史渠道，缺失不再等于"没跑"。
    ev = _read_json(ROOT / "docs/app_selftest_latest.json")
    if ev:
        try:
            passed = int(ev.get("pass") or ev.get("passed") or 0)
            failed = int(ev.get("fail") or ev.get("failed") or 0)
        except (TypeError, ValueError):
            passed = failed = 0
        if ev.get("ok") is True and failed == 0 and passed > 0:
            return {"file": "docs/app_selftest_latest.json", "pass": True,
                    "line": "PASS %d / FAIL %d" % (passed, failed)}
    for p in sorted(ROOT.glob("_audit_tmp/selftest_*.out"),
                    key=lambda x: x.stat().st_mtime, reverse=True):
        t = _read_text_any(p)
        if "PASS app_selftest: PASS" in t:
            return {"file": str(p.relative_to(ROOT)),
                    "pass": "FAIL 0" in t,
                    "line": t.strip().splitlines()[-1][:200]}
    return {"file": "", "pass": False, "line": "no selftest evidence"}


def audit() -> dict:
    gate = _read_json(ROOT / "docs/fidelity_gate_latest.json")
    claims = _read_json(ROOT / "docs/claims_audit_latest.json")
    v8 = _read_json(ROOT / "docs/blind_standalone_v8/scores_reviewer.json")
    v10 = _read_json(ROOT / "docs/blind_standalone_v10/scores_reviewer.json")
    cli = _read_json(ROOT / "docs/blind_cli2/scores_reviewer.json")
    cloud_ep = _read_json(ROOT / "docs/cloud_endpoints_ascend_descend_latest.json")
    cloud_dial = _read_json(ROOT / "docs/cloud_dialectic_final_latest.json")
    st = _selftest()
    try:
        tags = subprocess.run(["git", "tag"], cwd=str(ROOT),
                              capture_output=True, text=True,
                              encoding="utf-8", errors="replace").stdout.strip()
    except Exception:
        tags = ""
    blockers = []
    if int(gate.get("fail") or 0) != 0:
        blockers.append("fidelity_gate fail")
    if not st.get("pass"):
        blockers.append("app_selftest not passing")
    if not claims.get("ok"):
        blockers.append("claims_audit not ok")
    if v8 or v10 or cli:
        best = max(int((v8.get("scores") or {}).get("overall") or 0),
                   int((v10.get("scores") or {}).get("overall") or 0),
                   int((cli.get("scores") or {}).get("overall") or 0))
        if best < 5:
            blockers.append("independent blind overall <5")
    else:
        blockers.append("no independent blind evidence")
    _ep_ok = bool((cloud_ep.get("ascend") or {}).get("goal", {}).get("reached_end")
                  and (cloud_ep.get("descend") or {}).get("goal", {}).get("reached_end")
                  and (cloud_dial.get("goal") or {}).get("reached_end"))
    if not _ep_ok:
        blockers.append("cloud endpoint evidence incomplete (ascend/descend/all)")
    _dial_start_ev = _read_json(ROOT / "docs/cloud_dialectic_start_real_latest.json")
    _dg = (_dial_start_ev.get("goal") or cloud_dial.get("goal") or {})
    _dstart = str(_dg.get("start") or "")
    _dprefix = [str(x) for x in (_dg.get("start_layers") or [])]
    _dial_start_ok = (_dstart == "descend" or _dprefix[:3] == ["1", "0", "1"])
    if not _dial_start_ok:
        blockers.append("new dialectic start prefix not real-run verified")
    _pol_blind = _read_json(ROOT / "docs/blind_ascend_descend/scores_reviewer.json")
    if _pol_blind:
        _best = 0
        for _s in ((_pol_blind.get("samples") or {}).values()):
            try:
                _best = max(_best, int(((_s.get("scores") or {}).get("overall") or 0)))
            except Exception:
                pass
        if _best < 4:
            blockers.append("newest policy blind overall <4 (A=3/B=2)")
    _syn_blind = _read_json(ROOT / "docs/blind_ascend_new_synthesis/scores_reviewer.json")
    if _syn_blind:
        try:
            if int((_syn_blind.get("scores") or {}).get("overall") or 0) < 4:
                blockers.append("external synthesis blind overall <4 (C=3)")
        except Exception:
            pass
    blockers.append("no external human blind review on record")
    blockers.append("standalone synthesis is optional (engine flag), not App-default")
    blockers.append("semantic premises still unproven in best-scoring answers")
    _srv = (ROOT / "dgtf_app/server.py")
    _m = re.search(r'APP_VERSION\s*=\s*"([^"]+)"',
                   _srv.read_text(encoding="utf-8", errors="replace")) if _srv.is_file() else None
    _tag_list = [x for x in tags.splitlines() if x.strip()]
    return {
        "schema": "dgtf.release_readiness.v1",
        "app_version": (_m.group(1) if _m else ""),
        "engine_version": "V2.4.1",
        "gate": {"pass": gate.get("pass"), "fail": gate.get("fail")},
        "claims": {"ok": claims.get("ok"), "n": claims.get("n"),
                   "counts": claims.get("counts")},
        "app_selftest": st,
        "cloud_endpoints_ok": _ep_ok,
        "cloud_dialectic_start_ok": _dial_start_ok,
        "tags_count": len(_tag_list),
        "latest_tags": _tag_list[-5:],
        "blockers": blockers,
        "release_allowed": False,
        "reason": "语义/外部评审/自动接入仍不过；按报告 v3 不发版",
    }


if __name__ == "__main__":
    d = audit()
    out = ROOT / "docs/release_readiness_latest.json"
    out.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(d, ensure_ascii=False, indent=1)[:4000])
