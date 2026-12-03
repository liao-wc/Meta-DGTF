# -*- coding: utf-8 -*-
"""L10 外部验证层：确定性规则 + 人类签署；人类签署最高权。

默认 unverified；规则/AI 结果不是真值，不能自动替代人工签署。
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from dgtf_engine.sa.arch import contracts, publication


def deterministic(arch: dict) -> dict:
    a = dict(arch or {})
    answer = str(a.get("answer") or "")
    output = dict(a.get("output") or {})
    evidence_n = int(output.get("evidence_n") or 0)
    uncertainty = list(output.get("uncertainty") or [])
    status = "pass" if (answer.strip()
                       and not output.get("process_only")
                       and not output.get("placeholder")) else "fail"
    if status == "pass" and evidence_n <= 0 and not uncertainty:
        status = "warn"
    kernel_ext = {}
    try:
        meta = dict((a.get("engine") or {}).get("meta") or {})
        pack_data = meta.get("kernel_pack")
        if isinstance(pack_data, dict):
            from dgtf_engine.sa.arch import kernel as _kernel
            kv = _kernel.external_validate(pack_data)
            kernel_ext = {
                "deterministic": str(((kv.get("deterministic") or {})
                                      .get("status")) or ""),
                "auto": str(((kv.get("auto") or {}).get("status")) or ""),
                "authority": str(((kv.get("auto") or {}).get("authority")) or ""),
            }
    except Exception as exc:  # noqa: BLE001
        kernel_ext = {"error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}
    return {"schema": contracts.EXTERNAL_SCHEMA + ".deterministic",
            "status": status, "answer_present": bool(answer.strip()),
            "answer_chars": len(answer), "evidence_n": evidence_n,
            "uncertainty_n": len(uncertainty),
            "uncertainty_declared": bool(uncertainty),
            "kernel": kernel_ext,
            "note": "确定性规则只做底线校验，不是真值"}


def default(arch: dict) -> dict:
    return {"schema": contracts.EXTERNAL_SCHEMA, "status": "unverified",
            "authority": "deterministic_rubric",
            "human_signoff_required": True,
            "deterministic": deterministic(arch), "human": {},
            "note": "AI/规则结果不是真值；人类签署最高权"}


def validate(ext: dict) -> dict:
    e = dict(ext or {})
    status = str(e.get("status") or "")
    authority = str(e.get("authority") or "")
    return {"ok": status in contracts.EXTERNAL_STATUS
            and authority in contracts.AUTHORITY_ORDER,
            "status": status, "authority": authority}


def signoff(root, run_id: str, label: str, note: str = "",
            signer: str = "human") -> dict:
    lab = str(label or "").strip().lower()
    if lab not in ("pass", "partial", "fail"):
        return {"ok": False, "error": "invalid_label",
                "allowed": ["pass", "partial", "fail"]}
    rid = contracts.sanitize_run_id(run_id)
    d = publication.run_dir(root, rid)
    runj = d / "run.json"
    if not runj.is_file():
        return {"ok": False, "error": "run_not_found", "run_id": rid}
    try:
        arch = json.loads(runj.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "run_json_bad", "detail": str(exc)[:200]}
    if not bool((arch.get("publication") or {}).get("published")):
        return {"ok": False, "error": "run_not_published", "run_id": rid}
    ext = dict(arch.get("external") or default(arch))
    ext.update({
        "schema": contracts.EXTERNAL_SCHEMA,
        "status": lab,
        "authority": "human_signoff",
        "human_signoff_required": False,
        "human": {"signed": True, "label": lab,
                  "note": str(note or "")[:1000],
                  "signer": str(signer or "human")[:120],
                  "ts": round(time.time(), 1)},
        "note": "人类签署为最高权；AI/规则结果不是真值",
    })
    arch["external"] = ext
    try:
        (d / "external.json").write_text(
            json.dumps(ext, ensure_ascii=False, indent=1), encoding="utf-8")
        (d / "run.json").write_text(
            json.dumps(arch, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "write_failed", "detail": str(exc)[:200]}
    try:
        from dgtf_engine.sa.arch import acceptance
        acc = acceptance.accept(d, arch)
    except Exception as exc:  # noqa: BLE001
        acc = {"status": "warn", "error": str(exc)[:200]}
    return {"ok": True, "run_id": rid, "external": ext, "acceptance": acc}