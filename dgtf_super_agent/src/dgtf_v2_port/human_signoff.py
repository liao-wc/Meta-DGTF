# -*- coding: utf-8 -*-
"""人类签署：请求/签署/查询 + 待签署/已签署分类落盘。"""
from __future__ import annotations
import hashlib, json, re
from datetime import datetime
from pathlib import Path

LABELS = ("solved", "partial", "unsolved", "rejected")
LEDGER = Path("docs/human_signoff_ledger.json")
PENDING_DIR = Path("docs/human_signoff_pending")
SIGNED_DIR = Path("docs/human_signoff_signed")


def _safe(x: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", str(x or "unknown"))[:120] or "unknown"


def _answer(pack: dict) -> str:
    p = pack if isinstance(pack, dict) else {}
    # 依次尝试；answer_summary 可能只有空字符串，不能因此遮蔽 standalone_answer。
    for key in ("answer_summary", "standalone_answer", "answer"):
        answer = p.get(key)
        if isinstance(answer, dict):
            answer = answer.get("answer") or answer.get("content") or answer.get("text")
        text = str(answer or "").strip()
        if text:
            return text
    return ""


def _json_file(path):
    try:
        p = Path(path)
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    except Exception:  # noqa: BLE001
        return {}


def _combined_modules(pack: dict) -> dict:
    p = pack if isinstance(pack, dict) else {}
    rules = p.get("external_validation") or {}
    q = str(p.get("question") or "")
    rid = str(p.get("id") or "")
    ai = {"status": "not_run", "note": "该产物未进入AI双评批次"}
    try:
        _direct_ai = rules.get("ai") if isinstance(rules, dict) else None
        if isinstance(_direct_ai, dict) and (_direct_ai.get("dsh") or _direct_ai.get("qwen")):
            ai = {"status": rules.get("status"), "authority": rules.get("authority"),
                  "ai": _direct_ai}
        val = _json_file("docs/external_validation_latest.json")
        for r in val.get("rows") or []:
            if str(r.get("case_id") or "") == rid:
                ai = {"status": r.get("status"), "authority": r.get("authority"),
                      "ai": r.get("ai") or {}}
                break
    except Exception:  # noqa: BLE001
        pass
    bench = {"status": "not_matched", "note": "该产物未匹配到基准记录"}
    try:
        _bv = (rules.get("benchmark") if isinstance(rules, dict) else None)
        if not isinstance(_bv, dict):
            _bv = None
        if isinstance(_bv, dict):
            bench = {"status": "external_reference", "source": _bv.get("source"),
                     "n": _bv.get("n"), "pass": _bv.get("pass"),
                     "strict_pass": _bv.get("strict_pass"),
                     "note": "外部基准结果；需人类签署确认"}
        else:
            for line in Path("docs/external_benchmark_auto.jsonl").read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                r = json.loads(line)
                if str(r.get("question") or "") == q:
                    bench = {"status": "ready", "verdict": r.get("verdict"),
                             "source": r.get("source"), "mode": r.get("mode")}
                    break
    except Exception:  # noqa: BLE001
        pass
    return {"rules": rules, "ai": ai, "benchmark": bench}


def make_request(pack: dict, pending_dir=PENDING_DIR, persist: bool = True) -> dict:
    p = pack if isinstance(pack, dict) else {}
    text = _answer(p)
    h = hashlib.sha256((str(p.get("id") or "") + "\n" + text).encode("utf-8")).hexdigest()[:16]
    _items = []
    for _it in (p.get("items") or []):
        if not isinstance(_it, dict):
            continue
        _items.append({
            "question": str(_it.get("question") or "")[:500],
            "answer_excerpt": str(_it.get("answer_summary") or _it.get("answer_excerpt") or "")[:800],
            "reference": str(_it.get("reference") or "")[:200],
            "verdict": str(_it.get("verdict") or ""),
            "strict_pass": bool(_it.get("strict_pass")),
            "source_url": str(_it.get("source_url") or "")[:500],
        })
    _asum = p.get("answer_summary") if isinstance(p.get("answer_summary"), dict) else {}
    req = {"schema": "dgtf.human_signoff_request.v1", "run_id": p.get("id"),
           "answer_sha": h, "question": p.get("question"),
           "answer_excerpt": text[:800],
           "answer_summary": dict(_asum),
           "answer_source": str(_asum.get("answer_source") or p.get("answer_source") or ""),
           "answer_status": str(_asum.get("answer_status") or p.get("answer_status") or ""),
           "answer_quality": str(_asum.get("answer_quality") or p.get("answer_quality") or ""),
           "answer_contract": _asum.get("answer_contract") or {},
           "answer_hierarchy": p.get("answer_hierarchy") or {},
           "route": p.get("route") or [],
           "solve_decision": p.get("solve_decision") or {},
           "items": _items,
           "external_validation": p.get("external_validation") or {},
           "artifact_trace": p.get("artifact_trace") or {},
           "external_validation_modules": _combined_modules(p),
           "output_mode": p.get("output_mode") or "",
           "allowed_labels": list(LABELS),
           "authority": "human_signoff", "status": "pending"}
    if persist and req.get("run_id"):
        d = Path(pending_dir); d.mkdir(parents=True, exist_ok=True)
        (d / (_safe(str(req["run_id"])) + ".json")).write_text(
            json.dumps(req, ensure_ascii=False, indent=2), encoding="utf-8")
    return req


def sign(request: dict, reviewer: str, label: str, comment: str = "",
         ledger_path=LEDGER, pending_dir=PENDING_DIR, signed_dir=SIGNED_DIR,
         password: str = "", key_path=None, key_dir=None) -> dict:
    if not str(reviewer or "").strip():
        raise ValueError("reviewer_required")
    if str(label) not in LABELS:
        raise ValueError("invalid_label")
    try:
        from dgtf_super_agent.src.dgtf_v2_port.users import enforcement_enabled, is_active_reviewer
        if enforcement_enabled() and not is_active_reviewer(str(reviewer)):
            raise ValueError("reviewer_not_registered")
    except ValueError:
        raise
    except Exception:
        pass
    if not str(password or ""):
        raise ValueError("password_required")
    path = Path(ledger_path); path.parent.mkdir(parents=True, exist_ok=True)
    ledger = []
    if path.is_file():
        try:
            ledger = json.loads(path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            ledger = []
    row = {"schema": "dgtf.human_signoff.v1", "run_id": request.get("run_id"),
           "answer_sha": request.get("answer_sha"), "answer_excerpt": request.get("answer_excerpt") or "",
           "answer_summary": request.get("answer_summary") or {},
           "answer_source": request.get("answer_source") or "",
           "answer_status": request.get("answer_status") or "",
           "answer_quality": request.get("answer_quality") or "",
           "answer_contract": request.get("answer_contract") or {},
           "answer_hierarchy": request.get("answer_hierarchy") or {},
           "route": request.get("route") or [],
           "solve_decision": request.get("solve_decision") or {},
           "items": request.get("items") or [],
           "reviewer": str(reviewer),
           "label": str(label), "comment": str(comment or ""),
           "signed_at": datetime.now().isoformat(timespec="seconds"),
           "artifact_trace": request.get("artifact_trace") or {},
           "final_acceptance_packet_sha": request.get("final_acceptance_packet_sha") or "",
           "final_acceptance_status": request.get("final_acceptance_status") or "",
           "human_quality": {"solved": "human_verified", "partial": "human_partial",
                             "unsolved": "human_unsolved", "rejected": "human_rejected"}.get(str(label), "human_signed"),
           "human_ready": str(label) == "solved",
           "authority": "human_signoff", "status": "signed",
           "signer_type": "human"}
    row["prev_hash"] = str((ledger[-1].get("record_hash") if ledger else "") or "")
    _canon = {k: v for k, v in row.items() if k != "record_hash"}
    row["record_hash"] = hashlib.sha256(json.dumps(_canon, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    try:
        from dgtf_super_agent.src.dgtf_v2_port.timestamp_anchor import anchor as _ts_anchor, load_config as _ts_cfg
        _cfg = _ts_cfg()
        _prov = str(__import__("os").environ.get("DGTF_TSA_PROVIDER") or _cfg.get("provider") or "mock")
        _url = str(__import__("os").environ.get("DGTF_TSA_URL") or _cfg.get("tsa_url") or "")
        row["trusted_timestamp"] = _ts_anchor(row["record_hash"], provider=_prov, tsa_url=_url)
    except Exception:  # noqa: BLE001
        row["trusted_timestamp"] = {"status": "failed", "trusted": False}
    try:
        from dgtf_super_agent.src.dgtf_v2_port.human_crypto import sign_dict_human as _sign_human, reviewer_path as _rpath
        _kp = key_path or _rpath(str(reviewer), key_dir)
        row["signature"] = _sign_human(row, password, path=_kp)
    except ValueError:
        raise
    except Exception:  # noqa: BLE001
        raise ValueError("sign_failed")
    ledger.append(row)
    path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    # 分类落盘：pending -> signed
    pd = Path(pending_dir); sd = Path(signed_dir); sd.mkdir(parents=True, exist_ok=True)
    src = pd / (_safe(str(request.get("run_id"))) + ".json")
    if src.is_file():
        src.unlink()
    _ts = row.get("trusted_timestamp") or {}
    _ts_summary = {k: _ts.get(k) for k in ("status", "trusted", "provider", "timestamp_utc",
                                           "tsa_url", "chain_ok", "note") if k in _ts}
    _sig = dict(row.get("signature") or {})
    signed = dict(request); signed.update({"status": "signed", "reviewer": str(reviewer),
                                           "label": str(label), "comment": str(comment or ""),
                                           "signed_at": row["signed_at"],
                                           "trusted_timestamp": _ts_summary,
                                           "signature": {k: _sig.get(k) for k in ("alg", "key_id", "reviewer_hash") if k in _sig},
                                           "artifact_trace": row.get("artifact_trace") or {},
                                           "human_quality": row.get("human_quality"),
                                           "human_ready": row.get("human_ready"),
                                           "record_hash": row.get("record_hash")})
    (sd / (_safe(str(request.get("run_id"))) + ".json")).write_text(
        json.dumps(signed, ensure_ascii=False, indent=2), encoding="utf-8")
    return row


def list_requests(pending_dir=PENDING_DIR, signed_dir=SIGNED_DIR) -> dict:
    def _load(d):
        out = []
        p = Path(d)
        if p.is_dir():
            for f in sorted(p.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
                try: out.append(json.loads(f.read_text(encoding="utf-8")))
                except Exception:  # noqa: BLE001
                    pass
        return out
    return {"pending": _load(pending_dir), "signed": _load(signed_dir)}


def lookup(run_id: str, ledger_path=LEDGER) -> dict | None:
    path = Path(ledger_path)
    if not path.is_file():
        return None
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None
    for r in reversed(rows if isinstance(rows, list) else []):
        if r.get("run_id") == run_id:
            return r
    return None
