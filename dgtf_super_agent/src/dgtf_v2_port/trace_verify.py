# -*- coding: utf-8 -*-
"""验证签署账本哈希链、Ed25519/HMAC 签名、产物哈希。"""
from __future__ import annotations
import hashlib, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _canon(row):
    return {k: v for k, v in row.items() if k not in ("signature", "record_hash", "trusted_timestamp")}


def verify_ledger(path=None) -> dict:
    p = Path(path) if path else ROOT / "docs" / "human_signoff_ledger.json"
    rows = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else []
    prev = ""
    bad = []
    signed_n = 0
    timestamps_n = 0
    from dgtf_super_agent.src.dgtf_v2_port.timestamp_anchor import verify as verify_timestamp
    from dgtf_super_agent.src.dgtf_v2_port.signoff_crypto import verify_dict
    from dgtf_super_agent.src.dgtf_v2_port.human_crypto import verify_dict as verify_human
    for i, row in enumerate(rows):
        exp = hashlib.sha256(json.dumps(_canon(row), sort_keys=True,
                                        ensure_ascii=False).encode("utf-8")).hexdigest()
        if row.get("record_hash") != exp:
            bad.append({"row": i, "error": "record_hash_mismatch"})
        if str(row.get("prev_hash") or "") != prev:
            bad.append({"row": i, "error": "prev_hash_mismatch"})
        prev = row.get("record_hash") or ""
        if row.get("signature"):
            signed_n += 1
            if not (verify_dict(row, row.get("signature")) or verify_human(row, row.get("signature"))):
                bad.append({"row": i, "error": "signature_invalid"})
        ts = row.get("trusted_timestamp") or {}
        if ts:
            timestamps_n += 1
            tv = verify_timestamp(str(row.get("record_hash") or ""), ts)
            if not tv.get("ok"):
                bad.append({"row": i, "error": "timestamp_invalid"})
    return {"schema": "dgtf.trace_verify.v1", "n": len(rows),
            "signed": signed_n, "timestamps": timestamps_n,
            "ok": not bad, "errors": bad[:20]}


def verify_artifacts(rows=None) -> dict:
    p = ROOT / "docs" / "human_signoff_ledger.json"
    if rows is None:
        rows = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else []
    out = []
    for row in rows:
        tr = row.get("artifact_trace") or {}
        if not tr.get("md_sha256"):
            out.append({"run_id": row.get("run_id"), "ok": None, "reason": "no_trace"}); continue
        md = ROOT / "outputs" / str(tr.get("md") or "")
        pk = ROOT / "outputs" / str(tr.get("packed") or "")
        ok = md.is_file() and pk.is_file()
        if ok:
            ok = hashlib.sha256(md.read_bytes()).hexdigest() == tr.get("md_sha256") and \
                 hashlib.sha256(pk.read_bytes()).hexdigest() == tr.get("packed_sha256")
        out.append({"run_id": row.get("run_id"), "ok": ok})
    return {"schema": "dgtf.trace_artifacts.v1", "rows": out,
            "ok": all(x.get("ok") is not False for x in out)}
