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


def _content_sha(question, excerpt) -> str:
    """同一问题 + 同一答案正文的稳定指纹（**不含 run_id**）。

    用途：签核去重。answer_sha 里含 run_id，同题同答每跑一次都不同 ——
    拿它去重会得到「跑 90 次 → 90 个待签核」。本指纹只认内容。
    """
    return hashlib.sha256(
        (str(question or "") + "\n" + str(excerpt or "")).encode("utf-8")
    ).hexdigest()[:16]


_IDX_CACHE: dict = {}


def _index_dir(d, field: str = "content_sha") -> dict:
    """扫目录得到 {内容指纹: 最新一条记录}。历史记录无 content_sha 时现算。

    以目录 mtime 作缓存签名：新增/删除文件会变；签核动作正好是
    「删 pending + 增 signed」，所以缓存不会读到过期状态。
    """
    p = Path(d)
    if not p.is_dir():
        return {}
    try:
        sig = p.stat().st_mtime_ns
    except Exception:  # noqa: BLE001
        sig = 0
    cached = _IDX_CACHE.get(str(p))
    if cached and cached[0] == sig:
        return cached[1]
    rows = []
    for f in p.glob("*.json"):
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        k = r.get(field) or _content_sha(r.get("question"), r.get("answer_excerpt"))
        try:
            mt = f.stat().st_mtime
        except Exception:  # noqa: BLE001
            mt = 0.0
        rows.append((mt, k, r))
    out = {}
    for _mt, k, r in sorted(rows, key=lambda x: x[0]):
        out[k] = r
    _IDX_CACHE[str(p)] = (sig, out)
    return out


def _q_sha(question) -> str:
    """问题指纹。用于「同题只保留最新一条待签」的收敛。"""
    return hashlib.sha256(str(question or "").encode("utf-8")).hexdigest()[:16]


def _index_by_question(d) -> dict:
    """{问题指纹: [记录...]}，按文件 mtime 升序。"""
    p = Path(d)
    out: dict = {}
    if not p.is_dir():
        return out
    try:
        sig = p.stat().st_mtime_ns
    except Exception:  # noqa: BLE001
        sig = 0
    cached = _IDX_CACHE.get("q:" + str(p))
    if cached and cached[0] == sig:
        return cached[1]
    rows = []
    for f in p.glob("*.json"):
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        try:
            mt = f.stat().st_mtime
        except Exception:  # noqa: BLE001
            mt = 0.0
        rows.append((mt, _q_sha(r.get("question")), r, f))
    for _mt, k, r, f in sorted(rows, key=lambda x: x[0]):
        r["_file"] = f
        out.setdefault(k, []).append(r)
    _IDX_CACHE["q:" + str(p)] = (sig, out)
    return out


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


def gate(pack: dict, require_pass: bool | None = None) -> dict:
    """判定产物是否应进入待签署库（纯函数，不改盘）。

    ★ [V2.4.23] 把「空答案 / guardian 未完成 / 可签」的判定从引擎内联
      if/elif 收成一处纯函数，并在写 packed 之前调用一次落盘
      （result["signoff_decision"]），让产物本身说清「为什么进/没进待签署库」。
    """
    p = pack if isinstance(pack, dict) else {}
    if not _answer(p).strip():
        return {"decision": "no_answer_not_signable"}
    ev = p.get("external_validation") or {}
    g = ev.get("guardian") or {}
    status = str(g.get("status") or "")
    if require_pass is None:
        try:
            from dgtf_v2.external_config import load as _ext_load
            require_pass = bool((_ext_load().get("guardian") or {})
                                .get("require_pass_for_signoff"))
        except Exception:  # noqa: BLE001
            require_pass = False
    g_ok = (status in ("pass", "partial", "fail")
            and (not require_pass or status == "pass"))
    if ev.get("external_validation_completed") and g_ok:
        return {"decision": "eligible", "guardian_status": status}
    return {"decision": "external_guardian_not_completed",
            "guardian_status": status}


def make_request(pack: dict, pending_dir=PENDING_DIR, persist: bool = True,
                 signed_dir=SIGNED_DIR) -> dict:
    p = pack if isinstance(pack, dict) else {}
    text = _answer(p)
    # ★ [V2.4.21] 没有答案正文就没有可签署的结论：不落盘、不污染待签署库。
    if not text.strip():
        return {"skipped": "no_answer_not_signable", "run_id": p.get("id")}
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
    _excerpt = text[:800]
    _csha = _content_sha(p.get("question"), _excerpt)
    req = {"schema": "dgtf.human_signoff_request.v1", "run_id": p.get("id"),
           "answer_sha": h, "content_sha": _csha, "question": p.get("question"),
           "answer_excerpt": _excerpt,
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
        # ★ 去重：同一份答案只请求签核一次。
        #   已签为 solved/partial ⇒ 复用结论，不再打扰人；
        #   正在 pending ⇒ 复用同一条，不重复落盘。
        #   rejected/unsolved 不豁免：上次被否，这次改了就该重新审。
        _signed_hit = _index_dir(signed_dir).get(_csha)
        if _signed_hit and str(_signed_hit.get("label") or "") in ("solved", "partial"):
            req["skipped"] = "already_signed"
            req["existing_run_id"] = _signed_hit.get("run_id")
            req["existing_label"] = _signed_hit.get("label")
            return req
        _pend_hit = _index_dir(pending_dir).get(_csha)
        if _pend_hit:
            req["skipped"] = "already_pending"
            req["existing_run_id"] = _pend_hit.get("run_id")
            return req
        d = Path(pending_dir); d.mkdir(parents=True, exist_ok=True)
        # ★ 同题收敛：旧版本移入 superseded/ 留痕，pending 只留最新一条。
        #   不删 —— 历史答案仍是审计材料，只是不再占用「待办」位置。
        _qk = _q_sha(req.get("question"))
        _old = _index_by_question(d).get(_qk) or []
        _superseded = []
        if _old:
            _sup = d / "superseded"
            for _r in _old:
                _f = _r.get("_file")
                if not isinstance(_f, Path) or not _f.is_file():
                    continue
                try:
                    _sup.mkdir(parents=True, exist_ok=True)
                    _f.replace(_sup / _f.name)
                    _superseded.append(str(_r.get("run_id") or _f.stem))
                except Exception:  # noqa: BLE001
                    continue
            _IDX_CACHE.pop(str(d), None)
            _IDX_CACHE.pop("q:" + str(d), None)
        if _superseded:
            req["superseded_run_ids"] = _superseded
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
        from dgtf_v2.users import enforcement_enabled, is_active_reviewer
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
        from dgtf_v2.timestamp_anchor import anchor as _ts_anchor, load_config as _ts_cfg
        _cfg = _ts_cfg()
        _prov = str(__import__("os").environ.get("DGTF_TSA_PROVIDER") or _cfg.get("provider") or "mock")
        _url = str(__import__("os").environ.get("DGTF_TSA_URL") or _cfg.get("tsa_url") or "")
        row["trusted_timestamp"] = _ts_anchor(row["record_hash"], provider=_prov, tsa_url=_url)
    except Exception:  # noqa: BLE001
        row["trusted_timestamp"] = {"status": "failed", "trusted": False}
    try:
        from dgtf_v2.human_crypto import sign_dict_human as _sign_human, reviewer_path as _rpath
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
