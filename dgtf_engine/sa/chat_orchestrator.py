# -*- coding: utf-8 -*-
"""SA direct chat orchestration: remote-first with local fallback in parallel.

Pure chat questions (no tools/write intent) should not depend on a single
backend. We race a remote worker and a local worker, prefer a valid remote
answer, and fall back to local when remote is unavailable/slow. Tool tasks are
left to the DSH agent (which can actually execute tools).
"""
from __future__ import annotations
import concurrent.futures as cf
import re
import time

from dgtf_engine.sa import backend_dispatch as bd
from dgtf_engine.sa.backend_impls import build_registry


_BAD_MARKERS = ("dsh 执行失败", "traceback", "无法回答", "抱歉，我不能",
                "作为ai", "模型不可用", "all_chat_workers_failed",
                "error:", "timeout", "超时未", "no_backend")


def answer_quality(question: str, answer: str) -> tuple:
    """Return (ok, reason). Reject empty/error/echo/repetitive answers."""
    q = str(question or "").strip()
    a = str(answer or "").strip()
    if not a:
        return False, "empty"
    if len(a) < 2:
        return False, "too_short"
    low = a.lower()
    for m in _BAD_MARKERS:
        if m in low:
            return False, "error_marker:" + m
    qn = "".join(q.split()).lower()
    an = "".join(a.split()).lower()
    if qn and (an == qn or (len(an) <= len(qn) + 2 and qn in an)):
        return False, "question_echo"
    if len(a) >= 24:
        uniq = len(set(a))
        if uniq / float(len(a)) < 0.12:
            return False, "repetitive"
    rel, rel_why = answer_relevance(q, a)
    if not rel:
        return False, rel_why
    return True, "ok"


_EN_STOP = {"what", "why", "how", "the", "and", "for", "with", "you",
           "your", "can", "does", "this", "that", "are", "is", "please",
           "tell", "explain", "about", "from", "have", "would", "could"}


def _quoted_anchors(q: str) -> list:
    out = []
    for pat in (r'"([^"]{2,80})"', r'“([^”]{2,80})”',
                r'`([^`]{2,80})`', r"'([^']{2,80})'"):
        out.extend(re.findall(pat, q))
    return [x.strip() for x in out if x.strip()]


def answer_relevance(question: str, answer: str) -> tuple:
    """Cheap semantic guard: quoted entities / expected number / EN terms.

    Conservative by design: only rejects when the question carries explicit
    anchors and the answer ignores all of them.
    """
    q = str(question or "")
    a = str(answer or "")
    qquoted = _quoted_anchors(q)
    if qquoted:
        for anchor in qquoted:
            if anchor.lower() in a.lower():
                return True, "quoted_anchor_hit"
        return False, "missing_quoted_anchor:" + qquoted[0][:40]
    if re.search(r"\d", q) and any(k in q for k in
                                    ("等于", "多少", "几", "计算", "+ ", "+=")):
        if not re.search(r"\d", a):
            return False, "expected_number"
        return True, "number_ok"
    ens = [w.lower() for w in re.findall(r"[A-Za-z][A-Za-z0-9_]{3,}", q)
           if w.lower() not in _EN_STOP]
    if len(ens) >= 2:
        hits = sum(1 for w in set(ens) if w in a.lower())
        if hits == 0:
            # 中文翻译式回答可以合理覆盖英文问题，不因缺英文原词误杀。
            if re.search(r"[\u4e00-\u9fff]", a):
                return True, "translated_ok"
            return False, "missing_en_terms:" + ",".join(sorted(set(ens))[:4])
    return True, "ok"


def _valid(res, question: str = "") -> bool:
    return (bool((res or {}).get("ok"))
            and answer_quality(question, (res or {}).get("answer") or "")[0])


def run_direct_chat(text: str, history=None, timeout: float = 25.0) -> dict:
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "error": "text_required"}
    _mem = maybe_remember(t)
    if _mem is not None:
        return _mem
    if bd.needs_tools(t) or bd.write_intent(t):
        return {"ok": False, "reason": "tool_task", "backend": ""}
    _cached = _cache_get(t)
    if _cached:
        return {"ok": True, "answer": _cached.get("answer"),
                "backend": "cache", "cached": True,
                "workers": [{"worker": "cache", "ok": True,
                             "backend": "cache", "ms": 0}],
                "attempts": [], "plan_chain": ["cache"],
                "elapsed_ms": 0, "quality": "cache_hit"}
    timeout = max(5.0, min(60.0, float(timeout or 25.0)))
    # 长问题常需要更长的生成时间；否则 remote 恰好在 20s 超时，
    # 用户会看到 DSH 兜底后的错误。动态放宽预算。
    _long_q = len(t) >= 80
    if _long_q:
        timeout = max(timeout, 45.0)
    _deadline = time.time() + timeout
    _backend_timeout = 40.0 if _long_q else min(20.0, timeout)
    reg = build_registry({})
    # 长期记忆注入：只做背景，不作为答案；无命中不注入。带 TTL 缓存。
    _mem_block = _mem_cached(t)
    ctx = {"budget_mode": "balanced", "skip_balance_probe": True,
           "backend_timeout_s": _backend_timeout, "allow_relay": True,
           "history": list(history or [])[-8:],
           "system_extra": _mem_block}
    p = bd.plan(t, ctx, reg)
    chain = list(p.get("chain") or [])
    local_names = [n for n in chain
                   if n in ("local_hybrid", "mission", "local")]
    # 纯聊天链会主动排除 mission/local（避免把“你好”答成巡检报告）；
    # 但 remote 失败时仍需一个本地兜底 —— 优先本地对话模型 local_hybrid。
    if not local_names:
        try:
            for _cand in ("local_hybrid", "local"):
                if reg.get(_cand) is not None:
                    local_names = [_cand]
                    break
        except Exception:
            local_names = []
    local_chain = local_names[:1]
    remote_plan = {"chain": ["remote"] if "remote" in chain else [],
                   "reasons": ["chat direct: remote first"],
                   "unavailable": p.get("unavailable") or [],
                   "chosen": "remote" if "remote" in chain else ""}
    local_plan = {"chain": local_chain,
                  "reasons": ["chat direct: local fallback"],
                  "unavailable": [], "chosen": local_chain[0] if local_chain else ""}
    workers = []

    def _remote():
        t0 = time.time()
        r = bd.dispatch(t, ctx, reg, planned=remote_plan)
        r["ms"] = int((time.time() - t0) * 1000)
        return r

    def _local():
        t0 = time.time()
        r = bd.dispatch(t, ctx, reg, planned=local_plan)
        r["ms"] = int((time.time() - t0) * 1000)
        return r

    # 注意：不要用 with ThreadPoolExecutor，否则 remote 成功后上下文退出
    # 会等待仍在跑的本地 worker（实测多等 ~10s）。remote 成功立即返回，
    # 本地 worker 后台继续作为备用；只有 remote 失败才等本地结果。
    ex = cf.ThreadPoolExecutor(max_workers=2)
    fr = ex.submit(_remote)
    # 短对话 remote 通常秒回：不预先启动本地 worker（省 CPU/本地模型）。
    # 长问题才并行；本地仅作为 remote 失败后的兜底。
    fl = ex.submit(_local) if (local_chain and len(t) >= 32) else None
    try:
        rr = fr.result(timeout=timeout)
    except Exception as exc:  # noqa: BLE001
        rr = {"ok": False, "backend": "remote",
              "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}
    _rq, _rwhy = answer_quality(t, rr.get("answer") or "")
    workers.append({"worker": "remote", "ok": bool(rr.get("ok")),
                    "backend": rr.get("backend"), "ms": rr.get("ms"),
                    "quality": _rwhy})
    if _rq:
        _ans0 = str(rr.get("answer") or "")
        if len(_ans0) >= 140 or len(t) >= 50:
            try:
                _sc_ok = _answer_self_check(t, _ans0)
            except Exception:  # noqa: BLE001
                _sc_ok = True
            workers.append({"worker": "self_check", "ok": bool(_sc_ok),
                            "backend": "remote"})
            if not _sc_ok and time.time() < _deadline - 8:
                try:
                    rr2 = _remote()
                except Exception:  # noqa: BLE001
                    rr2 = {"ok": False, "backend": "remote"}
                _r2q, _r2why = answer_quality(t, rr2.get("answer") or "")
                workers.append({"worker": "self_check_retry",
                                "ok": bool(rr2.get("ok")),
                                "backend": rr2.get("backend"),
                                "ms": rr2.get("ms"),
                                "quality": _r2why})
                if _r2q:
                    rr = rr2
                    _ans0 = str(rr2.get("answer") or "")
        ex.shutdown(wait=False, cancel_futures=True)
        _result = {"ok": True, "answer": _ans0,
                   "backend": "remote", "workers": workers,
                   "attempts": rr.get("attempts") or [],
                   "plan_chain": chain, "elapsed_ms": rr.get("ms"),
                   "quality": _rwhy}
        try:
            _cache_put(t, _result)
        except Exception:
            pass
        return _result
    # remote 有响应但质量不合格：立即重试一次（空答/跑题/错误串通常可恢复）。
    if rr.get("ok") and time.time() < _deadline - 5:
        try:
            rr2 = _remote()
        except Exception:  # noqa: BLE001
            rr2 = {"ok": False, "backend": "remote"}
        _r2q, _r2why = answer_quality(t, rr2.get("answer") or "")
        workers.append({"worker": "remote_retry", "ok": bool(rr2.get("ok")),
                        "backend": rr2.get("backend"), "ms": rr2.get("ms"),
                        "quality": _r2why})
        if _r2q:
            ex.shutdown(wait=False, cancel_futures=True)
            return {"ok": True, "answer": str(rr2.get("answer") or ""),
                    "backend": "remote", "workers": workers,
                    "attempts": rr2.get("attempts") or [],
                    "plan_chain": chain, "elapsed_ms": rr2.get("ms"),
                    "quality": _r2why}
        rr = rr2
    lr = {"ok": False, "backend": ""}
    if fl is None and local_chain:
        try:
            fl = ex.submit(_local)
        except Exception:
            fl = None
    if fl is not None:
        try:
            # 本地兜底只给短窗口；remote 失败时尽快进入 DSH，
            # 避免“等本地 worker 43s 再回退”造成无响应体验。
            _lwait = min(10.0, max(3.0, timeout * 0.2))
            lr = fl.result(timeout=_lwait)
        except Exception as exc:  # noqa: BLE001
            lr = {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:160])}
    ex.shutdown(wait=False, cancel_futures=True)
    _lq, _lwhy = answer_quality(t, lr.get("answer") or "")
    workers.append({"worker": "local", "ok": bool(lr.get("ok")),
                    "backend": lr.get("backend"), "ms": lr.get("ms"),
                    "quality": _lwhy})
    if _lq:
        return {"ok": True, "answer": str(lr.get("answer") or ""),
                "backend": lr.get("backend") or "local",
                "workers": workers, "attempts": lr.get("attempts") or [],
                "plan_chain": chain, "elapsed_ms": lr.get("ms"),
                "quality": _lwhy}
    return {"ok": False, "error": "all_chat_workers_failed",
            "quality_reasons": {"remote": _rwhy, "local": _lwhy},
            "workers": workers, "plan_chain": chain}

_ROOT = None


def _root() -> "Path":
    from pathlib import Path
    globals()["_ROOT"] = Path(__file__).resolve().parents[2]
    return globals()["_ROOT"]


def _safe_path(raw: str):
    from pathlib import Path
    root = _root().resolve()
    p = (root / str(raw or "").strip().strip('"\'')).resolve()
    try:
        p.relative_to(root)
    except Exception:
        return None
    return p


_READ_VERB = r"(读取|查看|打开|看看|读一下)"
_FILE_RE = r"([\w./\\-]+\.(?:md|py|json|txt|yaml|yml|toml|ini|cfg|log|js|ts|css|html))"


def _split_multi_task(text: str):
    import re
    t = str(text or "").strip()
    if not t:
        return []
    if ("创建产品" in t or "需求：" in t or "需求:" in t
            or "验收标准：" in t or "验收标准:" in t):
        return []
    parts = [x.strip() for x in re.split(
        r"(?:，\s*)?(?:然后|接着|并且|另外)|；|;|\n", t) if x.strip()]
    return parts if len(parts) >= 2 else []


def _try_local_task_impl(text: str, _depth: int = 0) -> dict:
    """Fast, safe local tool fallback for simple read-only tasks."""
    import re
    t = str(text or "").strip()
    if not t:
        return None
    if _depth == 0:
        _parts = _split_multi_task(t)
        if _parts:
            import concurrent.futures as _cf
            def _one(_p):
                return try_local_task(_p, _depth=1)
            try:
                with _cf.ThreadPoolExecutor(max_workers=min(3, len(_parts))) as _ex:
                    _rs = list(_ex.map(_one, _parts[:3]))
                if _rs and all(r and r.get("ok") for r in _rs):
                    _ans = "\n".join(
                        "%d) %s" % (i + 1, str(r.get("answer") or "").strip())
                        for i, r in enumerate(_rs))
                    return {"ok": True, "answer": _ans,
                            "backend": "local_multi",
                            "detail": "multi_step_parallel",
                            "parts": list(_parts[:3])}
            except Exception:
                pass
    _py = _safe_python_print(t)
    if _py is not None:
        return _py
    _grt = _goal_run_task(t)
    if _grt is not None:
        return _grt
    _mat = _multi_agent_task(t)
    if _mat is not None:
        return _mat
    _ent = _engineering_task(t)
    if _ent is not None:
        return _ent
    _tct = _tool_catalog_task(t)
    if _tct is not None:
        return _tct
    _aat = _agent_audit_task(t)
    if _aat is not None:
        return _aat
    _rst = _routing_stats_task(t)
    if _rst is not None:
        return _rst
    _lgt = _long_task_task(t)
    if _lgt is not None:
        return _lgt
    _ags = _agent_sessions_task(t)
    if _ags is not None:
        return _ags
    _agt = _agent_loop_task(t)
    if _agt is not None:
        return _agt
    _t3x = _today_three_execute_task(t)
    if _t3x is not None:
        return _t3x
    _bp = _daily_brief_push_task(t)
    if _bp is not None:
        return _bp
    _tr = _trend_repair_task(t)
    if _tr is not None:
        return _tr
    _td = _template_delivery_task(t)
    if _td is not None:
        return _td
    _t3 = _today_three_task(t)
    if _t3 is not None:
        return _t3
    _dbt = _daily_brief_time_task(t)
    if _dbt is not None:
        return _dbt
    _pchk = _project_check_task(t)
    if _pchk is not None:
        return _pchk
    _ph = _portfolio_history_task(t)
    if _ph is not None:
        return _ph
    _ts = _template_scaffold_task(t)
    if _ts is not None:
        return _ts
    _ppol = _proposal_policy_task(t)
    if _ppol is not None:
        return _ppol
    _sdb = _sa_daily_brief_task(t)
    if _sdb is not None:
        return _sdb
    _pf = _portfolio_task(t)
    if _pf is not None:
        return _pf
    _tpl = _template_index_task(t)
    if _tpl is not None:
        return _tpl
    _pex = _proposal_execute_task(t)
    if _pex is not None:
        return _pex
    _pmt = _project_memory_task(t)
    if _pmt is not None:
        return _pmt
    _pst = _proactive_scan_task(t)
    if _pst is not None:
        return _pst
    _sph = _self_release_policy_history_task(t)
    if _sph is not None:
        return _sph
    _spl = _self_release_policy_task(t)
    if _spl is not None:
        return _spl
    _sdr = _self_release_drill_task(t)
    if _sdr is not None:
        return _sdr
    _sdf = _self_release_diff_task(t)
    if _sdf is not None:
        return _sdf
    _shs = _self_release_history_task(t)
    if _shs is not None:
        return _shs
    _snl = _self_release_snapshots_task(t)
    if _snl is not None:
        return _snl
    _srb = _self_release_rollback_task(t)
    if _srb is not None:
        return _srb
    _srr = _self_release_request_task(t)
    if _srr is not None:
        return _srr
    _srs = _self_release_status_task(t)
    if _srs is not None:
        return _srs
    _hrs = _high_risk_sandbox_task(t)
    if _hrs is not None:
        return _hrs
    _hrr = _high_risk_review_task(t)
    if _hrr is not None:
        return _hrr
    _acd = _autonomy_finalize_due_task(t)
    if _acd is not None:
        return _acd
    _acf = _autonomy_finalize_cooling_task(t)
    if _acf is not None:
        return _acf
    _arv = _autonomy_revoke_task(t)
    if _arv is not None:
        return _arv
    _adb = _autonomy_dashboard_task(t)
    if _adb is not None:
        return _adb
    _bct = _browser_crawl_task(t)
    if _bct is not None:
        return _bct
    _wft = _web_fetch_task(t)
    if _wft is not None:
        return _wft
    _wrt = _web_research_task(t)
    if _wrt is not None:
        return _wrt
    _ra = _research_answer_task(t)
    if _ra is not None:
        return _ra
    _tr = _tech_research_task(t)
    if _tr is not None:
        return _tr
    _fr = _failure_review_task(t)
    if _fr is not None:
        return _fr
    _frp = _failure_repair_task(t)
    if _frp is not None:
        return _frp
    _dga = _dependency_auto_install_task(t)
    if _dga is not None:
        return _dga
    _dgc = _dependency_confirm_task(t)
    if _dgc is not None:
        return _dgc
    _dgp = _dependency_proposal_task(t)
    if _dgp is not None:
        return _dgp
    _erp = _ecosystem_repair_task(t)
    if _erp is not None:
        return _erp
    _eco = _ecosystem_task(t)
    if _eco is not None:
        return _eco
    _pic = _product_iteration_confirm_task(t)
    if _pic is not None:
        return _pic
    _pi = _product_iterate_task(t)
    if _pi is not None:
        return _pi
    _ad = _autonomous_delivery_task(t)
    if _ad is not None:
        return _ad
    _ap = _autonomous_product_task(t)
    if _ap is not None:
        return _ap
    _pbc = _product_baseline_confirm_task(t)
    if _pbc is not None:
        return _pbc
    _paa = _product_autonomous_accept_task(t)
    if _paa is not None:
        return _paa
    _pfs = _product_final_signoff_task(t)
    if _pfs is not None:
        return _pfs
    _cs = _c_cpp_scaffold_task(t)
    if _cs is not None:
        return _cs
    _cc = _safe_c_cpp_task(t)
    if _cc is not None:
        return _cc
    _dp = _deploy_plan_task(t)
    if _dp is not None:
        return _dp
    _dd = _deploy_dry_run_task(t)
    if _dd is not None:
        return _dd
    _dg = _deploy_gate_task(t)
    if _dg is not None:
        return _dg
    _ep = _external_publish_task(t)
    if _ep is not None:
        return _ep
    _tci = _toolchain_install_task(t)
    if _tci is not None:
        return _tci
    _ms = _multilang_scaffold_task(t)
    if _ms is not None:
        return _ms
    _ml = _safe_multilang_task(t)
    if _ml is not None:
        return _ml
    _pc = _product_create_task(t)
    if _pc is not None:
        return _pc
    _pr = _product_run_task(t)
    if _pr is not None:
        return _pr
    _pv = _product_verify_task(t)
    if _pv is not None:
        return _pv
    _vs = _vite_scaffold_task(t)
    if _vs is not None:
        return _vs
    _vh = _vite_hmr_task(t)
    if _vh is not None:
        return _vh
    _vd = _vite_dev_task(t)
    if _vd is not None:
        return _vd
    _fe = _frontend_scaffold_task(t)
    if _fe is not None:
        return _fe
    _fe2e = _frontend_e2e_task(t)
    if _fe2e is not None:
        return _fe2e
    _table = _safe_table_task(t)
    if _table is not None:
        return _table
    _tail = _safe_tail_task(t)
    if _tail is not None:
        return _tail
    _rng = _safe_read_range_task(t)
    if _rng is not None:
        return _rng
    _ast = _code_outline_task(t)
    if _ast is not None:
        return _ast
    _proj = _project_overview_task(t)
    if _proj is not None:
        return _proj
    _fsmeta = _safe_fs_meta_task(t)
    if _fsmeta is not None:
        return _fsmeta
    _sysinfo = _safe_system_info_task(t)
    if _sysinfo is not None:
        return _sysinfo
    _eng = _safe_engineering_task(t)
    if _eng is not None:
        return _eng
    _cmd = _safe_command_task(t)
    if _cmd is not None:
        return _cmd
    _gen = _safe_generate_file_task(t)
    if _gen is not None:
        return _gen
    _ln = _safe_line_edit_task(t)
    if _ln is not None:
        return _ln
    _fw = _safe_file_write_task(t)
    if _fw is not None:
        return _fw
    _rb = _safe_file_rollback_task(t)
    if _rb is not None:
        return _rb
    _medit = _multi_file_edit_task(t)
    if _medit is not None:
        return _medit
    _edit = _safe_file_edit_task(t)
    if _edit is not None:
        return _edit
    _fs = _safe_fs_stats_task(t)
    if _fs is not None:
        return _fs
    _cs = _code_search_task(t)
    if _cs is not None:
        return _cs
    _jsonw = _safe_json_write_task(t)
    if _jsonw is not None:
        return _jsonw
    _jsonr = _safe_json_read_task(t)
    if _jsonr is not None:
        return _jsonr
    _fops = _safe_file_ops_task(t)
    if _fops is not None:
        return _fops
    _diff = _safe_file_diff_task(t)
    if _diff is not None:
        return _diff
    _multi = _multi_file_summary(t)
    if _multi is not None:
        return _multi
    m = re.search(_READ_VERB + r"\s*" + _FILE_RE, t)
    if m:
        p = _safe_path(m.group(2))
        if p is None or not p.is_file():
            return {"ok": False, "backend": "local_fs",
                    "error": "file_not_found", "path": m.group(2)}
        try:
            data = p.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "backend": "local_fs",
                    "error": "%s: %s" % (type(exc).__name__, str(exc)[:120])}
        lines = data.splitlines()
        # 工具增强 remote：读文件后总结/解释，由 remote 基于真实内容作答。
        if any(k in t for k in ("总结", "概括", "说明", "解释", "分析", "介绍")):
            _ans = _direct_remote_answer(
                "请基于以下文件内容回答用户问题。\n用户问题：" + t
                + "\n\n文件：" + str(p.name) + "\n---文件内容开始---\n"
                + data[:9000] + "\n---文件内容结束---")
            if _ans:
                return {"ok": True, "answer": _ans,
                        "backend": "local_file_remote",
                        "path": str(p.name), "detail": "file_summary"}
        if ("标题" in t or "第一行" in t or "第1行" in t):
            first = next((x.strip() for x in lines if x.strip()), "")
            first = first.lstrip("#").strip() if first.startswith("#") else first
            return {"ok": True, "answer": first,
                    "backend": "local_fs", "path": str(p.name),
                    "detail": "first_nonempty_line"}
        mline = re.search(r"第\s*(\d+)\s*行", t)
        if mline:
            n = int(mline.group(1))
            if 1 <= n <= len(lines):
                return {"ok": True, "answer": lines[n - 1].strip(),
                        "backend": "local_fs", "path": str(p.name),
                        "detail": "line_%d" % n}
            return {"ok": False, "backend": "local_fs",
                    "error": "line_out_of_range"}
        mchars = re.search(r"前\s*(\d+)\s*字", t)
        if mchars:
            n = int(mchars.group(1))
            return {"ok": True, "answer": data[:n].strip(),
                    "backend": "local_fs", "path": str(p.name),
                    "detail": "first_%d_chars" % n}
        if ("行数" in t or "多少行" in t):
            return {"ok": True, "answer": str(len(lines)),
                    "backend": "local_fs", "path": str(p.name),
                    "detail": "line_count"}
        excerpt = data.strip()[:600]
        return {"ok": True, "answer": excerpt or "(空文件)",
                "backend": "local_fs", "path": str(p.name),
                "detail": "excerpt"}
    mdir = re.search(r"(列出|查看|看看)\s*([\w./\\-]+)\s*(目录|文件夹)", t)
    if mdir:
        p = _safe_path(mdir.group(2))
        if p is not None and p.is_dir():
            names = sorted([x.name for x in p.iterdir()])[:40]
            return {"ok": True, "answer": "\n".join(names),
                    "backend": "local_fs", "path": str(p.name),
                    "detail": "list_dir"}
    return None

def _safe_python_print(text: str):
    """Evaluate python -c 'print(<pure arithmetic>)' without a subprocess."""
    import ast as _ast
    import re as _re
    m = _re.search(r"python(?:3)?\s+-c\s+[\"'](.{1,300}?)[\"']", str(text or ""),
                   _re.S)
    if not m:
        return None
    code = m.group(1).strip()
    pm = _re.fullmatch(r"print\s*\((.*)\)\s*;?", code, _re.S)
    if not pm:
        return None
    expr = pm.group(1).strip()
    if not expr or len(expr) > 200:
        return None
    try:
        tree = _ast.parse(expr, mode="eval")
    except Exception:
        return None
    allowed = (_ast.Expression, _ast.BinOp, _ast.UnaryOp, _ast.Constant,
               _ast.Add, _ast.Sub, _ast.Mult, _ast.Div, _ast.FloorDiv,
               _ast.Mod, _ast.Pow, _ast.USub, _ast.UAdd)
    for node in _ast.walk(tree):
        if not isinstance(node, allowed):
            return None
    try:
        val = eval(compile(tree, "<sa-eval>", "eval"), {"__builtins__": {}}, {})
    except Exception:
        return None
    return {"ok": True, "answer": str(val), "backend": "local_exec",
            "detail": "python_print", "expr": expr[:120]}

def _safe_command_task(text: str):
    """Allowlisted local command execution (read-only git, repo python script)."""
    import shlex
    import subprocess
    import sys as _sys
    t = str(text or "").strip()
    m = re.search(r"(?:运行|执行|跑一下)\s*[:：]?\s*[\"']([^\"']{2,300})[\"']", t)
    cmd = m.group(1).strip() if m else ""
    if not cmd:
        mg = re.search(r"(?:运行|执行|跑一下)\s+((?:(?:git|python|pytest)\s+)[^，。；\n]{2,200})", t)
        cmd = mg.group(1).strip() if mg else ""
    # 用户常把“并报告结果/然后总结”接在命令后面：只保留 ASCII 命令部分。
    cmd = re.sub(r"[\u4e00-\u9fff].*$", "", str(cmd or "")).strip()
    if not cmd or any(ch in cmd for ch in (";", "&", "|", ">", "<", "$", "\n")):
        return None
    try:
        argv = shlex.split(cmd, posix=False)
    except Exception:
        return None
    if not argv:
        return None
    argv = [a.strip('"') for a in argv]
    exe = argv[0].lower()
    cwd = str(_root())
    run = None
    if exe == "git" and len(argv) >= 2:
        allowed = {
            "status": ("status",),
            "diff": ("diff", "--stat"),
            "log": ("log", "-1", "--oneline"),
            "rev-parse": ("rev-parse", "HEAD"),
            "branch": ("branch", "--show-current"),
        }
        key = argv[1]
        if key not in allowed:
            return None
        run = ["git"] + list(allowed[key])
    elif exe in ("python", "python3") and len(argv) == 2:
        script = _safe_path(argv[1])
        if script is None or not script.is_file() or script.suffix != ".py":
            return None
        run = [_sys.executable, str(script)]
    elif exe in ("pytest", "py.test"):
        target = None
        flags = []
        for a in argv[1:]:
            if a in ("-q", "-x", "-v", "--maxfail=1", "--tb=short"):
                flags.append(a)
            elif not a.startswith("-") and target is None:
                target = _safe_path(a)
            else:
                return None
        if target is None or not target.exists():
            return None
        run = [_sys.executable, "-m", "pytest", str(target)] + flags
    else:
        return None
    try:
        cp = subprocess.run(run, cwd=cwd, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=15)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "backend": "local_exec",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:120])}
    out = ((cp.stdout or "") + ("\n" + cp.stderr if cp.stderr else "")).strip()
    return {"ok": cp.returncode == 0, "answer": out[:1500] or "(无输出)",
            "backend": "local_exec", "detail": "command",
            "exit_code": cp.returncode, "command": " ".join(run)}

# ★ 效率：记忆检索缓存（短TTL）。重复问题/追问不必反复扫事实库。
_MEM_CACHE = {}
_MEM_TTL = 300.0


def _mem_cached(text: str) -> str:
    import hashlib as _h
    import time as _t
    key = _h.sha1(str(text or "").strip().encode("utf-8")).hexdigest()
    now = _t.time()
    rec = _MEM_CACHE.get(key) or {}
    if rec and now - float(rec.get("t") or 0) < _MEM_TTL:
        return str(rec.get("block") or "")
    block = ""
    try:
        from dgtf_engine.sa import memory_search as _ms
        _mr = _ms.search(text, limit=3)
        _facts = [r for r in (_mr.get("results") or [])
                  if r.get("source") == "fact"
                  and (int(r.get("score") or 0) >= 8
                       or str(r.get("domain") or "") == "user")]
        if _facts:
            _lines = ["- %s: %s" % (r.get("key"), str(r.get("text"))[:220])
                      for r in _facts[:3]]
            block = ("以下是与用户问题可能相关的SA长期记忆，仅作背景参考，"
                     "不要照抄；若与当前问题无关请忽略：\n" + "\n".join(_lines))
    except Exception:  # noqa: BLE001
        block = ""
    _MEM_CACHE[key] = {"t": now, "block": block}
    if len(_MEM_CACHE) > 256:
        for k in sorted(_MEM_CACHE, key=lambda x: _MEM_CACHE[x]["t"])[:128]:
            _MEM_CACHE.pop(k, None)
    return block

_LOCAL_EXEC_RE = re.compile(
    r"python3?\s+-c\s+[\"'].*?print\s*\("
    r"|(?:运行|执行|跑一下).*(?:git\s+(?:status|diff|log|rev-parse|branch))"
    r"|(?:运行|执行|跑一下).*(?:pytest|py\.test)\s"
    r"|运行测试.*\.py"
    r"|(?:运行|执行|跑一下).*[\w./-]+\.py"
    r"|(?:统计|数一下|计算|有多少).*(?:文件|个数|数量)"
    r"|最新.*(?:文件|md|json|py|txt)"
    r"|(?:查找|找出|搜索)\s*[：:]?\s*[\"']?[\w./\-]+\.(?:md|py|json|txt|yaml|yml)"
    r"|(?:搜索|查找|找出|定位|grep)\s*[：:]?\s*[\"']?[A-Za-z_][\w\.]{2,80}"
    r"|(?:改成|改为|替换为|替换成).*[\w./\-]+\.(?:md|py|json|txt|yaml|yml|js|ts|css|html)"
    r"|(?:回滚|撤销|恢复).*[\w./\-]+\.(?:md|py|json|txt|yaml|yml|js|ts|css|html)"
    r"|(?:内存|CPU|处理器|磁盘|硬盘|进程数|多少进程|现在几点|当前时间|今天几号)"
    r"|(?:新建|创建|追加).*[\w./\-]+\.(?:md|txt|json|py|yaml|yml|toml|cfg|log|csv)"
    r"|第\s*\d+\s*行.*(?:改成|改为|替换|插入|添加).*\.(?:md|py|json|txt|yaml|yml|js|ts|css|html)"
    r"|(?:写|生成|起草|撰写|整理).*(?:保存|写入|写到|保存到|新建|输出到).*\.(?:md|txt|json|py|yaml|yml|csv)"
    r"|(?:比较|对比|差异|区别|diff).*\.(?:md|py|json|txt|yaml|yml|js|ts|css|html|csv).*\.(?:md|py|json|txt|yaml|yml|js|ts|css|html|csv)"
    r"|(?:复制|拷贝|copy|重命名|改名|rename|新建目录|创建目录|mkdir)"
    r"|(?:读取|查看|查询).*\.json.*(?:的|字段|键)"
    r"|(?:设置|设为|赋值|改成|改为).*\.json.*(?:的|字段|键)"
    r"|(?:目录树|树状|结构|多大|大小|修改时间|更新时间)"
    r"|(?:介绍|简介|概况).*(?:项目|架构)"
    r"|\.py.*(?:函数|类|方法|结构|大纲|接口|定义)"
    r"|第\s*\d+\s*行?\s*(?:到|至|-|~)\s*第?\s*\d+\s*行?"
    r"|(?:最后|末尾|tail|尾部)\s*\d*\s*行"
    r"|\.(?:csv|jsonl|ndjson).*(?:行数|多少|列|表头|前\s*\d+|统计|字段|摘要)"
    r"|[\w./\-]+\.(?:md|py|json|txt|yaml|yml).*(?:改成|改为|替换为|替换成)"
    r"|(?:安装依赖|安装\s*[\w./-]*requirements|构建项目|编译项目|打包项目|pnpm\s+|npm\s+|node\s+--version|python\s+-m\s+venv|cmake\s+)"
    r"|(?:创建|新建|搭建|生成|初始化).*(?:前端|网页|Web|web|前端项目)"
    r"|浏览器\s*E2E|浏览器验收|端到端测试|页面验收"
    r"|(?:创建|新建|立项|初始化).*(?:产品|项目立项)"
    r"|(?:运行|执行|推进).*(?:产品)?任务|产品验收|验收产品"
    r"|(?:安装|下载|升级).*(?:工具链|Go|Golang|Java|JDK)"
    r"|(?:创建|新建|生成|初始化).*(?:Go|Golang|Java|Rust|\.NET|dotnet)\s*项目"
    r"|go\s+(?:build|test|run|version)|java(?:c)?\s+-?\w"
    r"|(?:生成|准备|创建).*(?:部署方案|部署产物|部署包)|部署\s*dry[- ]?run|部署演练|部署检查"
    r"|批准部署|执行部署|开始部署|外部发布|发布到外部|对外发布"
    r"|(?:创建|新建|生成|初始化).*(?:C\+\+|C)\s*项目"
    r"|(?:gcc|g\+\+|mingw32-make|make)\s+|(?:cargo|dotnet)\s+\w"
    r"|(?:创建|新建|生成|初始化).*(?:Vite|React)\s*项目|Vite\s*HMR|热更新"
    r"|(?:启动|运行|停止|关闭).*(?:dev\s*server|开发服务器)"
    r"|自主立项|自主规划产品|自主需求|自主设计产品|从想法生成产品"
    r"|确认产品基线|批准产品基线|自主验收|自动验收|最终确认验收|签署最终验收"
    r"|研究回答|先检索再回答|检索后回答|深度调研回答"
    r"|全网检索|网页检索|web\s*research"
    r"|网页抓取|抓取网页|web\s*fetch"
    r"|浏览器抓取|深度抓取|browser\s*crawl"
    r"|自主运行面板|自主面板|自主审计|autonomy\s*dashboard"
    r"|撤销自动签署|撤销自主签署|revoke\s*auto\s*sign"
    r"|冷静期固化|固化自动签署|finalize\s*cooling"
    r"|冷静期扫描|自动固化到期|finalize\s*due\s*cooling"
    r"|高风险沙箱|高风险复核|双重复核|high\s*risk\s*(sandbox|review)"
    r"|自发布请求|自动发布|self\s*release"
    r"|回滚自发布|回滚上一版本|rollback\s*release"
    r"|发布快照|快照列表|release\s*snapshots"
    r"|快照差异|版本差异|release\s*diff"
    r"|自发布策略|发布策略|release\s*policy"
    r"|发布策略历史|策略审计|release\s*policy\s*history"
    r"|项目记忆|项目记忆检索|project\s*memory"
    r"|主动巡检|主动提案|proactive\s*(scan|proposal)"
    r"|SA\s*日报|今日简报|每日简报|daily\s*brief"
    r"|项目组合|组合健康|portfolio"
    r"|模板复用|模板索引|template\s*(reuse|index)"
    r"|提案执行|执行低风险提案|proposal\s*execute"
    r"|组合趋势|组合历史|portfolio\s*(history|trend)"
    r"|项目体检|project\s*check"
    r"|日报时间|daily\s*brief\s*time"
    r"|今日三件事|今天做什么|today\s*(top\s*)?3"
    r"|一键三件事|执行今日三件事|execute\s*today\s*3"
    r"|日报推送|推送日报|push\s*daily\s*brief"
    r"|趋势修复|异常修复|trend\s*repair"
    r"|模板交付|template\s*delivery"
    r"|通用代理|工具循环|agent\s*loop"
    r"|Agent\s*会话|会话记忆|agent\s*sessions"
    r"|长任务|long\s*task"
    r"|路由统计|routing\s*stats|自动路由成功率"
    r"|Agent审计|工具审计|agent\s*audit"
    r"|工具清单|工具注册表|tool\s*catalog"
    r"|工程任务|工程修复|沙箱编程"
    r"|多智能体|multi[\s-]?agent"
    r"|执行目标|目标执行"
    r"|模板新建|从模板新建|scaffold\s*from\s*template"
    r"|低风险自动执行|提案策略|proposal\s*policy"
    r"|回滚演练|回滚沙箱|rollback\s*drill"
    r"|发布历史|自发布历史|release\s*history"
    r"|自发布状态|发布守护状态|self\s*release\s*status"
    r"|前沿|最佳实践|技术选型|开源项目|框架对比|技术趋势"
    r"|技术调研|前沿技术|开源技术|github\s*检索|tech\s*radar"
    r"|生态体检|生态图|生态闭环|生态修复|闭环修复|失败复盘|故障复盘|复盘交付|失败修复|修复失败产品|ecosystem"
    r"|产品迭代|确认迭代|批准迭代|确认修复|批准修复"
    r"|依赖提案|评估依赖|添加依赖|确认依赖|批准依赖"
    r"|依赖自动安装|自动安装依赖|auto\s*install\s*dependency"
    r"|自主交付|全自动交付|自动交付|交付产品",
    re.S)




_LOCAL_RE = re.compile(
    r"(读取|查看|打开|看看|读一下).+\.(?:md|py|json|txt|yaml|yml|toml|log|js|ts|css|html)"
    r"|(列出|查看|看看).+(目录|文件夹)", re.S)

def can_local_task(text: str) -> bool:
    """Cheap predicate: can this be served by the local fast paths?

    Must NOT execute anything (used to skip DSH bind before the worker).
    """
    t = str(text or "")
    return bool(_LOCAL_RE.search(t) or _LOCAL_EXEC_RE.search(t))

_FS_EXCLUDE = {".git", "dgtf_memory", "local_model", "node_modules",
               "__pycache__", ".venv", "venv", "dist", "build", "outputs",
               "history", ".pytest_cache"}


def _fs_walk(base, max_files=20000, max_seconds=2.5):
    """Bounded walk: prune heavy dirs, cap files and wall time."""
    import os as _os
    import time as _t
    root = _root().resolve()
    out = []
    t0 = _t.time()
    for cur, dirs, files in _os.walk(str(base)):
        dirs[:] = [d for d in dirs if d not in _FS_EXCLUDE
                   and not d.startswith(".")]
        for fn in files:
            if len(out) >= max_files or (_t.time() - t0) > max_seconds:
                return out
            p = _os.path.join(cur, fn)
            out.append(__import__("pathlib").Path(p))
    return out


_FS_CACHE = {}
_FS_TTL = 120.0


def _pick_dir(t: str):
    m = re.search(r"([\w./\\-]{2,120})(?:目录|文件夹|下|里)", t)
    if not m:
        m = re.search(r"(项目根目录|根目录)", t)
        return _root() if m else _root()
    p = _safe_path(m.group(1))
    return p if (p is not None and p.is_dir()) else _root()


def _safe_fs_stats_task(text: str):
    """Deterministic fs operations: count files / find file / newest file."""
    t = str(text or "").strip()
    mext = re.search(r"\.(py|md|json|txt|yaml|yml|js|ts|css|html)", t)
    ext = ("." + mext.group(1)) if mext else ""
    mcnt = re.search(r"(统计|数一下|计算|有多少)", t) and \
        re.search(r"(文件|个数|数量|多少个)", t)
    if mcnt:
        if not ext:
            em = re.search(r"(py|md|json|txt|yaml|yml)\s*文件", t)
            ext = ("." + em.group(1)) if em else ""
        base = _pick_dir(t)
        import time as _t_fs
        _ck = (_str_base := str(base), ext)
        _hit = _FS_CACHE.get(_ck)
        if _hit and _t_fs.time() - _hit[0] < _FS_TTL:
            files = _hit[1]
        else:
            files = _fs_walk(base)
            if ext:
                files = [p for p in files if p.suffix.lower() == ext.lower()]
            _FS_CACHE[_ck] = (_t_fs.time(), files)
        return {"ok": True, "answer": str(len(files)),
                "backend": "local_fs", "detail": "count_files",
                "dir": str(base.name), "ext": ext}
    mnew = re.search(r"最新", t)
    if mnew and re.search(r"(文件|md|json|py|txt)", t):
        if not ext:
            _em2 = re.search(r"(md|json|py|txt|yaml|yml)\s*文件", t)
            if _em2:
                ext = "." + _em2.group(1)
        base = _pick_dir(t)
        files = _fs_walk(base)
        if ext:
            files = [p for p in files if p.suffix.lower() == ext.lower()]
        if not files:
            return {"ok": False, "backend": "local_fs", "error": "no_files"}
        newest = max(files, key=lambda p: p.stat().st_mtime)
        return {"ok": True, "answer": newest.name,
                "backend": "local_fs", "detail": "newest_file",
                "path": str(newest.relative_to(_root()))}
    mfind = re.search(r"(查找|找出|搜索)\s*[：:]?\s*[\"']?([\w./\\-]{2,120}\.(?:md|py|json|txt|yaml|yml|js|ts))", t)
    if mfind:
        needle = mfind.group(2).lower()
        base = _safe_path(mfind.group(2)) if "/" in mfind.group(2) or "\\" in mfind.group(2) else None
        if base is not None and base.is_file():
            return {"ok": True, "answer": str(base.relative_to(_root())),
                    "backend": "local_fs", "detail": "find_file"}
        _known = [_root() / needle, _root() / "docs" / needle,
                  _root() / "scripts" / needle,
                  _root() / "dgtf_super_agent" / needle]
        hits = [p for p in _known if p.is_file()]
        if not hits:
            hits = [p for p in _fs_walk(_root()) if p.name.lower() == needle]
        if not hits:
            hits = [p for p in _fs_walk(_root()) if needle in p.name.lower()][:10]
        if not hits:
            return {"ok": False, "backend": "local_fs", "error": "not_found"}
        return {"ok": True,
                "answer": "\n".join(str(p.relative_to(_root())) for p in hits[:10]),
                "backend": "local_fs", "detail": "find_file"}
    return None

_FACTS_FILE = _root() / "dgtf_memory" / "self" / "learning_facts.json"
_MEM_WRITE_LOCK = __import__("threading").Lock()


def _norm_fact(text: str) -> str:
    import re as _re
    s = str(text or "").strip()
    # 去掉“只回复收到/请回答…”这类对助手的指令句，只留事实本身。
    parts = [x.strip() for x in _re.split(r"[。！!\n]+", s) if x.strip()]
    keep = []
    for x in parts:
        if _re.match(r"^(只|请|不要|回复|回答|用|简洁)", x):
            continue
        keep.append(x)
    s = "。".join(keep) if keep else s
    s = s.strip("。.!！；; ")
    return s[:500]


def _write_fact(value: str) -> str:
    import hashlib as _h
    import json as _j
    import time as _t
    import threading as _th
    val = _norm_fact(value)
    if not val:
        return ""
    key = "user.memo." + _h.sha1(val.encode("utf-8")).hexdigest()[:12]
    path = _FACTS_FILE
    with _MEM_WRITE_LOCK:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            data = {}
            if path.is_file():
                data = _j.loads(path.read_text(encoding="utf-8",
                                               errors="replace") or "{}")
            if not isinstance(data, dict):
                data = {}
            facts = data.setdefault("facts", {})
            facts[key] = {"value": val, "domain": "user",
                          "evidence": ["user:chat"],
                          "updated_at": _t.strftime("%Y-%m-%dT%H:%M:%S")}
            data["updated_at"] = _t.time()
            tmp = path.with_suffix(".json.tmp")
            tmp.write_text(_j.dumps(data, ensure_ascii=False, indent=1),
                           encoding="utf-8")
            tmp.replace(path)
            return key
        except Exception:
            return ""


def maybe_remember(text: str):
    """Persist explicit user memories: 请记住 / 记一下 / remember."""
    import re as _re
    t = str(text or "").strip()
    if not t:
        return None
    m = _re.search(r"(?:请)?记住\s*[：:，,]?\s*(.{2,480})", t)
    if not m:
        m = _re.search(r"(?:记一下|帮我记住)\s*[：:，,]?\s*(.{2,480})", t)
    if not m:
        return None
    val = _norm_fact(m.group(1))
    if not val:
        return None
    key = _write_fact(val)
    if not key:
        return {"ok": False, "answer": "", "backend": "local_memory",
                "error": "fact_write_failed"}
    try:
        _MEM_CACHE.clear()
    except Exception:
        pass
    return {"ok": True, "answer": "已记住：" + val,
            "backend": "local_memory", "detail": "memory_write",
            "key": key, "quality": "ok", "workers": []}

def _direct_remote_answer(prompt: str, max_tokens: int = 700,
                          timeout: float = 20.0) -> str:
    """Fast direct remote call (no agent loop) for tool-augmented Q&A."""
    try:
        from dgtf_engine.sa.llm import OpenAICompatibleClient
        llm = OpenAICompatibleClient(
            base_url="https://api.deepseek.com/v1",
            model="deepseek-flash",
            api_key_env="Super_Agent_API_KEY", timeout=timeout)
        resp = llm.chat([{"role": "user", "content": str(prompt)[:12000]}],
                        temperature=0.2, max_tokens=max_tokens,
                        thinking="disabled", reasoning_effort="low")
        return str(getattr(resp, "content", "") or "").strip()
    except Exception:
        return ""

def _code_search_task(text: str):
    """Search real code with ripgrep; remote explains when asked."""
    import re
    import shutil
    import subprocess
    t = str(text or "").strip()
    if not t:
        return None
    mq = re.search(r"(?:搜索|查找|找出|定位|grep)\s*[：:]?\s*[\"']([^\"']{2,80})[\"']", t)
    mi = re.search(r"(?:搜索|查找|找出|定位|grep)\s*[：:]?\s*([A-Za-z_][\w\.]{2,80})", t)
    kw = (mq.group(1) if mq else (mi.group(1) if mi else ""))
    kw = str(kw or "").strip()
    if not kw or any(ch in kw for ch in (";", "&", "|", ">", "<", "$", "\n")):
        return None
    rg = shutil.which("rg")
    if not rg:
        return None
    mp = re.search(r"(?:在|于)\s*([\w./\\-]{2,120})", t)
    target = _safe_path(mp.group(1)) if mp else _root()
    if target is None or not target.exists():
        target = _root()
    def _run_rg(targets):
        try:
            return subprocess.run(
                [rg, "-n", "--no-heading", "--color", "never", "-F",
                 "--max-count", "20", kw] + [str(x) for x in targets],
                cwd=str(_root()), capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=20)
        except Exception as exc:  # noqa: BLE001
            return exc

    # 先在核心目录内检索（更快、更稳定），未命中再退回整体根目录。
    _scoped = []
    try:
        _scoped = [x for x in (_root() / "dgtf_app",
                               _root() / "dgtf_super_agent",
                               _root() / "scripts") if x.exists()]
    except Exception:
        _scoped = []
    cp = _run_rg(_scoped) if (target == _root() and _scoped) else None
    if cp is None or isinstance(cp, Exception) or not (cp.stdout or "").strip():
        cp = _run_rg([target])
    if isinstance(cp, Exception):
        return {"ok": False, "backend": "local_grep",
                "error": "%s: %s" % (type(cp).__name__, str(cp)[:120])}
    lines = [x for x in (cp.stdout or "").splitlines() if x.strip()][:40]
    if not lines:
        return {"ok": True, "answer": "未找到匹配：" + kw,
                "backend": "local_grep", "detail": "code_search_empty",
                "keyword": kw}
    snippet = "\n".join(lines)
    if any(k in t for k in ("解释", "说明", "作用", "是什么", "做什么", "分析")):
        _ans = _direct_remote_answer(
            "请基于以下代码搜索的真实片段回答用户问题。\n用户问题：" + t
            + "\n关键词：" + kw + "\n---搜索结果开始---\n" + snippet
            + "\n---搜索结果结束---")
        if _ans:
            return {"ok": True, "answer": _ans,
                    "backend": "local_code_remote", "detail": "code_search",
                    "keyword": kw}
    return {"ok": True, "answer": snippet[:3000],
            "backend": "local_grep", "detail": "code_search",
            "keyword": kw, "matches": len(lines)}

def _safe_file_edit_task(text: str):
    """Exact replace with unique-match guard + timestamped backup (rollback)."""
    import re
    import time as _t
    from pathlib import Path as _P
    t = str(text or "").strip()
    mf = re.search(r"([\w./\\-]+\.(?:md|py|json|txt|yaml|yml|toml|cfg|log|js|ts|css|html))", t)
    if not mf:
        return None
    if not any(k in t for k in ("改成", "改为", "替换为", "替换成")):
        return None
    p = _safe_path(mf.group(1))
    if p is None or not p.is_file():
        return None
    quoted = re.findall(r"[\"“'']([^\"“”'']{1,200})[\"“”'']", t)
    if len(quoted) < 2:
        return None
    old, new = quoted[0], quoted[1]
    if not old or old == new:
        return {"ok": False, "backend": "local_edit", "error": "invalid_oldnew"}
    try:
        raw = p.read_text(encoding="utf-8", errors="replace")
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "backend": "local_edit",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:120])}
    n = raw.count(old)
    if n != 1:
        return {"ok": False, "backend": "local_edit",
                "error": "old_not_unique:%d" % n}
    backup_dir = _root() / "dgtf_memory" / "backups" / "file_edit"
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = backup_dir / ("%s_%s" % (_t.strftime("%Y%m%d_%H%M%S"), p.name))
    try:
        backup.write_text(raw, encoding="utf-8")
        p.write_text(raw.replace(old, new, 1), encoding="utf-8")
        _vok, _verr = _validate_artifact(p)
        if not _vok:
            p.write_text(raw, encoding="utf-8")
            return {"ok": False, "backend": "local_edit",
                    "error": "syntax_invalid_rolled_back: " + _verr}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "backend": "local_edit",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:120])}
    return {"ok": True,
            "answer": "已修改 %s：%s → %s（1 处）；备份 %s" % (
                p.name, old, new, str(backup.relative_to(_root()))),
            "backend": "local_edit", "detail": "exact_replace",
            "path": str(p.relative_to(_root())),
            "backup": str(backup.relative_to(_root()))}

def _multi_file_summary(text: str):
    """Read 2+ existing files and let remote compare/summarise them."""
    import re
    t = str(text or "").strip()
    if not t:
        return None
    if not any(k in t for k in ("总结", "比较", "对比", "区别", "差异",
                                 "概括", "汇总", "说明")):
        return None
    paths = re.findall(
        r"([\w./\\-]+\.(?:md|py|json|txt|yaml|yml|toml|cfg|log|js|ts|css|html))",
        t)
    files = []
    seen = set()
    for raw in paths:
        p = _safe_path(raw)
        if p is None or not p.is_file():
            continue
        key = str(p.resolve())
        if key in seen:
            continue
        seen.add(key)
        files.append(p)
        if len(files) >= 4:
            break
    if len(files) < 2:
        return None
    blocks = []
    for p in files:
        try:
            data = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        blocks.append("文件：%s（%d 字符）\n---开始---\n%s\n---结束---"
                      % (p.name, len(data), data[:5000]))
    if len(blocks) < 2:
        return None
    ans = _direct_remote_answer(
        "请基于以下多个真实文件内容回答用户问题。\n用户问题：" + t
        + "\n\n" + "\n\n".join(blocks), max_tokens=900)
    if not ans:
        return None
    return {"ok": True, "answer": ans, "backend": "local_file_remote",
            "detail": "multi_file_summary",
            "files": [p.name for p in files]}

def _safe_file_rollback_task(text: str):
    """Restore the newest backup for an explicitly named file."""
    import re
    t = str(text or "").strip()
    if not any(k in t for k in ("回滚", "撤销", "恢复")):
        return None
    mf = re.search(r"([\w./\\-]+\.(?:md|py|json|txt|yaml|yml|toml|cfg|log|js|ts|css|html))", t)
    if not mf:
        return None
    p = _safe_path(mf.group(1))
    if p is None:
        return None
    bdir = _root() / "dgtf_memory" / "backups" / "file_edit"
    if not bdir.is_dir():
        return {"ok": False, "backend": "local_edit", "error": "no_backups"}
    cands = sorted([x for x in bdir.iterdir()
                    if x.is_file() and x.name.endswith("_" + p.name)],
                   key=lambda x: x.stat().st_mtime, reverse=True)
    if not cands:
        return {"ok": False, "backend": "local_edit",
                "error": "no_backup_for:" + p.name}
    src = cands[0]
    try:
        data = src.read_text(encoding="utf-8", errors="replace")
        p.write_text(data, encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "backend": "local_edit",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:120])}
    return {"ok": True,
            "answer": "已回滚 %s 到备份 %s" % (p.name, src.name),
            "backend": "local_edit", "detail": "rollback",
            "path": str(p.relative_to(_root())),
            "backup": str(src.relative_to(_root()))}

def _safe_system_info_task(text: str):
    """Answer real local machine-state questions deterministically."""
    import re
    import time as _t
    t = str(text or "").strip()
    tl = t.lower()
    if not t:
        return None
    if any(k in t for k in ("内存", "RAM", "ram")):
        try:
            import psutil
            vm = psutil.virtual_memory()
            gb = 1024.0 ** 3
            return {"ok": True,
                    "answer": "总内存 %.1f GB，可用 %.1f GB，使用率 %.0f%%。" % (
                        vm.total / gb, vm.available / gb, vm.percent),
                    "backend": "local_sys", "detail": "memory"}
        except Exception:
            return None
    if any(k in t for k in ("CPU", "cpu", "处理器")):
        try:
            import psutil
            pct = psutil.cpu_percent(interval=0.2)
            return {"ok": True,
                    "answer": "CPU 使用率 %.0f%%，逻辑核心 %d 个。" % (
                        pct, psutil.cpu_count(logical=True) or 0),
                    "backend": "local_sys", "detail": "cpu"}
        except Exception:
            return None
    if any(k in t for k in ("磁盘", "硬盘", "disk")):
        try:
            import psutil
            du = psutil.disk_usage(str(_root()))
            gb = 1024.0 ** 3
            return {"ok": True,
                    "answer": "磁盘总容量 %.1f GB，已用 %.1f GB，可用 %.1f GB（使用率 %.0f%%）。" % (
                        du.total / gb, du.used / gb, du.free / gb, du.percent),
                    "backend": "local_sys", "detail": "disk"}
        except Exception:
            return None
    if any(k in t for k in ("进程数", "多少进程", "几个进程")):
        try:
            import psutil
            return {"ok": True, "answer": "当前进程数：%d。" % len(psutil.pids()),
                    "backend": "local_sys", "detail": "processes"}
        except Exception:
            return None
    if any(k in t for k in ("现在几点", "当前时间", "今天几号", "日期", "时间")):
        if len(t) <= 40:
            return {"ok": True,
                    "answer": "当前时间：%s（Asia/Shanghai）。" % _t.strftime(
                        "%Y-%m-%d %H:%M:%S"),
                    "backend": "local_sys", "detail": "clock"}
    return None

def _extract_quoted(text: str):
    import re
    vals = re.findall(r"[\"“'']([^\"“”'']{1,2000})[\"“”'']", str(text or ""))
    return vals[-1] if vals else ""


def _safe_file_write_task(text: str):
    """Create a new file or append content (append backs up first)."""
    import re
    import time as _t
    t = str(text or "").strip()
    if not t:
        return None
    mf = re.search(r"([\w./\\-]+\.(?:md|txt|json|py|yaml|yml|toml|cfg|log|csv))", t)
    if not mf:
        return None
    is_create = any(k in t for k in ("新建", "创建"))
    is_append = any(k in t for k in ("追加", "添加内容", "写入内容"))
    if not (is_create or is_append):
        return None
    p = _safe_path(mf.group(1))
    if p is None:
        return {"ok": False, "backend": "local_edit", "error": "path_outside_workspace"}
    body = _extract_quoted(t)
    if not body:
        mb = re.search(r"内容\s*[：:]\s*(.{1,1500})$", t, re.S)
        body = mb.group(1).strip() if mb else ""
    if not body:
        return {"ok": False, "backend": "local_edit", "error": "content_required"}
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        if is_create:
            if p.exists() and "覆盖" not in t:
                return {"ok": False, "backend": "local_edit",
                        "error": "file_exists:" + p.name}
            backup = ""
            if p.exists():
                bdir = _root() / "dgtf_memory" / "backups" / "file_edit"
                bdir.mkdir(parents=True, exist_ok=True)
                bak = bdir / ("%s_%s" % (_t.strftime("%Y%m%d_%H%M%S"), p.name))
                bak.write_text(p.read_text(encoding="utf-8", errors="replace"),
                               encoding="utf-8")
                backup = str(bak.relative_to(_root()))
            p.write_text(body, encoding="utf-8")
            _vok, _verr = _validate_artifact(p)
            if not _vok:
                try:
                    if backup:
                        bakp = _root() / backup
                        p.write_text(bakp.read_text(encoding="utf-8", errors="replace"),
                                     encoding="utf-8")
                    else:
                        p.unlink(missing_ok=True)
                except Exception:
                    pass
                return {"ok": False, "backend": "local_edit",
                        "error": "syntax_invalid_rolled_back: " + _verr}
            return {"ok": True, "answer": "已创建 %s（%d 字符）" % (p.name, len(body)),
                    "backend": "local_edit", "detail": "file_create",
                    "path": str(p.relative_to(_root())), "backup": backup}
        if not p.exists():
            return {"ok": False, "backend": "local_edit",
                    "error": "file_not_found:" + p.name}
        raw = p.read_text(encoding="utf-8", errors="replace")
        bdir = _root() / "dgtf_memory" / "backups" / "file_edit"
        bdir.mkdir(parents=True, exist_ok=True)
        bak = bdir / ("%s_%s" % (_t.strftime("%Y%m%d_%H%M%S"), p.name))
        bak.write_text(raw, encoding="utf-8")
        sep = "" if (not raw or raw.endswith("\n")) else "\n"
        p.write_text(raw + sep + body + "\n", encoding="utf-8")
        _vok, _verr = _validate_artifact(p)
        if not _vok:
            p.write_text(raw, encoding="utf-8")
            return {"ok": False, "backend": "local_edit",
                    "error": "syntax_invalid_rolled_back: " + _verr}
        return {"ok": True,
                "answer": "已追加到 %s（+%d 字符）；备份 %s" % (
                    p.name, len(body), str(bak.relative_to(_root()))),
                "backend": "local_edit", "detail": "file_append",
                "path": str(p.relative_to(_root())),
                "backup": str(bak.relative_to(_root()))}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "backend": "local_edit",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:120])}

def _multi_file_edit_task(text: str):
    """Exact replace across 2+ files with per-file backup and all-or-nothing."""
    import re
    import time as _t
    t = str(text or "").strip()
    if not t or not any(k in t for k in ("改成", "改为", "替换为", "替换成")):
        return None
    raws = re.findall(
        r"([\w./\\-]+\.(?:md|py|json|txt|yaml|yml|toml|cfg|log|js|ts|css|html))", t)
    seen = []
    for r in raws:
        if r not in seen:
            seen.append(r)
    if len(seen) < 2:
        return None
    quoted = re.findall(r"[\"“'']([^\"“”'']{1,200})[\"“”'']", t)
    if len(quoted) < 2:
        return None
    old, new = quoted[0], quoted[1]
    if not old or old == new:
        return {"ok": False, "backend": "local_edit", "error": "invalid_oldnew"}
    plans = []
    for r in seen:
        p = _safe_path(r)
        if p is None or not p.is_file():
            return {"ok": False, "backend": "local_edit",
                    "error": "file_not_found:" + r}
        try:
            txt = p.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "backend": "local_edit",
                    "error": "%s: %s" % (type(exc).__name__, str(exc)[:100])}
        n = txt.count(old)
        if n != 1:
            return {"ok": False, "backend": "local_edit",
                    "error": "old_not_unique:%s:%d" % (p.name, n)}
        plans.append((p, txt))
    bdir = _root() / "dgtf_memory" / "backups" / "file_edit"
    bdir.mkdir(parents=True, exist_ok=True)
    done = []
    try:
        for p, txt in plans:
            bak = bdir / ("%s_%s" % (_t.strftime("%Y%m%d_%H%M%S"), p.name))
            bak.write_text(txt, encoding="utf-8")
            p.write_text(txt.replace(old, new, 1), encoding="utf-8")
            done.append((p, bak))
    except Exception as exc:  # noqa: BLE001
        for p, bak in done:
            try:
                p.write_text(bak.read_text(encoding="utf-8", errors="replace"),
                             encoding="utf-8")
            except Exception:
                pass
        return {"ok": False, "backend": "local_edit",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:120]),
                "rolled_back": True}
    _bad = [(p, _validate_artifact(p)[1]) for p, _ in done]
    _bad = [(p, e) for p, e in _bad if e]
    if _bad:
        for p, bak in done:
            try:
                p.write_text(bak.read_text(encoding="utf-8", errors="replace"),
                             encoding="utf-8")
            except Exception:
                pass
        return {"ok": False, "backend": "local_edit",
                "error": "syntax_invalid_rolled_back: " + _bad[0][1],
                "rolled_back": True}
    lines = ["已修改 %s：%s → %s（1 处）" % (p.name, old, new)
             for p, _ in done]
    return {"ok": True, "answer": "；".join(lines),
            "backend": "local_edit", "detail": "multi_file_edit",
            "files": [str(p.relative_to(_root())) for p, _ in done],
            "backups": [str(b.relative_to(_root())) for _, b in done]}

def _safe_line_edit_task(text: str):
    """Replace or insert at a specific 1-based line, with backup."""
    import re
    import time as _t
    t = str(text or "").strip()
    if not t or "行" not in t:
        return None
    if not any(k in t for k in ("改成", "改为", "替换为", "插入", "添加")):
        return None
    mf = re.search(r"([\w./\\-]+\.(?:md|py|json|txt|yaml|yml|toml|cfg|log|js|ts|css|html))", t)
    ml = re.search(r"第\s*(\d+)\s*行", t)
    if not mf or not ml:
        return None
    p = _safe_path(mf.group(1))
    if p is None or not p.is_file():
        return {"ok": False, "backend": "local_edit",
                "error": "file_not_found:" + mf.group(1)}
    quoted = re.findall(r"[\"“'']([^\"“”'']{1,500})[\"“”'']", t)
    if not quoted:
        return {"ok": False, "backend": "local_edit", "error": "content_required"}
    new_line = quoted[-1]
    n = int(ml.group(1))
    try:
        raw = p.read_text(encoding="utf-8", errors="replace")
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "backend": "local_edit",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:120])}
    lines = raw.splitlines()
    insert = any(k in t for k in ("插入", "添加"))
    if insert:
        if not (0 <= n <= len(lines)):
            return {"ok": False, "backend": "local_edit", "error": "line_out_of_range"}
        lines.insert(n, new_line)
        action = "插入"
    else:
        if not (1 <= n <= len(lines)):
            return {"ok": False, "backend": "local_edit", "error": "line_out_of_range"}
        lines[n - 1] = new_line
        action = "替换"
    bdir = _root() / "dgtf_memory" / "backups" / "file_edit"
    bdir.mkdir(parents=True, exist_ok=True)
    bak = bdir / ("%s_%s" % (_t.strftime("%Y%m%d_%H%M%S"), p.name))
    try:
        bak.write_text(raw, encoding="utf-8")
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        _vok, _verr = _validate_artifact(p)
        if not _vok:
            p.write_text(raw, encoding="utf-8")
            return {"ok": False, "backend": "local_edit",
                    "error": "syntax_invalid_rolled_back: " + _verr}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "backend": "local_edit",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:120])}
    return {"ok": True,
            "answer": "已%s %s 第 %d 行；备份 %s" % (
                action, p.name, n, str(bak.relative_to(_root()))),
            "backend": "local_edit", "detail": "line_edit",
            "path": str(p.relative_to(_root())),
            "backup": str(bak.relative_to(_root()))}

def _safe_generate_file_task(text: str):
    """Ask remote to produce content, then write it to a workspace file."""
    import re
    import time as _t
    t = str(text or "").strip()
    if not t:
        return None
    if not any(k in t for k in ("写", "生成", "起草", "撰写", "整理")):
        return None
    if not any(k in t for k in ("保存", "写入", "写到", "保存到", "新建", "输出到")):
        return None
    mf = re.search(r"([\w./\\-]+\.(?:md|txt|json|py|yaml|yml|toml|cfg|csv))", t)
    if not mf:
        return None
    p = _safe_path(mf.group(1))
    if p is None:
        return {"ok": False, "backend": "local_file_gen",
                "error": "path_outside_workspace"}
    prompt = ("请完成用户请求，只输出要写入文件的正文，不要解释过程。\n\n"
              "用户请求：" + t)
    body = _direct_remote_answer(prompt, max_tokens=1200, timeout=30.0)
    if not body:
        return {"ok": False, "backend": "local_file_gen",
                "error": "content_generation_failed"}
    backup = ""
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        if p.exists():
            bdir = _root() / "dgtf_memory" / "backups" / "file_edit"
            bdir.mkdir(parents=True, exist_ok=True)
            bak = bdir / ("%s_%s" % (_t.strftime("%Y%m%d_%H%M%S"), p.name))
            bak.write_text(p.read_text(encoding="utf-8", errors="replace"),
                           encoding="utf-8")
            backup = str(bak.relative_to(_root()))
        p.write_text(body if body.endswith("\n") else body + "\n",
                     encoding="utf-8")
        _vok, _verr = _validate_artifact(p)
        if not _vok:
            if backup:
                bakp = _root() / backup
                p.write_text(bakp.read_text(encoding="utf-8", errors="replace"),
                             encoding="utf-8")
            else:
                p.unlink(missing_ok=True)
            return {"ok": False, "backend": "local_file_gen",
                    "error": "syntax_invalid_rolled_back: " + _verr}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "backend": "local_file_gen",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:120])}
    return {"ok": True,
            "answer": "已生成并保存 %s（%d 字符）%s" % (
                p.name, len(body), ("；备份 " + backup) if backup else ""),
            "backend": "local_file_gen", "detail": "generate_and_save",
            "path": str(p.relative_to(_root())), "backup": backup}

def _validate_artifact(p):
    """Return (ok, err) for .py/.json files after a write."""
    try:
        suffix = p.suffix.lower()
        if suffix == ".py":
            import py_compile
            py_compile.compile(str(p), doraise=True)
            return True, ""
        if suffix == ".json":
            import json as _json
            _json.loads(p.read_text(encoding="utf-8", errors="replace"))
            return True, ""
    except Exception as exc:  # noqa: BLE001
        return False, "%s: %s" % (type(exc).__name__, str(exc)[:180])
    return True, ""


def _safe_file_diff_task(text: str):
    """Deterministic diff between two workspace files."""
    import difflib
    import re
    t = str(text or "").strip()
    if not t or not any(k in t for k in ("比较", "对比", "diff", "差异", "区别")):
        return None
    # 需要“说明/总结式对比”时交给 remote 多文件总结，而不是返回裸 diff。
    if any(k in t for k in ("总结", "说明", "解释", "概述", "分析")):
        return None
    raws = []
    for r in re.findall(
            r"([\w./\\-]+\.(?:md|py|json|txt|yaml|yml|toml|cfg|log|js|ts|css|html|csv))", t):
        if r not in raws:
            raws.append(r)
    if len(raws) < 2:
        return None
    a = _safe_path(raws[0])
    b = _safe_path(raws[1])
    if a is None or b is None or not a.is_file() or not b.is_file():
        return {"ok": False, "backend": "local_diff",
                "error": "file_not_found"}
    try:
        at = a.read_text(encoding="utf-8", errors="replace").splitlines()
        bt = b.read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "backend": "local_diff",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:120])}
    adds = sum(1 for x in difflib.unified_diff(at, bt, lineterm="")
               if x.startswith("+") and not x.startswith("+++"))
    dels = sum(1 for x in difflib.unified_diff(at, bt, lineterm="")
               if x.startswith("-") and not x.startswith("---"))
    if adds == 0 and dels == 0:
        return {"ok": True, "answer": "两个文件内容无差异。",
                "backend": "local_diff", "detail": "file_diff",
                "added": 0, "removed": 0}
    diff = list(difflib.unified_diff(at, bt, fromfile=a.name,
                                     tofile=b.name, lineterm=""))
    snippet = "\n".join(diff[:120])[:4000]
    return {"ok": True,
            "answer": "差异：新增 %d 行，删除 %d 行。\n%s" % (adds, dels, snippet),
            "backend": "local_diff", "detail": "file_diff",
            "added": adds, "removed": dels,
            "files": [a.name, b.name]}


def _safe_file_ops_task(text: str):
    """Copy / rename / mkdir inside workspace (no silent overwrite)."""
    import re
    import shutil
    t = str(text or "").strip()
    if not t:
        return None
    # 路径只接受 ASCII 路径字符，避免把中文动词当成路径。
    raw_paths = re.findall(
        r"([A-Za-z0-9_./\\-]{2,}(?:\.(?:md|py|json|txt|yaml|yml|toml|cfg|log|js|ts|css|html|csv))?)",
        t)
    uniq = []
    for x in raw_paths:
        x = x.strip("./\\")
        if x and x not in uniq and ("/" in x or "\\" in x or "." in x):
            uniq.append(x)
    if any(k in t for k in ("新建目录", "创建目录", "mkdir")):
        if not uniq:
            return None
        d = _safe_path(uniq[-1])
        if d is None:
            return {"ok": False, "backend": "local_fs_ops",
                    "error": "path_outside_workspace"}
        try:
            d.mkdir(parents=True, exist_ok=True)
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "backend": "local_fs_ops",
                    "error": "%s: %s" % (type(exc).__name__, str(exc)[:120])}
        return {"ok": True, "answer": "已创建目录 %s" % d.name,
                "backend": "local_fs_ops", "detail": "mkdir",
                "path": str(d.relative_to(_root()))}
    is_copy = any(k in t for k in ("复制", "拷贝", "copy"))
    is_rename = any(k in t for k in ("重命名", "改名", "rename"))
    if not (is_copy or is_rename) or len(uniq) < 2:
        return None
    src = _safe_path(uniq[0])
    dst = _safe_path(uniq[1])
    if src is None or dst is None:
        return {"ok": False, "backend": "local_fs_ops",
                "error": "path_outside_workspace"}
    if not src.exists():
        return {"ok": False, "backend": "local_fs_ops",
                "error": "file_not_found:" + src.name}
    if dst.exists() and "覆盖" not in t:
        return {"ok": False, "backend": "local_fs_ops",
                "error": "target_exists:" + dst.name}
    try:
        dst.parent.mkdir(parents=True, exist_ok=True)
        if is_rename:
            import os as _os
            _os.replace(str(src), str(dst))
            action = "重命名"
        else:
            if src.is_dir():
                shutil.copytree(str(src), str(dst), dirs_exist_ok=("覆盖" in t))
            else:
                shutil.copy2(str(src), str(dst))
            action = "复制"
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "backend": "local_fs_ops",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:120])}
    return {"ok": True,
            "answer": "已%s %s → %s" % (action, src.name, str(dst.relative_to(_root()))),
            "backend": "local_fs_ops", "detail": action,
            "path": str(dst.relative_to(_root()))}


def _answer_self_check(question: str, answer: str, timeout: float = 8.0) -> bool:
    """Fast remote plausibility check for long answers (OK / BAD)."""
    prompt = (
        "Is the candidate answer relevant and directly answering the question? "
        "Reply only OK or BAD.\nQuestion: " + str(question)[:600]
        + "\nCandidate: " + str(answer)[:1200])
    raw = _direct_remote_answer(prompt, max_tokens=6, timeout=timeout).lower()
    return "bad" not in raw


def _safe_json_read_task(text: str):
    """Read a nested field from a workspace JSON file."""
    import json as _json
    import re
    t = str(text or "").strip()
    if not t or ".json" not in t:
        return None
    if not any(k in t for k in ("读取", "查看", "查询", "取", "的字段")):
        return None
    mf = re.search(r"([\w./\\-]+\.json)", t)
    if not mf:
        return None
    p = _safe_path(mf.group(1))
    if p is None or not p.is_file():
        return {"ok": False, "backend": "local_json",
                "error": "file_not_found:" + mf.group(1)}
    mkey = re.search(r"(?:的|字段|键|key)\s*[\"“'']?([A-Za-z0-9_./\\-]{1,120})[\"”'']?", t)
    if not mkey:
        return None
    key = mkey.group(1).strip().strip(".")
    try:
        data = _json.loads(p.read_text(encoding="utf-8", errors="replace"))
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "backend": "local_json",
                "error": "bad_json: %s" % str(exc)[:120]}
    cur = data
    for part in key.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        else:
            return {"ok": False, "backend": "local_json",
                    "error": "field_not_found:" + key}
    try:
        shown = _json.dumps(cur, ensure_ascii=False)
    except Exception:
        shown = str(cur)
    return {"ok": True, "answer": "%s = %s" % (key, shown[:3000]),
            "backend": "local_json", "detail": "json_field",
            "path": str(p.relative_to(_root())), "key": key}


def _safe_json_write_task(text: str):
    """Set a nested JSON field (backup + validation)."""
    import json as _json
    import re
    import time as _t
    t = str(text or "").strip()
    if not t or ".json" not in t:
        return None
    if not any(k in t for k in ("设为", "设置为", "改成", "改为", "写入", "赋值")):
        return None
    mf = re.search(r"([\w./\\-]+\.json)", t)
    if not mf:
        return None
    p = _safe_path(mf.group(1))
    if p is None or not p.is_file():
        return {"ok": False, "backend": "local_json",
                "error": "file_not_found:" + mf.group(1)}
    mk = re.search(r"(?:的|字段|键|key)\s*[\"“'']?([A-Za-z0-9_./\\-]{1,120})[\"”'']?", t)
    mv = re.search(r"(?:设为|设置为|改成|改为|写入|赋值)\s*[\"“'']?(.{1,500}?)[\"”'']?\s*$", t)
    if not mk or not mv:
        return None
    key = mk.group(1).strip().strip(".")
    rawval = mv.group(1).strip().strip('"“”\'')
    try:
        val = _json.loads(rawval)
    except Exception:
        val = rawval
    try:
        data = _json.loads(p.read_text(encoding="utf-8", errors="replace"))
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "backend": "local_json",
                "error": "bad_json: %s" % str(exc)[:120]}
    parts = key.split(".")
    cur = data
    for part in parts[:-1]:
        if not isinstance(cur, dict):
            return {"ok": False, "backend": "local_json",
                    "error": "parent_not_object:" + key}
        if part not in cur:
            cur[part] = {}
        cur = cur[part]
    if not isinstance(cur, dict):
        return {"ok": False, "backend": "local_json",
                "error": "parent_not_object:" + key}
    cur[parts[-1]] = val
    bdir = _root() / "dgtf_memory" / "backups" / "file_edit"
    bdir.mkdir(parents=True, exist_ok=True)
    bak = bdir / ("%s_%s" % (_t.strftime("%Y%m%d_%H%M%S"), p.name))
    try:
        bak.write_text(p.read_text(encoding="utf-8", errors="replace"),
                       encoding="utf-8")
        p.write_text(_json.dumps(data, ensure_ascii=False, indent=1),
                     encoding="utf-8")
        _vok, _verr = _validate_artifact(p)
        if not _vok:
            p.write_text(bak.read_text(encoding="utf-8", errors="replace"),
                         encoding="utf-8")
            return {"ok": False, "backend": "local_json",
                    "error": "syntax_invalid_rolled_back: " + _verr}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "backend": "local_json",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:120])}
    return {"ok": True,
            "answer": "已设置 %s = %s（备份 %s）" % (
                key, _json.dumps(val, ensure_ascii=False)[:200],
                str(bak.relative_to(_root()))),
            "backend": "local_json", "detail": "json_set",
            "path": str(p.relative_to(_root())), "key": key,
            "backup": str(bak.relative_to(_root()))}


def _safe_fs_meta_task(text: str):
    """Directory tree / file size / mtime queries."""
    import os as _os
    import re
    import time as _t
    t = str(text or "").strip()
    if not t:
        return None
    mpath = None
    md = re.search(r"([A-Za-z0-9_./\\-]{2,120})\s*(?:目录|文件夹)", t)
    if md:
        mpath = _safe_path(md.group(1))
    if mpath is None:
        mm = re.search(r"([\w./\\-]+\.(?:md|py|json|txt|yaml|yml|toml|cfg|log|csv))", t)
        if mm:
            mpath = _safe_path(mm.group(1))
    if mpath is None:
        mpath = _root()
    if any(k in t for k in ("目录树", "树状", "结构")):
        if not mpath.is_dir():
            return {"ok": False, "backend": "local_fs",
                    "error": "not_a_directory:" + mpath.name}
        lines = []
        base_depth = len(mpath.parts)
        for cur, dirs, files in _os.walk(str(mpath)):
            depth = len(cur.split(_os.sep)) - base_depth
            if depth > 2:
                dirs[:] = []
                continue
            indent = "  " * depth
            lines.append(indent + _os.path.basename(cur) + "/")
            for f in sorted(files)[:30]:
                lines.append(indent + "  " + f)
            if len(lines) > 250:
                break
        return {"ok": True, "answer": "\n".join(lines[:260]),
                "backend": "local_fs", "detail": "dir_tree",
                "path": str(mpath.relative_to(_root())) if mpath != _root() else "."}
    if any(k in t for k in ("多大", "大小", "字节", "KB", "MB", "GB")) and mpath.is_file():
        n = mpath.stat().st_size
        human = ("%.1f MB" % (n / 1024.0 / 1024.0)) if n >= 1024 * 1024 else (
            "%.1f KB" % (n / 1024.0) if n >= 1024 else "%d B" % n)
        return {"ok": True, "answer": "%s 大小：%s（%d 字节）" % (
                    mpath.name, human, n),
                "backend": "local_fs", "detail": "file_size",
                "path": str(mpath.relative_to(_root()))}
    if any(k in t for k in ("修改时间", "更新时间", "mtime")) and mpath.exists():
        ts = mpath.stat().st_mtime
        return {"ok": True, "answer": "%s 修改时间：%s" % (
                    mpath.name, _t.strftime("%Y-%m-%d %H:%M:%S", _t.localtime(ts))),
                "backend": "local_fs", "detail": "file_mtime",
                "path": str(mpath.relative_to(_root()))}
    return None


_DIRECT_CACHE = {}
_DIRECT_CACHE_TTL = 600.0
_DIRECT_CACHE_MAX = 120


def _cache_key(text: str) -> str:
    import re as _re
    return _re.sub(r"\s+", "", str(text or "").strip().lower())[:300]


def _cache_get(text: str):
    import time as _t
    key = _cache_key(text)
    hit = _DIRECT_CACHE.get(key)
    if not hit:
        return None
    ts, payload = hit
    if _t.time() - ts > _DIRECT_CACHE_TTL:
        _DIRECT_CACHE.pop(key, None)
        return None
    return payload


def _cache_put(text: str, payload: dict) -> None:
    import time as _t
    key = _cache_key(text)
    if not key:
        return
    if len(_DIRECT_CACHE) >= _DIRECT_CACHE_MAX:
        try:
            oldest = min(_DIRECT_CACHE, key=lambda k: _DIRECT_CACHE[k][0])
            _DIRECT_CACHE.pop(oldest, None)
        except Exception:
            _DIRECT_CACHE.clear()
    _DIRECT_CACHE[key] = (_t.time(), payload)


def _project_overview_task(text: str):
    """Deterministic project overview from README / top dirs / releases."""
    import re
    import time as _t
    t = str(text or "").strip()
    keys = ("介绍这个项目", "项目概况", "项目简介", "这个项目是做什么",
            "项目是做什么", "项目架构", "项目结构", "介绍项目")
    if not t:
        return None
    if not (any(k in t for k in keys) or ("介绍" in t and "项目" in t)):
        return None
    root = _root()
    parts = []
    readme = root / "README.md"
    if readme.is_file():
        raw = readme.read_text(encoding="utf-8", errors="replace")
        lines = [x.strip() for x in raw.splitlines() if x.strip()]
        title = lines[0].lstrip("# ").strip() if lines else readme.name
        intro = " ".join(lines[1:6])[:500]
        parts.append("## 项目\n%s\n%s" % (title, intro))
    try:
        dirs = sorted([d.name for d in root.iterdir()
                       if d.is_dir() and not d.name.startswith(".")
                       and d.name not in ("dgtf_memory", "outputs", "node_modules")])
        parts.append("## 顶层目录\n" + "、".join(dirs[:25]))
    except Exception:
        pass
    try:
        rel_dir = root / "docs" / "releases"
        rels = sorted([x.name for x in rel_dir.glob("app-V*.md")])
        if rels:
            parts.append("## 最新发布\n" + rels[-1])
    except Exception:
        pass
    try:
        rep_dir = root / "docs" / "reports"
        reps = sorted([x.name for x in rep_dir.glob("stability_round*.md")])
        if reps:
            parts.append("## 最新稳定性报告\n" + reps[-1])
    except Exception:
        pass
    if not parts:
        return None
    body = "\n\n".join(parts)[:3000]
    if any(k in t for k in ("架构", "模块", "技术栈", "详细", "原理", "组成")):
        _ans = _direct_remote_answer(
            "请基于以下真实项目事实回答用户问题，不要编造未提供的事实。\n"
            "用户问题：" + t + "\n---项目事实---\n" + body)
        if _ans:
            return {"ok": True, "answer": _ans,
                    "backend": "local_project_remote",
                    "detail": "project_overview_remote", "path": "."}
    return {"ok": True, "answer": body,
            "backend": "local_project", "detail": "project_overview",
            "path": "."}


def _code_outline_task(text: str):
    """AST outline of a Python file: classes, methods, functions."""
    import ast
    import re
    t = str(text or "").strip()
    if ".py" not in t:
        return None
    if not any(k in t for k in ("函数", "类", "方法", "大纲", "结构",
                                "接口", "定义", "outline")):
        return None
    mf = re.search(r"([\w./\\-]+\.py)", t)
    if not mf:
        return None
    p = _safe_path(mf.group(1))
    if p is None or not p.is_file():
        return {"ok": False, "backend": "local_ast",
                "error": "file_not_found:" + mf.group(1)}
    try:
        src = p.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(src)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "backend": "local_ast",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:120])}
    out = ["%s（%d 行）" % (p.name, src.count("\n") + 1)]
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out.append("  def %s()  L%d" % (node.name, node.lineno))
        elif isinstance(node, ast.ClassDef):
            out.append("  class %s  L%d" % (node.name, node.lineno))
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    out.append("    def %s()  L%d" % (sub.name, sub.lineno))
    return {"ok": True, "answer": "\n".join(out)[:3000],
            "backend": "local_ast", "detail": "code_outline",
            "path": str(p.relative_to(_root())),
            "count": len(out) - 1}


def _safe_read_range_task(text: str):
    """Read a line range from a workspace text file (with line numbers)."""
    import re
    t = str(text or "").strip()
    mf = re.search(
        r"([\w./\\-]+\.(?:md|py|json|txt|yaml|yml|toml|cfg|log|js|ts|css|html|csv))", t)
    if not mf:
        return None
    mr = re.search(r"第\s*(\d+)\s*(?:行)?\s*(?:到|至|-|~)\s*(?:第)?\s*(\d+)\s*行?", t)
    if not mr:
        return None
    p = _safe_path(mf.group(1))
    if p is None or not p.is_file():
        return {"ok": False, "backend": "local_fs",
                "error": "file_not_found:" + mf.group(1)}
    try:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "backend": "local_fs",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:120])}
    a = max(1, int(mr.group(1)))
    b = min(len(lines), int(mr.group(2)))
    if a > len(lines) or b < a:
        return {"ok": False, "backend": "local_fs",
                "error": "line_out_of_range:%d-%d/%d" % (a, b, len(lines))}
    body = "\n".join("%d\t%s" % (i, lines[i - 1]) for i in range(a, b + 1))
    return {"ok": True, "answer": body[:4000],
            "backend": "local_fs", "detail": "read_range",
            "path": str(p.relative_to(_root())),
            "start": a, "end": b, "total": len(lines)}


def _safe_tail_task(text: str):
    """Show the last N lines of a text/log file."""
    import re
    t = str(text or "").strip()
    mf = re.search(
        r"([\w./\\-]+\.(?:md|py|json|txt|yaml|yml|toml|cfg|log|js|ts|css|html|csv|log\.\d+))", t)
    if not mf:
        return None
    if not any(k in t for k in ("最后", "末尾", "tail", "尾部")):
        return None
    mn = re.search(r"(?:最后|末尾|tail)\s*(\d{1,4})\s*行?", t)
    n = int(mn.group(1)) if mn else 20
    n = max(1, min(500, n))
    p = _safe_path(mf.group(1))
    if p is None or not p.is_file():
        return {"ok": False, "backend": "local_fs",
                "error": "file_not_found:" + mf.group(1)}
    try:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "backend": "local_fs",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:120])}
    start = max(1, len(lines) - n + 1)
    body = "\n".join("%d\t%s" % (i, lines[i - 1])
                     for i in range(start, len(lines) + 1))
    return {"ok": True, "answer": body[-4000:],
            "backend": "local_fs", "detail": "tail",
            "path": str(p.relative_to(_root())),
            "start": start, "end": len(lines), "total": len(lines)}


def _safe_table_task(text: str):
    """CSV/JSONL summary: row count, columns/keys, first rows."""
    import csv
    import json as _json
    import re
    t = str(text or "").strip()
    mf = re.search(r"([\w./\\-]+\.(?:csv|jsonl|ndjson))", t)
    if not mf:
        return None
    if not any(k in t for k in ("行数", "多少行", "多少条", "列名", "列",
                                "表头", "前", "摘要", "统计", "字段", "概况")):
        return None
    p = _safe_path(mf.group(1))
    if p is None or not p.is_file():
        return {"ok": False, "backend": "local_table",
                "error": "file_not_found:" + mf.group(1)}
    suffix = p.suffix.lower()
    try:
        if suffix == ".csv":
            header, data, count = None, [], 0
            with p.open("r", encoding="utf-8-sig", errors="replace",
                        newline="") as fh:
                for row in csv.reader(fh):
                    if header is None:
                        header = row
                        continue
                    count += 1
                    if len(data) < 5:
                        data.append(row)
            cols = len(header or [])
            lines = ["CSV %s：数据行 %d，列 %d" % (p.name, count, cols)]
            if header:
                lines.append("列名：" + ", ".join(str(x) for x in header[:30]))
            for i, row in enumerate(data, 1):
                lines.append("  %d) %s" % (i, " | ".join(
                    str(x) for x in row[:30])))
            return {"ok": True, "answer": "\n".join(lines)[:4000],
                    "backend": "local_table", "detail": "csv_summary",
                    "path": str(p.relative_to(_root())),
                    "rows": count, "cols": cols}
        # JSONL / NDJSON
        count, keys, sample = 0, set(), []
        with p.open("r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    d = _json.loads(line)
                except Exception:
                    continue
                count += 1
                if isinstance(d, dict):
                    keys.update(str(k) for k in d.keys())
                if len(sample) < 3:
                    sample.append(d)
        lines = ["JSONL %s：有效对象 %d" % (p.name, count)]
        if keys:
            lines.append("字段：" + ", ".join(sorted(keys)[:40]))
        for i, d in enumerate(sample, 1):
            lines.append("  %d) %s" % (i, _json.dumps(d, ensure_ascii=False)[:300]))
        return {"ok": True, "answer": "\n".join(lines)[:4000],
                "backend": "local_table", "detail": "jsonl_summary",
                "path": str(p.relative_to(_root())),
                "rows": count, "keys": sorted(keys)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "backend": "local_table",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:120])}


_TOOLCHAIN_CACHE = {}


def _dsh_toolchain():
    """Locate bundled node/pnpm without relying on PATH."""
    from pathlib import Path
    if _TOOLCHAIN_CACHE:
        return _TOOLCHAIN_CACHE
    import shutil
    home = Path.home()
    node = ""
    pnpm = ""
    try:
        for pat in (".dsh/dsh-runtimes/*/dependencies/node/bin/node.exe",
                    "dsh-runtimes/*/dependencies/node/bin/node.exe"):
            for p in home.glob(pat):
                node = str(p)
                break
            if node:
                break
        for pat in (".dsh/dsh-runtimes/*/dependencies/pnpm/bin/pnpm.mjs",
                    "dsh-runtimes/*/dependencies/pnpm/bin/pnpm.mjs"):
            for p in home.glob(pat):
                pnpm = str(p)
                break
            if pnpm:
                break
    except Exception:
        pass
    if not node:
        node = shutil.which("node") or ""
    if not pnpm:
        pnpm = shutil.which("pnpm") or ""
    go = ""
    java = ""
    try:
        tcroot = _root() / "dgtf_memory" / "toolchains"
        gp = tcroot / "go" / "bin" / "go.exe"
        if gp.is_file():
            go = str(gp)
        for jp in tcroot.glob("java*/bin/java.exe"):
            java = str(jp)
            break
    except Exception:
        pass
    if not go:
        go = shutil.which("go") or ""
    if not java:
        java = shutil.which("java") or ""
    gcc = gxx = make = dotnet = cargo = ""
    try:
        import os as _os
        la = _os.environ.get("LOCALAPPDATA") or ""
        if la:
            from pathlib import Path as _P
            for gp in _P(la).glob("Microsoft/WinGet/Packages/*WinLibs*/mingw64/bin/gcc.exe"):
                gcc = str(gp)
                gxx = str(gp.parent / "g++.exe")
                make = str(gp.parent / "mingw32-make.exe")
                break
        tcroot = _root() / "dgtf_memory" / "toolchains"
        dp = tcroot / "dotnet" / "dotnet.exe"
        if dp.is_file():
            dotnet = str(dp)
        cp = tcroot / "cargo" / "bin" / "cargo.exe"
        if not cp.is_file():
            cp = Path.home() / ".cargo" / "bin" / "cargo.exe"
        if cp.is_file():
            cargo = str(cp)
    except Exception:
        pass
    if not gcc:
        gcc = shutil.which("gcc") or ""
    if not gxx:
        gxx = shutil.which("g++") or ""
    if not make:
        make = shutil.which("mingw32-make") or shutil.which("make") or ""
    if not dotnet:
        dotnet = shutil.which("dotnet") or ""
    if not cargo:
        cargo = shutil.which("cargo") or ""
    _TOOLCHAIN_CACHE.update({"node": node, "pnpm": pnpm,
                             "go": go, "java": java, "gcc": gcc,
                             "gxx": gxx, "make": make, "dotnet": dotnet,
                             "cargo": cargo})
    return _TOOLCHAIN_CACHE


def _engineering_argv(text: str):
    """Parse a safe engineering command. Returns dict or None."""
    from pathlib import Path
    import shlex
    import sys
    t = str(text or "").strip()
    if not t:
        return None
    cwd = _root()
    mc = re.search(r"(?:在|目录\s*[:：])\s*[\"']?([\w./\\-]{1,200})[\"']?\s*"
                   r"(?:目录)?\s*(?:下|中)?\s*(?:运行|执行|安装|构建|编译|打包|初始化)",
                   t)
    if mc:
        pp = _safe_path(mc.group(1))
        if pp is None or not pp.is_dir():
            return {"error": "path_outside_workspace"}
        cwd = pp
    cmd = ""
    mq = re.search(r"[\"']([^\"']{2,300})[\"']", t)
    if mq:
        cmd = mq.group(1).strip()
    else:
        mk = re.search(r"(?:运行|执行|安装|构建|编译|打包|初始化)\s*[:：]?\s*"
                       r"((?:pnpm|npm|node|python|py|pip|cmake|dotnet)\s+"
                       r"[^，。；\n]{1,250})", t)
        if mk:
            cmd = mk.group(1).strip()
        elif re.match(r"^(?:pnpm|npm|node|python|py|pip|cmake|dotnet)\s+", t):
            cmd = t
    cmd = re.sub(r"[\u4e00-\u9fff].*$", "", str(cmd or "")).strip().strip("\"'")
    if not cmd or any(ch in cmd for ch in (";", "&", "|", ">", "<", "$", "\n", "\r")):
        return None
    try:
        argv = shlex.split(cmd, posix=False)
    except Exception:
        return None
    if not argv:
        return None
    argv = [str(x).strip('"') for x in argv]
    exe = argv[0].lower()
    tc = _dsh_toolchain()
    node = str(tc.get("node") or "")
    pnpm = str(tc.get("pnpm") or "")

    if exe == "node":
        if len(argv) == 2 and argv[1] in ("--version", "-v"):
            return {"argv": [node or "node", "--version"], "cwd": cwd,
                    "detail": "node_version"}
        if len(argv) == 2 and argv[1].lower().endswith((".js", ".mjs", ".cjs")):
            _sp0 = Path(argv[1]) if Path(argv[1]).is_absolute() else (cwd / argv[1])
            sp = _safe_path(str(_sp0))
            if sp is None or not sp.is_file():
                return {"error": "script_not_found"}
            return {"argv": [node or "node", str(sp)], "cwd": cwd,
                    "detail": "node_script"}
        return {"error": "node_command_not_allowed"}

    if exe in ("pnpm", "npm"):
        if exe == "npm":
            return {"error": "npm_unavailable_use_pnpm"}
        if len(argv) == 2 and argv[1] in ("--version", "-v"):
            return {"argv": [node, pnpm, "--version"], "cwd": cwd,
                    "detail": "pnpm_version"}
        sub = argv[1] if len(argv) > 1 else ""
        rest = argv[2:]
        if sub in ("install", "i"):
            allowed_flags = {"--frozen-lockfile", "--prefer-offline",
                             "--ignore-scripts", "--prod", "--dev"}
            if any(not x.startswith("-") or x not in allowed_flags for x in rest):
                return {"error": "pnpm_install_flag_not_allowed"}
            if not (cwd / "package.json").is_file():
                return {"error": "package_json_required"}
            return {"argv": [node, pnpm, "install"] + rest, "cwd": cwd,
                    "detail": "pnpm_install"}
        if sub == "add":
            pkgs = [x for x in rest if not x.startswith("-")]
            if not pkgs or len(pkgs) > 8 or any(
                    not re.fullmatch(r"@?[A-Za-z0-9][\w@./-]{0,80}", x)
                    for x in pkgs):
                return {"error": "pnpm_add_package_invalid"}
            bad = [x for x in rest if x.startswith("-")
                   and x not in ("-D", "--save-dev", "-O", "--save-optional")]
            if bad:
                return {"error": "pnpm_add_flag_not_allowed"}
            if not (cwd / "package.json").is_file():
                return {"error": "package_json_required"}
            return {"argv": [node, pnpm, "add"] + rest, "cwd": cwd,
                    "detail": "pnpm_add"}
        if sub in ("run", "run-script"):
            script = rest[0] if rest else ""
            if script not in ("build", "test", "lint", "typecheck", "format",
                              "coverage"):
                return {"error": "pnpm_script_not_allowed"}
            if len(rest) > 1:
                return {"error": "pnpm_script_args_not_allowed"}
            return {"argv": [node, pnpm, "run", script], "cwd": cwd,
                    "detail": "pnpm_run_" + script}
        if sub in ("build", "test", "lint"):
            return {"argv": [node, pnpm, "run", sub], "cwd": cwd,
                    "detail": "pnpm_run_" + sub}
        return {"error": "pnpm_command_not_allowed"}

    if exe in ("python", "python3", "py", "pip"):
        if exe == "pip":
            argv = ["python", "-m", "pip"] + argv[1:]
            exe = "python"
        if len(argv) >= 3 and argv[1] == "-m" and argv[2] == "venv":
            if len(argv) != 4:
                return {"error": "venv_args_not_allowed"}
            _vd0 = Path(argv[3]) if Path(argv[3]).is_absolute() else (cwd / argv[3])
            vd = _safe_path(str(_vd0))
            if vd is None or vd.parent != cwd:
                return {"error": "venv_path_outside_project"}
            return {"argv": [sys.executable, "-m", "venv", str(vd)],
                    "cwd": cwd, "detail": "venv_create"}
        if len(argv) >= 3 and argv[1] == "-m" and argv[2] == "pip":
            rest = argv[3:]
            venv_py = cwd / ".venv" / "Scripts" / "python.exe"
            if not venv_py.is_file():
                return {"error": "venv_required"}
            if len(rest) >= 2 and rest[0] == "install":
                pkgs = rest[1:]
                if not pkgs:
                    return {"error": "pip_target_required"}
                if any(x in ("--user", "--global", "-U", "--upgrade")
                       for x in pkgs):
                    return {"error": "pip_flag_not_allowed"}
                if len(pkgs) == 2 and pkgs[0] == "-r":
                    rp = _safe_path(str(cwd / pkgs[1]))
                    if rp is None or not rp.is_file():
                        return {"error": "requirements_not_found"}
                    return {"argv": [str(venv_py), "-m", "pip", "install",
                                     "-r", str(rp)], "cwd": cwd,
                            "detail": "pip_install_requirements"}
                if len(pkgs) > 12 or any(
                        not re.fullmatch(r"[A-Za-z0-9][\w.@/+-]{0,80}", x)
                        for x in pkgs):
                    return {"error": "pip_package_invalid"}
                return {"argv": [str(venv_py), "-m", "pip", "install"] + pkgs,
                        "cwd": cwd, "detail": "pip_install"}
            if rest == ["--version"]:
                return {"argv": [str(venv_py), "-m", "pip", "--version"],
                        "cwd": cwd, "detail": "venv_pip_version"}
            return {"error": "venv_pip_command_not_allowed"}
        if len(argv) >= 3 and argv[1] == "-m" and argv[2] == "build":
            if not (cwd / "pyproject.toml").is_file():
                return {"error": "pyproject_required"}
            venv_py = cwd / ".venv" / "Scripts" / "python.exe"
            if not venv_py.is_file():
                return {"error": "venv_required"}
            return {"argv": [str(venv_py), "-m", "build"], "cwd": cwd,
                    "detail": "python_build"}
        return {"error": "python_engineering_command_not_allowed"}

    if exe == "cmake":
        rest = argv[1:]
        if len(rest) == 4 and rest[0] == "-S" and rest[1] in (".", "./") \
                and rest[2] == "-B" and re.fullmatch(r"[\w./-]{1,80}", rest[3]):
            if not (cwd / "CMakeLists.txt").is_file():
                return {"error": "cmake_lists_required"}
            bd = _safe_path(str(cwd / rest[3]))
            if bd is None:
                return {"error": "cmake_build_dir_outside"}
            return {"argv": ["cmake", "-S", str(cwd), "-B", str(bd)],
                    "cwd": cwd, "detail": "cmake_configure"}
        if len(rest) >= 3 and rest[0] == "--build" and re.fullmatch(
                r"[\w./-]{1,80}", rest[1]):
            return {"argv": ["cmake", "--build", rest[1]], "cwd": cwd,
                    "detail": "cmake_build"}
        return {"error": "cmake_command_not_allowed"}

    if exe == "dotnet":
        if len(argv) == 2 and argv[1] in ("--version", "--info"):
            return {"argv": ["dotnet", argv[1]], "cwd": cwd,
                    "detail": "dotnet_version"}
        return {"error": "dotnet_sdk_missing"}
    return None


def _safe_engineering_task(text: str):
    """Execute project-local dependency install/build commands (allowlisted)."""
    from pathlib import Path
    import os
    import subprocess
    spec = _engineering_argv(text)
    if spec is None:
        return None
    if spec.get("error"):
        return {"ok": False, "backend": "local_engineering",
                "error": str(spec.get("error"))}
    argv = spec["argv"]
    cwd = str(spec["cwd"])
    env = dict(os.environ)
    tc = _dsh_toolchain()
    node_dir = str(Path(tc.get("node") or "").parent)
    if node_dir and node_dir not in env.get("PATH", ""):
        env["PATH"] = str(Path(node_dir).parent) + os.pathsep + \
            node_dir + os.pathsep + env.get("PATH", "")
    for _k in ("gcc", "dotnet", "cargo", "go", "java"):
        _p = str(tc.get(_k) or "")
        if _p:
            env["PATH"] = str(Path(_p).parent) + os.pathsep + env.get("PATH", "")
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env.setdefault("npm_config_registry", "https://registry.npmmirror.com")
    env.setdefault("DOTNET_CLI_TELEMETRY_OPTOUT", "1")
    env.setdefault("DOTNET_NOLOGO", "1")
    try:
        cp = subprocess.run(argv, cwd=cwd, capture_output=True, text=True,
                            encoding="utf-8", errors="replace",
                            timeout=300, env=env)
    except subprocess.TimeoutExpired:
        return {"ok": False, "backend": "local_engineering",
                "error": "timeout_300s", "command": " ".join(argv)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "backend": "local_engineering",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:120]),
                "command": " ".join(argv)}
    out = ((cp.stdout or "") + ("\n" + cp.stderr if cp.stderr else "")).strip()
    return {"ok": cp.returncode == 0, "answer": out[:4000] or "(无输出)",
            "backend": "local_engineering",
            "detail": str(spec.get("detail") or "engineering"),
            "exit_code": cp.returncode, "command": " ".join(argv),
            "cwd": cwd}

def _frontend_scaffold_task(text: str):
    """Create a zero-dependency static frontend project with build hooks."""
    import json
    import re
    t = str(text or "").strip()
    if not re.search(r"(?:创建|新建|搭建|生成|初始化).*(?:前端|网页|Web|web|前端项目)", t):
        return None
    m = re.search(r"(?:前端项目|前端|网页)\s*[：:]?\s*[\"']?([A-Za-z0-9_][\w-]{1,39})", t)
    name = (m.group(1) if m else "").strip()
    if not name:
        return None
    base = _root() / "projects"
    mb = re.search(r"(?:在|放到|生成到)\s*[\"']?([\w./\\-]{2,120})[\"']?\s*(?:目录|下)", t)
    if mb:
        bp = _safe_path(mb.group(1))
        if bp is None:
            return {"ok": False, "backend": "local_frontend",
                    "error": "path_outside_workspace"}
        base = bp
    proj = base / name
    if proj.exists():
        return {"ok": False, "backend": "local_frontend",
                "error": "project_exists:" + str(proj.relative_to(_root()))}
    try:
        (proj / "scripts").mkdir(parents=True)
        title = name.replace("-", " ").replace("_", " ")
        (proj / "index.html").write_text(
            "<!doctype html>\n<html lang=\"zh-CN\">\n<head>\n"
            "  <meta charset=\"utf-8\">\n"
            "  <meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">\n"
            "  <title>" + title + " · SA Frontend</title>\n"
            "  <link rel=\"stylesheet\" href=\"styles.css\">\n"
            "  <link rel=\"icon\" href=\"favicon.svg\">\n"
            "</head>\n<body>\n  <main class=\"card\">\n"
            "    <h1 id=\"title\">" + title + "</h1>\n"
            "    <p id=\"subtitle\">由 SA 生成的可运行前端项目</p>\n"
            "    <button id=\"counter\" type=\"button\">点击计数</button>\n"
            "    <p>当前计数：<strong id=\"count\">0</strong></p>\n"
            "  </main>\n  <script src=\"app.js\"></script>\n"
            "</body>\n</html>\n", encoding="utf-8")
        (proj / "styles.css").write_text(
            ":root{color-scheme:light}body{margin:0;min-height:100vh;display:grid;"
            "place-items:center;font-family:system-ui,Segoe UI,sans-serif;"
            "background:linear-gradient(135deg,#eef2ff,#f8fafc)}"
            ".card{background:#fff;padding:40px 48px;border-radius:18px;"
            "box-shadow:0 20px 60px rgba(15,23,42,.16);text-align:center}"
            "h1{margin:0 0 8px}#subtitle{color:#64748b;margin:0 0 24px}"
            "button{font-size:16px;padding:10px 18px;border:0;border-radius:10px;"
            "background:#2563eb;color:#fff;cursor:pointer}"
            "button:hover{background:#1d4ed8}#count{font-size:22px}\n",
            encoding="utf-8")
        (proj / "app.js").write_text(
            "(function () {\n"
            "  var n = 0;\n"
            "  var count = document.getElementById('count');\n"
            "  var btn = document.getElementById('counter');\n"
            "  if (btn && count) btn.addEventListener('click', function () {\n"
            "    n += 1; count.textContent = String(n);\n"
            "  });\n"
            "})();\n", encoding="utf-8")
        (proj / "favicon.svg").write_text(
            "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'>"
            "<rect width='32' height='32' rx='8' fill='#2563eb'/>"
            "<text x='16' y='22' font-size='16' text-anchor='middle' "
            "fill='#fff'>SA</text></svg>\n", encoding="utf-8")
        (proj / "scripts" / "build.js").write_text(
            "const fs = require('fs');\n"
            "const path = require('path');\n"
            "const root = path.join(__dirname, '..');\n"
            "const dist = path.join(root, 'dist');\n"
            "fs.mkdirSync(dist, {recursive: true});\n"
            "for (const f of ['index.html', 'styles.css', 'app.js', 'favicon.svg']) {\n"
            "  fs.copyFileSync(path.join(root, f), path.join(dist, f));\n"
            "}\n"
            "if (!fs.existsSync(path.join(dist, 'index.html'))) {\n"
            "  throw new Error('build failed: index.html missing');\n"
            "}\n"
            "console.log('BUILD_OK', dist);\n", encoding="utf-8")
        (proj / "package.json").write_text(json.dumps({
            "name": name, "private": True, "version": "0.1.0",
            "scripts": {"build": "node scripts/build.js",
                        "test": "node scripts/build.js"}}, ensure_ascii=False,
            indent=2) + "\n", encoding="utf-8")
        (proj / "README.md").write_text(
            "# " + name + "\n\n由 SA 生成的零依赖前端项目。\n\n"
            "## 构建\n\n运行：pnpm run build\n\n"
            "## 浏览器 E2E\n\n对 SA 说：对 projects/" + name + " 做浏览器 E2E\n",
            encoding="utf-8")
        (proj / "ACCEPTANCE.md").write_text(
            "# 验收标准\n\n- [ ] 页面标题包含项目名\n- [ ] 按钮存在\n"
            "- [ ] 点击后计数从 0 变 1\n- [ ] 浏览器控制台无 SEVERE 错误\n"
            "- [ ] 构建产物 dist/index.html 存在\n", encoding="utf-8")
    except Exception as exc:
        return {"ok": False, "backend": "local_frontend",
                "error": type(exc).__name__ + ": " + str(exc)[:140]}
    rel = str(proj.relative_to(_root()))
    return {"ok": True, "backend": "local_frontend", "detail": "scaffold_static",
            "path": rel,
            "answer": ("已创建前端项目 " + rel + "\n文件：index.html / styles.css / "
                       "app.js / scripts/build.js / package.json / README.md / ACCEPTANCE.md\n"
                       "构建：pnpm run build\nE2E：对 " + rel + " 做浏览器 E2E")}

def _frontend_e2e_task(text: str):
    """Serve a workspace frontend and run headless Edge E2E checks."""
    import os
    from pathlib import Path
    import re
    t = str(text or "").strip()
    if not re.search(r"(?:浏览器\s*E2E|浏览器验收|端到端测试|E2E\s*测试|页面验收)", t,
                     re.I):
        return None
    mq = re.search(r"[\"']([^\"']{2,160})[\"']", t)
    m = mq or re.search(
        r"([A-Za-z]:[\\/][^\"'\s]{2,160}|[\w./\\-]*[\\/][\w./\\-]{1,160})", t)
    target = None
    if m:
        target = _safe_path(m.group(1))
    if target is None:
        return {"ok": False, "backend": "local_frontend",
                "error": "project_path_required"}
    proj = target if target.is_dir() else target.parent
    index = proj / "index.html"
    if not index.is_file():
        return {"ok": False, "backend": "local_frontend",
                "error": "index_html_not_found"}
    try:
        from selenium import webdriver
        from selenium.webdriver.edge.options import Options
    except Exception as exc:
        return {"ok": False, "backend": "local_frontend",
                "error": "selenium_unavailable:" + str(exc)[:120]}
    edge = os.getenv("DGTF_EDGE") or r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    if not Path(edge).is_file():
        return {"ok": False, "backend": "local_frontend", "error": "edge_not_found"}
    import http.server
    import threading
    import time as _time

    class _Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=str(proj), **kw)

        def log_message(self, *a):
            pass

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    th = threading.Thread(target=httpd.serve_forever, daemon=True)
    port = httpd.server_address[1]
    th.start()
    drv = None
    checks = []
    shot = ""
    try:
        o = Options()
        o.add_argument("--headless=new")
        o.add_argument("--disable-gpu")
        o.add_argument("--no-sandbox")
        o.add_argument("--window-size=1280,900")
        o.add_argument("--allow-insecure-localhost")
        o.add_argument("--ignore-certificate-errors")
        try:
            o.set_capability("goog:loggingPrefs", {"browser": "ALL"})
        except Exception:
            pass
        drv = webdriver.Edge(options=o)
        drv.set_page_load_timeout(20)
        _tload = _time.time()
        drv.get("http://127.0.0.1:%d/index.html" % port)
        _load_ms = round((_time.time() - _tload) * 1000)
        checks.append({"name": "load_budget", "ok": _load_ms < 5000,
                       "detail": _load_ms})
        _time.sleep(0.8)
        title = str(drv.title or "")
        checks.append({"name": "title", "ok": bool(title.strip()),
                       "detail": title[:120]})
        body = str(drv.execute_script(
            "return document.body ? document.body.innerText : ''"))
        checks.append({"name": "body", "ok": len(body.strip()) > 0,
                       "detail": body[:200]})
        has_btn = bool(drv.execute_script(
            "return !!document.querySelector('#counter, button')"))
        checks.append({"name": "button", "ok": True,
                       "detail": "present" if has_btn else "optional"})
        if has_btn:
            before = str(drv.execute_script(
                "return (document.querySelector('#count')||{}).textContent||''"))
            drv.execute_script(
                "var b=document.querySelector('#counter, button'); if(b)b.click();")
            _time.sleep(0.2)
            after = str(drv.execute_script(
                "return (document.querySelector('#count')||{}).textContent||''"))
            checks.append({"name": "counter_click",
                           "ok": (before != after) if after else True,
                           "detail": repr(before) + " -> " + repr(after)})
        logs = []
        try:
            logs = drv.get_log("browser") or []
        except Exception:
            pass
        severe = [x for x in logs if str(x.get("level")) == "SEVERE"
                  and "favicon.ico" not in str(x.get("message") or "")]
        checks.append({"name": "console_no_severe", "ok": not severe,
                       "detail": str(severe[:3])[:300]})
        try:
            ev = _root() / "docs" / "reports"
            ev.mkdir(parents=True, exist_ok=True)
            shot_p = ev / ("frontend_e2e_" + proj.name[:30] + "_" +
                           _time.strftime("%Y%m%d_%H%M%S") + ".png")
            drv.save_screenshot(str(shot_p))
            shot = str(shot_p.relative_to(_root()))
        except Exception:
            pass
    except Exception as exc:
        return {"ok": False, "backend": "local_frontend",
                "error": type(exc).__name__ + ": " + str(exc)[:160]}
    finally:
        try:
            if drv is not None:
                drv.quit()
        except Exception:
            pass
        try:
            httpd.shutdown()
        except Exception:
            pass
        try:
            httpd.server_close()
        except Exception:
            pass
    ok = all(bool(x.get("ok")) for x in checks)
    rel = str(proj.relative_to(_root()))
    lines = ["浏览器 E2E " + rel + "：" + ("PASS" if ok else "FAIL")]
    for x in checks:
        lines.append("  " + ("PASS" if x.get("ok") else "FAIL") + " " +
                     str(x.get("name")) + " " + str(x.get("detail") or ""))
    if shot:
        lines.append("截图：" + shot)
    return {"ok": ok, "backend": "local_frontend", "detail": "browser_e2e",
            "path": rel, "checks": checks, "screenshot": shot,
            "load_ms": _load_ms if '_load_ms' in locals() else None,
            "answer": "\n".join(lines)[:4000]}


def _product_name(text: str):
    import re
    t = str(text or "")
    m = re.search(r"(?:产品|项目)(?:任务|验收)?\s*[：:]?\s*[\"']?([A-Za-z0-9_][\w-]{1,39})", t)
    return (m.group(1) if m else "").strip()


def _split_items(raw: str):
    import re
    raw = str(raw or "").strip()
    if not raw:
        return []
    parts = re.split(r"[；;\n]+|(?<=[。])\s*", raw)
    return [p.strip(" ，。;；") for p in parts if p.strip(" ，。;；")]


def _product_create_task(text: str):
    """Create product spec/architecture/acceptance/tasks (human defines inputs)."""
    import json
    import re
    t = str(text or "").strip()
    if not re.search(r"(?:创建|新建|立项|初始化|生成).*(?:产品|项目立项)", t):
        return None
    name = _product_name(t)
    if not name:
        return None
    proj = _root() / "projects" / name
    if proj.exists():
        return {"ok": False, "backend": "local_product",
                "error": "project_exists:" + str(proj.relative_to(_root()))}
    req_raw = ""
    acc_raw = ""
    mr = re.search(r"需求\s*[:：]\s*(.+?)(?=\n|验收\s*[:：]|$)", t, re.S)
    if mr:
        req_raw = mr.group(1)
    ma = re.search(r"验收(?:标准)?\s*[:：]\s*(.+)$", t, re.S)
    if ma:
        acc_raw = ma.group(1)
    reqs = _split_items(req_raw) or ["（待人类补充）产品目标与核心需求"]
    accs = _split_items(acc_raw) or ["（待人类补充）验收标准"]
    (proj / "docs").mkdir(parents=True)
    now = __import__("time").strftime("%Y-%m-%dT%H:%M:%S")
    lines = ["# " + name + " · 产品规格", "",
             "- 状态：draft（人类确认后转 approved）",
             "- 创建时间：" + now, "", "## 需求", ""]
    for i, r in enumerate(reqs, 1):
        lines.append("R%d. %s" % (i, r))
    lines += ["", "## 非目标", "", "- （待补充）", "",
              "## 人类决策点", "",
              "- [ ] 需求范围确认", "- [ ] 技术栈确认", "- [ ] 验收标准确认"]
    (proj / "docs" / "PRODUCT_SPEC.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8")
    arch = ["# " + name + " · 架构", "",
            "- 技术栈：待人类确认（Node/Python 静态前端可用）",
            "- 部署目标：待定", "", "## 模块", "",
            "1. docs：需求/架构/验收/任务（本目录）",
            "2. 应用代码：待实现", "3. 测试：单元 + 浏览器 E2E", "",
            "## 数据流", "",
            "需求 → 架构 → 任务 → 实现 → 验收 → 发布", "",
            "## 风险与回滚", "", "- 使用 git 分支与可回滚提交", "- 外部发布需显式门"]
    (proj / "docs" / "ARCHITECTURE.md").write_text(
        "\n".join(arch) + "\n", encoding="utf-8")
    tasks = {"schema": "dgtf.product.tasks.v1", "product": name,
             "updated_at": now, "tasks": [
                 {"id": "T1", "title": "需求规格", "status": "done",
                  "type": "file_exists", "target": "docs/PRODUCT_SPEC.md",
                  "evidence": "created"},
                 {"id": "T2", "title": "架构文档", "status": "done",
                  "type": "file_exists", "target": "docs/ARCHITECTURE.md",
                  "evidence": "created"},
                 {"id": "T3", "title": "验收清单", "status": "done",
                  "type": "file_exists", "target": "docs/ACCEPTANCE.json",
                  "evidence": "created"},
                 {"id": "T4", "title": "产品实现", "status": "pending",
                  "type": "manual", "target": "",
                  "evidence": "等待人类/SA 实现后回填"},
             ]}
    (proj / "docs" / "TASKS.json").write_text(
        json.dumps(tasks, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    criteria = [
        {"id": "A1", "statement": "需求规格存在",
         "check": {"type": "file_exists", "path": "docs/PRODUCT_SPEC.md"},
         "status": "pending"},
        {"id": "A2", "statement": "架构文档存在",
         "check": {"type": "file_exists", "path": "docs/ARCHITECTURE.md"},
         "status": "pending"},
        {"id": "A3", "statement": "任务清单存在",
         "check": {"type": "file_exists", "path": "docs/TASKS.json"},
         "status": "pending"},
        {"id": "A4", "statement": "README 存在",
         "check": {"type": "file_exists", "path": "README.md"},
         "status": "pending"},
    ]
    for i, a in enumerate(accs, 1):
        criteria.append({"id": "A%d" % (i + 4), "statement": a,
                         "check": {"type": "manual"}, "status": "pending"})
    acceptance = {"schema": "dgtf.product.acceptance.v1", "product": name,
                  "updated_at": now, "criteria": criteria}
    (proj / "docs" / "ACCEPTANCE.json").write_text(
        json.dumps(acceptance, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8")
    md = ["# " + name + " · 验收清单", "", "| ID | 标准 | 类型 | 状态 |",
          "|---|---|---|---|"]
    for c in criteria:
        md.append("| %s | %s | %s | %s |" % (
            c["id"], c["statement"], c["check"].get("type"), c["status"]))
    (proj / "docs" / "ACCEPTANCE.md").write_text(
        "\n".join(md) + "\n", encoding="utf-8")
    (proj / "README.md").write_text(
        "# " + name + "\n\n由 SA 创建的产品工作区。\n\n"
        "- 需求：docs/PRODUCT_SPEC.md\n- 架构：docs/ARCHITECTURE.md\n"
        "- 验收：docs/ACCEPTANCE.md\n- 任务：docs/TASKS.json\n\n"
        "下一步：对 SA 说「验收产品 " + name + "」或「运行产品任务 " + name + " T4」。\n",
        encoding="utf-8")
    rel = str(proj.relative_to(_root()))
    return {"ok": True, "backend": "local_product", "detail": "product_create",
            "path": rel,
            "answer": ("已创建产品工作区 " + rel + "\n"
                       "需求 " + str(len(reqs)) + " 条 / 验收 " + str(len(criteria)) +
                       " 条 / 任务 " + str(len(tasks["tasks"])) + " 条\n"
                       "文件：README.md + docs/PRODUCT_SPEC.md + docs/ARCHITECTURE.md + "
                       "docs/ACCEPTANCE.md + docs/ACCEPTANCE.json + docs/TASKS.json")}


def _product_dir_from_text(text: str):
    import re
    m = re.search(r"([\w./\\-]*projects[/\\][\w.-]+)", str(text or ""))
    if m:
        p = _safe_path(m.group(1))
        if p:
            return p
    name = _product_name(text)
    if name:
        p = _safe_path("projects/" + name)
        if p and p.is_dir():
            return p
    return None


def _product_run_task(text: str):
    """Run one TASKS.json task (file_exists/command/e2e/manual)."""
    import json
    import re
    t = str(text or "").strip()
    if not re.search(r"(?:运行|执行|推进).*(?:产品)?任务", t):
        return None
    proj = _product_dir_from_text(t)
    if proj is None:
        return {"ok": False, "backend": "local_product",
                "error": "product_not_found"}
    tf = proj / "docs" / "TASKS.json"
    if not tf.is_file():
        return {"ok": False, "backend": "local_product",
                "error": "tasks_not_found"}
    data = json.loads(tf.read_text(encoding="utf-8"))
    tasks = data.get("tasks") or []
    mt = re.search(r"\bT(\d+)\b", t)
    target = None
    if mt:
        tid = "T" + mt.group(1)
        target = next((x for x in tasks if x.get("id") == tid), None)
    else:
        target = next((x for x in tasks if x.get("status") == "pending"), None)
    if target is None:
        return {"ok": True, "backend": "local_product", "detail": "task_none",
                "answer": "没有待运行任务（可能全部完成或只有 manual 任务）"}
    typ = str(target.get("type") or "manual")
    res = {"ok": False, "detail": "manual"}
    if typ == "file_exists":
        p = _safe_path(str(proj / str(target.get("target") or "")))
        res = {"ok": bool(p and p.exists()), "detail": "file_exists",
               "path": str(target.get("target"))}
    elif typ == "command":
        cmd = str(target.get("target") or "")
        rel = str(proj.relative_to(_root()))
        res = _safe_engineering_task('在 ' + rel + ' 目录运行 "' + cmd + '"') or {
            "ok": False, "detail": "command_rejected"}
    elif typ == "e2e":
        rel = str(proj.relative_to(_root()))
        res = _frontend_e2e_task('对 ' + rel + ' 做浏览器 E2E') or {
            "ok": False, "detail": "e2e_rejected"}
    target["status"] = "done" if res.get("ok") else "failed"
    target["evidence"] = str(res.get("answer") or res.get("detail") or "")[:800]
    target["finished_at"] = __import__("time").strftime("%Y-%m-%dT%H:%M:%S")
    data["updated_at"] = target["finished_at"]
    tf.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    return {"ok": bool(res.get("ok")), "backend": "local_product",
            "detail": "product_task",
            "answer": ("任务 %s %s：%s\n%s" % (
                target.get("id"), target.get("title"),
                "PASS" if res.get("ok") else "FAIL",
                str(res.get("answer") or res.get("error") or "")[:1200]))}


def _product_verify_task(text: str):
    """Evaluate ACCEPTANCE.json checks and write evidence."""
    import json
    import time
    t = str(text or "").strip()
    if not re.search(r"(?:验收|acceptance).*(?:产品|项目|标准)|产品验收", t, re.I):
        return None
    proj = _product_dir_from_text(t)
    if proj is None:
        return {"ok": False, "backend": "local_product",
                "error": "product_not_found"}
    af = proj / "docs" / "ACCEPTANCE.json"
    if not af.is_file():
        return {"ok": False, "backend": "local_product",
                "error": "acceptance_not_found"}
    data = json.loads(af.read_text(encoding="utf-8"))
    rows = []
    for c in data.get("criteria") or []:
        chk = c.get("check") or {}
        typ = str(chk.get("type") or "manual")
        ok = False
        detail = ""
        if typ == "file_exists":
            p = _safe_path(str(proj / str(chk.get("path") or "")))
            ok = bool(p and p.exists())
            detail = str(chk.get("path"))
        elif typ == "text_contains":
            p = _safe_path(str(proj / str(chk.get("path") or "")))
            textw = str(chk.get("text") or "")
            try:
                ok = bool(p and p.is_file() and textw in p.read_text(
                    encoding="utf-8", errors="replace"))
                detail = "contains:" + textw[:60]
            except Exception:
                ok = False
        elif typ == "command":
            cmd = str(chk.get("command") or "")
            rel = str(proj.relative_to(_root()))
            r = _safe_engineering_task('在 ' + rel + ' 目录运行 "' + cmd + '"')
            ok = bool(r and r.get("ok"))
            detail = str((r or {}).get("answer") or "")[:200]
        elif typ == "e2e":
            rel = str(proj.relative_to(_root()))
            r = _frontend_e2e_task('对 ' + rel + ' 做浏览器 E2E')
            ok = bool(r and r.get("ok"))
            detail = str((r or {}).get("screenshot") or "")
        else:
            detail = "manual_pending"
        c["status"] = "pass" if ok else ("pending" if typ == "manual" else "fail")
        c["evidence"] = detail[:500]
        c["checked_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        rows.append(c)
    data["criteria"] = rows
    data["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    af.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    auto = [r for r in rows if (r.get("check") or {}).get("type") != "manual"]
    manual = [r for r in rows if (r.get("check") or {}).get("type") == "manual"]
    passed = [r for r in auto if r.get("status") == "pass"]
    failed = [r for r in auto if r.get("status") == "fail"]
    ok = not failed and len(passed) == len(auto)
    rel = str(proj.relative_to(_root()))
    out = ["产品验收 " + rel + "：" + ("PASS" if ok else "FAIL")]
    for r in rows:
        out.append("  %s %s %s %s" % (r.get("status"), r.get("id"),
                                      r.get("statement"),
                                      str(r.get("evidence") or "")[:100]))
    if manual:
        out.append("人工验收待确认：" + ", ".join(str(r.get("id")) for r in manual))
    return {"ok": ok, "backend": "local_product", "detail": "product_verify",
            "path": rel, "criteria": rows,
            "auto_passed": len(passed), "auto_total": len(auto),
            "manual_pending": len(manual),
            "answer": "\n".join(out)[:4000]}


_TOOLCHAIN_DIR = None


def _toolchains_root():
    from pathlib import Path
    d = _root() / "dgtf_memory" / "toolchains"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _toolchain_manifest() -> dict:
    import json
    from pathlib import Path
    p = _toolchains_root() / "manifest.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {"schema": "dgtf.toolchains.v1", "items": {}}


def _toolchain_save(man: dict) -> None:
    import json
    from pathlib import Path
    p = _toolchains_root() / "manifest.json"
    p.write_text(json.dumps(man, ensure_ascii=False, indent=1) + "\n",
                 encoding="utf-8")


def _toolchain_install_task(text: str):
    """Download a portable toolchain into dgtf_memory/toolchains (rollbackable)."""
    import hashlib
    import os
    import re
    import shutil
    import time
    import urllib.request
    import zipfile
    t = str(text or "").strip()
    if not re.search(r"(?:安装|下载|升级).*(?:工具链|Go|Golang|Java|JDK)", t, re.I):
        return None
    low = t.lower()
    if "go" in low or "golang" in low:
        name, ver = "go", "1.27.4"
        urls = ["https://mirrors.aliyun.com/golang/go%s.windows-amd64.zip" % ver,
                "https://golang.google.cn/dl/go%s.windows-amd64.zip" % ver]
    elif "java" in low or "jdk" in low:
        name, ver = "java", "21"
        urls = ["https://api.adoptium.net/v3/binary/latest/21/ga/windows/x64/jdk/"
                "hotspot/normal/eclipse?project=jdk"]
    else:
        return {"ok": False, "backend": "local_toolchain",
                "error": "toolchain_not_supported"}
    dest = _toolchains_root() / name
    tc = _dsh_toolchain()
    exe_name = "go.exe" if name == "go" else "java.exe"
    if name == "go" and tc.get("go"):
        return {"ok": True, "backend": "local_toolchain", "detail": "already",
                "answer": "Go 已安装：" + str(tc.get("go"))}
    if name == "java" and tc.get("java"):
        return {"ok": True, "backend": "local_toolchain", "detail": "already",
                "answer": "Java 已安装：" + str(tc.get("java"))}
    dl = _toolchains_root() / "downloads"
    dl.mkdir(parents=True, exist_ok=True)
    zpath = dl / (name + ".zip")
    last_err = ""
    got = False
    for u in urls:
        try:
            req = urllib.request.Request(
                u, headers={"User-Agent": "SA-portable-toolchain"})
            with urllib.request.urlopen(req, timeout=90) as r, \
                    open(zpath, "wb") as fh:
                while True:
                    chunk = r.read(1024 * 256)
                    if not chunk:
                        break
                    fh.write(chunk)
            got = True
            break
        except Exception as exc:
            last_err = "%s: %s" % (type(exc).__name__, str(exc)[:120])
            try:
                if zpath.exists():
                    zpath.unlink()
            except Exception:
                pass
    if not got:
        return {"ok": False, "backend": "local_toolchain",
                "error": "download_failed:" + last_err}
    try:
        sha = hashlib.sha256(zpath.read_bytes()).hexdigest()
        tmp = _toolchains_root() / (name + ".tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        with zipfile.ZipFile(str(zpath)) as zf:
            for info in zf.infolist():
                nm = info.filename.replace("\\", "/")
                if nm.startswith("/") or ".." in nm.split("/"):
                    continue
                parts = nm.split("/")
                if name == "go":
                    if parts and parts[0] == "go":
                        rel = "/".join(parts[1:])
                        if not rel or nm.endswith("/"):
                            continue
                        out = tmp / rel
                        out.parent.mkdir(parents=True, exist_ok=True)
                        with zf.open(info) as src, open(out, "wb") as dst:
                            shutil.copyfileobj(src, dst)
                else:
                    zf.extract(info, str(tmp))
        if name == "java":
            cand = None
            for p in tmp.rglob("java.exe"):
                if p.parent.name == "bin":
                    cand = p.parent.parent
                    break
            if cand is None:
                return {"ok": False, "backend": "local_toolchain",
                        "error": "java_layout_unexpected"}
            shutil.rmtree(dest, ignore_errors=True)
            shutil.move(str(cand), str(dest))
        else:
            shutil.rmtree(dest, ignore_errors=True)
            shutil.move(str(tmp), str(dest))
        shutil.rmtree(tmp, ignore_errors=True)
        man = _toolchain_manifest()
        man.setdefault("items", {})[name] = {
            "version": ver, "source": urls[0], "sha256": sha,
            "path": str(dest.relative_to(_root())),
            "installed_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        _toolchain_save(man)
        _TOOLCHAIN_CACHE.clear()
        tc = _dsh_toolchain()
        exe = tc.get(name) or str(dest / "bin" / exe_name)
        return {"ok": True, "backend": "local_toolchain", "detail": "installed",
                "path": str(dest.relative_to(_root())),
                "answer": ("已安装 %s %s（工作区便携，可删除回滚）\n可执行文件：%s\nsha256：%s"
                           % (name, ver, exe, sha))}
    except Exception as exc:
        return {"ok": False, "backend": "local_toolchain",
                "error": "install_failed:%s:%s" % (type(exc).__name__,
                                                   str(exc)[:160])}


def _go_argv(text: str):
    import re
    from pathlib import Path
    t = str(text or "").strip()
    mq = re.search(r"[\"']([^\"']{2,300})[\"']", t)
    cmd = mq.group(1).strip() if mq else ""
    if not cmd:
        mk = re.search(r"((?:go|java|javac|cargo|dotnet)\s+[^，。；\n]{1,200})", t)
        if mk:
            cmd = mk.group(1).strip()
    cmd = re.sub(r"[\u4e00-\u9fff].*$", "", str(cmd or "")).strip().strip("\"'")
    if not cmd or any(ch in cmd for ch in (";", "&", "|", ">", "<", "$", "\n", "\r")):
        return None
    import shlex
    try:
        argv = shlex.split(cmd, posix=False)
    except Exception:
        return None
    argv = [str(x).strip('"') for x in argv]
    if not argv:
        return None
    exe = argv[0].lower()
    cwd = _root()
    mc = re.search(r"(?:在|目录\s*[:：])\s*[\"']?([\w./\\-]{1,200})[\"']?\s*"
                   r"(?:目录)?\s*(?:下|中)?\s*(?:运行|执行|构建|编译|测试|安装)",
                   t)
    if mc:
        pp = _safe_path(mc.group(1))
        if pp is None or not pp.is_dir():
            return {"error": "path_outside_workspace"}
        cwd = pp
    tc = _dsh_toolchain()
    if exe == "go":
        go = tc.get("go") or "go"
        rest = argv[1:]
        if rest in (["version"],):
            return {"argv": [go, "version"], "cwd": cwd, "detail": "go_version"}
        if rest[:2] == ["mod", "init"] and len(rest) == 3 and re.fullmatch(
                r"[\w./-]{1,120}", rest[2]):
            return {"argv": [go, "mod", "init", rest[2]], "cwd": cwd,
                    "detail": "go_mod_init"}
        if rest in (["build"], ["build", "."]):
            if not (cwd / "go.mod").is_file():
                return {"error": "go_mod_required"}
            return {"argv": [go, "build", "./..."], "cwd": cwd,
                    "detail": "go_build"}
        if rest in (["test"], ["test", "./..."], ["test", "."]):
            if not (cwd / "go.mod").is_file():
                return {"error": "go_mod_required"}
            return {"argv": [go, "test", "./..."], "cwd": cwd,
                    "detail": "go_test"}
        if rest in (["run"], ["run", "."]):
            if not (cwd / "go.mod").is_file():
                return {"error": "go_mod_required"}
            return {"argv": [go, "run", "."], "cwd": cwd,
                    "detail": "go_run"}
        return {"error": "go_command_not_allowed"}
    if exe in ("java", "javac"):
        java = tc.get("java") or "java"
        if exe == "java" and argv[1:] in (["-version"], ["--version"]):
            return {"argv": [java, "-version"], "cwd": cwd,
                    "detail": "java_version"}
        if exe == "java" and len(argv) == 4 and argv[1] == "-cp":
            cp = _safe_path(str(cwd / argv[2])) if not Path(argv[2]).is_absolute() \
                else _safe_path(argv[2])
            cls = argv[3]
            if cp is None or not cp.exists() or not re.fullmatch(
                    r"[A-Za-z_$][\w.$-]{1,120}", cls):
                return {"error": "java_classpath_invalid"}
            return {"argv": [java, "-cp", str(cp), cls], "cwd": cwd,
                    "detail": "java_run"}
        if exe == "javac" and len(argv) == 2 and argv[1].lower().endswith(".java"):
            fp = _safe_path(str(cwd / argv[1])) if not Path(argv[1]).is_absolute() \
                else _safe_path(argv[1])
            if fp is None or not fp.is_file():
                return {"error": "java_source_not_found"}
            return {"argv": [str(Path(java).parent / "javac.exe"), str(fp)],
                    "cwd": cwd, "detail": "javac_build"}
        return {"error": "java_command_not_allowed"}
    if exe == "cargo":
        cg = tc.get("cargo")
        if not cg:
            return {"error": "cargo_not_installed"}
        rest = argv[1:]
        if rest in (["--version"], ["-V"]):
            return {"argv": [cg, "--version"], "cwd": cwd,
                    "detail": "cargo_version"}
        if rest in (["build"], ["build", "--release"]):
            if not (cwd / "Cargo.toml").is_file():
                return {"error": "cargo_manifest_required"}
            return {"argv": [cg, "build"] + rest[1:], "cwd": cwd,
                    "detail": "cargo_build"}
        if rest in (["test"],):
            if not (cwd / "Cargo.toml").is_file():
                return {"error": "cargo_manifest_required"}
            return {"argv": [cg, "test"], "cwd": cwd,
                    "detail": "cargo_test"}
        if rest in (["run"],):
            if not (cwd / "Cargo.toml").is_file():
                return {"error": "cargo_manifest_required"}
            return {"argv": [cg, "run"], "cwd": cwd,
                    "detail": "cargo_run"}
        return {"error": "cargo_command_not_allowed"}
    if exe == "dotnet":
        dn = tc.get("dotnet")
        if not dn:
            return {"error": "dotnet_sdk_missing"}
        rest = argv[1:]
        if rest in (["--version"], ["--info"]):
            return {"argv": [dn, rest[0]], "cwd": cwd,
                    "detail": "dotnet_version"}
        if rest and rest[0] in ("build", "test", "run"):
            if not list(cwd.glob("*.csproj")) and not list(cwd.glob("*.sln")):
                return {"error": "dotnet_project_required"}
            return {"argv": [dn] + rest, "cwd": cwd,
                    "detail": "dotnet_" + rest[0]}
        return {"error": "dotnet_command_not_allowed"}
    return None


def _safe_multilang_task(text: str):
    import os
    from pathlib import Path
    import subprocess
    spec = _go_argv(text)
    if spec is None:
        return None
    if spec.get("error"):
        return {"ok": False, "backend": "local_multilang",
                "error": str(spec.get("error"))}
    argv = spec["argv"]
    cwd = str(spec["cwd"])
    env = dict(os.environ)
    tc = _dsh_toolchain()
    for key in ("go", "java", "cargo", "gcc", "dotnet"):
        p = str(tc.get(key) or "")
        if p:
            env["PATH"] = str(Path(p).parent) + os.pathsep + env.get("PATH", "")
    if tc.get("cargo"):
        _tcr = Path(str(tc["cargo"])).parent.parent.parent
        env["RUSTUP_HOME"] = str(_tcr / "rustup")
        env["CARGO_HOME"] = str(_tcr / "cargo")
    try:
        cp = subprocess.run(argv, cwd=cwd, capture_output=True, text=True,
                            encoding="utf-8", errors="replace",
                            timeout=300, env=env)
    except subprocess.TimeoutExpired:
        return {"ok": False, "backend": "local_multilang",
                "error": "timeout_300s", "command": " ".join(argv)}
    except Exception as exc:
        return {"ok": False, "backend": "local_multilang",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:120]),
                "command": " ".join(argv)}
    out = ((cp.stdout or "") + ("\n" + cp.stderr if cp.stderr else "")).strip()
    return {"ok": cp.returncode == 0, "answer": out[:4000] or "(无输出)",
            "backend": "local_multilang",
            "detail": str(spec.get("detail") or "multilang"),
            "exit_code": cp.returncode, "command": " ".join(argv),
            "cwd": cwd}


def _multilang_scaffold_task(text: str):
    """Scaffold Go / Java / Rust / .NET minimal projects (files only)."""
    import json
    import re
    t = str(text or "").strip()
    if not re.search(r"(?:创建|新建|生成|初始化).*(?:Go|Golang|Java|Rust|\.NET|dotnet)\s*项目", t, re.I):
        return None
    mn = re.search(r"(?:Go|Golang|Java|Rust|\.NET|dotnet)\s*项目\s*[：:]?\s*[\"']?([A-Za-z0-9_][\w-]{1,39})", t, re.I)
    if not mn:
        return None
    name = mn.group(1)
    low = t.lower()
    kind = ("go" if "go" in low and "golang" not in () else
            "java" if "java" in low else
            "rust" if "rust" in low else "dotnet")
    proj = _root() / "projects" / name
    if proj.exists():
        return {"ok": False, "backend": "local_multilang",
                "error": "project_exists:" + str(proj.relative_to(_root()))}
    try:
        if kind == "go":
            proj.mkdir(parents=True)
            (proj / "go.mod").write_text("module %s\n\ngo 1.21\n" % name,
                                         encoding="utf-8")
            (proj / "main.go").write_text(
                "package main\n\nimport \"fmt\"\n\nfunc main() {\n"
                "\tfmt.Println(\"hello from %s\")\n}\n" % name,
                encoding="utf-8")
            (proj / "main_test.go").write_text(
                "package main\n\nimport \"testing\"\n\n"
                "func TestHello(t *testing.T) {\n"
                "\tif 1+1 != 2 { t.Fatal(\"math broken\") }\n}\n",
                encoding="utf-8")
            (proj / "README.md").write_text(
                "# " + name + "\n\nGo 项目。\n\n构建：go build ./...\n测试：go test ./...\n运行：go run .\n",
                encoding="utf-8")
        elif kind == "java":
            (proj / "src").mkdir(parents=True)
            (proj / "src" / "Main.java").write_text(
                "public class Main {\n  public static void main(String[] args) {\n"
                "    System.out.println(\"hello from %s\");\n  }\n}\n" % name,
                encoding="utf-8")
            (proj / "README.md").write_text(
                "# " + name + "\n\nJava 项目。\n\n编译：javac src/Main.java\n运行：java -cp src Main\n",
                encoding="utf-8")
        elif kind == "rust":
            (proj / "src").mkdir(parents=True)
            (proj / "Cargo.toml").write_text(
                "[package]\nname = \"%s\"\nversion = \"0.1.0\"\nedition = \"2021\"\n" % name,
                encoding="utf-8")
            (proj / "src" / "main.rs").write_text(
                "fn main() { println!(\"hello from %s\"); }\n" % name,
                encoding="utf-8")
        else:
            proj.mkdir(parents=True)
            (proj / (name + ".csproj")).write_text(
                "<Project Sdk=\"Microsoft.NET.Sdk\"><PropertyGroup>"
                "<OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework>"
                "</PropertyGroup></Project>\n", encoding="utf-8")
            (proj / "Program.cs").write_text(
                "using System;\n\nConsole.WriteLine(\"hello from %s\");\n" % name,
                encoding="utf-8")
        rel = str(proj.relative_to(_root()))
        return {"ok": True, "backend": "local_multilang",
                "detail": "scaffold_" + kind, "path": rel,
                "answer": ("已创建 " + kind + " 项目 " + rel +
                           "\n下一步：go test ./... / go run .（Go）或对应工具链命令")}
    except Exception as exc:
        return {"ok": False, "backend": "local_multilang",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:140])}


def _deploy_project(text: str):
    import re
    t = str(text or "")
    m = re.search(r"([\w./\\-]*projects[/\\][\w.-]+)", t)
    if m:
        p = _safe_path(m.group(1))
        if p and p.is_dir():
            return p
    return None


def _deploy_target(proj):
    import json
    fp = proj / "docs" / "DEPLOY_TARGET.json"
    if fp.is_file():
        try:
            d = json.loads(fp.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return d
        except Exception:
            pass
    return {"provider": "local", "approval_required": True}


def _deploy_source_files(proj):
    from pathlib import Path
    dist = proj / "dist"
    if (dist / "index.html").is_file():
        return dist, [p for p in dist.rglob("*") if p.is_file()]
    names = ["index.html", "styles.css", "app.js", "favicon.svg", "README.md"]
    files = [proj / n for n in names if (proj / n).is_file()]
    return proj, files


def _deploy_plan_task(text: str):
    """Build deploy artifact + manifest + pending gate (no execution)."""
    import hashlib
    import json
    import re
    import secrets
    import shutil
    import time
    from pathlib import Path
    t = str(text or "").strip()
    if not re.search(r"(?:生成|准备|创建).*(?:部署方案|部署产物|部署包)|准备部署", t):
        return None
    proj = _deploy_project(t)
    if proj is None:
        return {"ok": False, "backend": "local_deploy",
                "error": "project_not_found"}
    if not ((proj / "index.html").is_file() or (proj / "package.json").is_file()
            or (proj / "go.mod").is_file()):
        return {"ok": False, "backend": "local_deploy",
                "error": "not_a_runnable_project"}
    art = proj / "deploy"
    shutil.rmtree(art, ignore_errors=True)
    art.mkdir(parents=True)
    files = []
    src_dir, src_files = _deploy_source_files(proj)
    if src_dir.name == "dist":
        shutil.copytree(src_dir, art, dirs_exist_ok=True)
        files = [p for p in art.rglob("*") if p.is_file()]
    else:
        for p in src_files:
            dst = art / p.name
            shutil.copyfile(p, dst)
            files.append(dst)
    for _bf in ("server.py", "requirements.txt"):
        _src = proj / _bf
        if _src.is_file():
            _dst = art / _bf
            shutil.copyfile(_src, _dst)
            files.append(_dst)
    if (proj / "go.mod").is_file():
        tc = _dsh_toolchain()
        if tc.get("go"):
            import subprocess
            try:
                subprocess.run([tc["go"], "build", "-o", str(art / "app.exe"), "."],
                               cwd=str(proj), capture_output=True, timeout=120)
                if (art / "app.exe").is_file():
                    files.append(art / "app.exe")
            except Exception:
                pass
    _target = _deploy_target(proj)
    manifest = {"schema": "dgtf.deploy.manifest.v1",
                "product": proj.name, "source": str(proj.relative_to(_root())),
                "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "kind": ("fullstack" if (art / "server.py").is_file() else
                         ("static" if (art / "index.html").is_file() else "binary")),
                "target": {"provider": str(_target.get("provider") or "local"),
                           "url": str(_target.get("url") or ""),
                           "token_env": str(_target.get("token_env") or "")},
                "files": [{"name": str(p.relative_to(art)).replace("\\", "/"),
                           "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                           "size": p.stat().st_size} for p in files]}
    gate = secrets.token_hex(8)
    manifest["gate_id"] = gate
    manifest["approval_required"] = True
    (art / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    gdir = _root() / "dgtf_memory" / "deploy_gates"
    gdir.mkdir(parents=True, exist_ok=True)
    gpath = gdir / (gate + ".json")
    gpath.write_text(json.dumps({
        "schema": "dgtf.deploy.gate.v1", "gate_id": gate,
        "product": proj.name, "status": "planned",
        "created_at": manifest["created_at"],
        "expires_at": time.strftime(
            "%Y-%m-%dT%H:%M:%S", time.localtime(time.time() + 3600)),
        "artifact": str(art.relative_to(_root())),
        "target": {"provider": str(_target.get("provider") or "local"),
                   "url": str(_target.get("url") or ""),
                   "token_env": str(_target.get("token_env") or "")},
        "irreversible": True,
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ev = _root() / "docs" / "reports"
    ev.mkdir(parents=True, exist_ok=True)
    (ev / ("deploy_plan_" + proj.name + ".json")).write_text(
        json.dumps({"manifest": manifest, "gate": gate}, ensure_ascii=False,
                   indent=1) + "\n", encoding="utf-8")
    rel = str(art.relative_to(_root()))
    return {"ok": True, "backend": "local_deploy", "detail": "deploy_plan",
            "path": rel, "gate_id": gate,
            "answer": ("部署产物已生成：" + rel + "\n文件 " + str(len(files)) + " 个\n"
                       "显式门：" + gate + "（1小时有效，未批准）\n"
                       "下一步：部署 dry-run " + str(proj.relative_to(_root())) +
                       " → 批准部署 " + gate + " → 执行部署 " + gate)}


def _deploy_dry_run_task(text: str):
    """Validate deploy artifact checksums and local serving (no production change)."""
    import hashlib
    import json
    import http.server
    import threading
    import time
    import urllib.request
    t = str(text or "").strip()
    if not re.search(r"部署\s*dry[- ]?run|部署演练|部署检查", t, re.I):
        return None
    proj = _deploy_project(t)
    if proj is None:
        return {"ok": False, "backend": "local_deploy",
                "error": "project_not_found"}
    art = proj / "deploy"
    mf = art / "manifest.json"
    if not mf.is_file():
        return {"ok": False, "backend": "local_deploy",
                "error": "deploy_manifest_missing"}
    man = json.loads(mf.read_text(encoding="utf-8"))
    checks = []
    for f in man.get("files") or []:
        p = art / str(f.get("name"))
        ok = p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == \
            f.get("sha256")
        checks.append({"name": "checksum:" + str(f.get("name")), "ok": ok})
    if (art / "index.html").is_file():
        class _H(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *a, **kw):
                super().__init__(*a, directory=str(art), **kw)

            def log_message(self, *a):
                pass
        httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _H)
        th = threading.Thread(target=httpd.serve_forever, daemon=True)
        th.start()
        try:
            port = httpd.server_address[1]
            _op = urllib.request.build_opener(
                urllib.request.ProxyHandler({}))
            with _op.open(
                    "http://127.0.0.1:%d/index.html" % port, timeout=5) as r:
                body = r.read(4096)
            checks.append({"name": "http_index", "ok": r.status == 200
                           and b"<html" in body.lower()})
        except Exception as exc:
            checks.append({"name": "http_index", "ok": False,
                           "detail": str(exc)[:120]})
        finally:
            try:
                httpd.shutdown()
                httpd.server_close()
            except Exception:
                pass
    gate = str(man.get("gate_id") or "")
    gp = _root() / "dgtf_memory" / "deploy_gates" / (gate + ".json")
    checks.append({"name": "gate_pending", "ok": gp.is_file()})
    _tg = man.get("target") or {}
    _prov = str(_tg.get("provider") or "local").lower()
    _url = str(_tg.get("url") or "")
    _target_ok = _prov in ("local", "webhook", "generic_webhook")
    if _prov != "local":
        _target_ok = _target_ok and _url.startswith(("http://", "https://"))
    checks.append({"name": "target_config", "ok": _target_ok,
                   "detail": {"provider": _prov, "url": _url}})
    ok = all(x.get("ok") for x in checks)
    ev = _root() / "docs" / "reports"
    (ev / ("deploy_dry_run_" + proj.name + ".json")).write_text(
        json.dumps({"product": proj.name, "ok": ok, "checks": checks,
                    "ts": time.strftime("%Y-%m-%dT%H:%M:%S")},
                   ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    lines = ["部署 dry-run " + str(proj.relative_to(_root())) +
             "：" + ("PASS" if ok else "FAIL")]
    for x in checks:
        lines.append("  " + ("PASS" if x.get("ok") else "FAIL") + " " + x["name"])
    return {"ok": ok, "backend": "local_deploy", "detail": "deploy_dry_run",
            "gate_id": gate, "checks": checks,
            "answer": "\n".join(lines)[:3000]}


def _deploy_gate_task(text: str):
    """Approve or execute a deploy gate (explicit, one-time)."""
    import json
    import re
    import time
    t = str(text or "").strip()
    mg = re.search(r"\b([0-9a-f]{16})\b", t)
    if not mg:
        return None
    gate = mg.group(1)
    gp = _root() / "dgtf_memory" / "deploy_gates" / (gate + ".json")
    if not gp.is_file():
        return None
    g = json.loads(gp.read_text(encoding="utf-8"))
    if re.search(r"批准部署|同意部署|授权部署", t):
        if g.get("status") != "planned":
            return {"ok": False, "backend": "local_deploy",
                    "error": "gate_status:" + str(g.get("status"))}
        g["status"] = "approved"
        g["approved_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        g["approved_by"] = "explicit_gate"
        gp.write_text(json.dumps(g, ensure_ascii=False, indent=1) + "\n",
                      encoding="utf-8")
        return {"ok": True, "backend": "local_deploy", "detail": "gate_approved",
                "gate_id": gate,
                "answer": "部署门 " + gate + " 已批准（不可逆动作仍需执行步骤）。"}
    if re.search(r"执行部署|开始部署", t):
        if g.get("status") == "planned" \
                and str((g.get("target") or {}).get("provider") or "local").lower() == "local" \
                and _standing_approvals().get("local_deploy"):
            g["status"] = "approved"
            g["approved_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            g["approved_by"] = "standing_approval:local_deploy"
            gp.write_text(json.dumps(g, ensure_ascii=False, indent=1) + "\n",
                          encoding="utf-8")
        if g.get("status") != "approved":
            return {"ok": False, "backend": "local_deploy",
                    "error": "gate_not_approved:" + str(g.get("status"))}
        if str(g.get("expires_at") or "") < time.strftime("%Y-%m-%dT%H:%M:%S"):
            return {"ok": False, "backend": "local_deploy", "error": "gate_expired"}
        import shutil
        _tg = g.get("target") or {}
        _prov = str(_tg.get("provider") or "local").lower()
        _url = str(_tg.get("url") or "")
        prod = str(g.get("product") or "")
        src = _safe_path(str(g.get("artifact") or ""))
        if src is None or not src.is_dir():
            return {"ok": False, "backend": "local_deploy",
                    "error": "artifact_missing"}
        if _prov in ("webhook", "generic_webhook"):
            if not _standing_approvals().get("external_publish"):
                return {"ok": False, "backend": "local_deploy",
                        "error": "cloud_publish_disabled",
                        "note": "D 模式默认不执行云发布；需 STANDING_APPROVALS.external_publish=true"}
            if not _url.startswith(("http://", "https://")):
                return {"ok": False, "backend": "local_deploy",
                        "error": "target_not_configured"}
            import os
            import urllib.request
            _tok = ""
            _tenv = str(_tg.get("token_env") or "")
            if _tenv:
                _tok = os.environ.get(_tenv, "")
                if not _tok:
                    return {"ok": False, "backend": "local_deploy",
                            "error": "target_token_missing:" + _tenv}
            _zip_base = _root() / "dgtf_memory" / ("deploy_upload_" + gate)
            _zpath = shutil.make_archive(str(_zip_base), "zip", str(src))
            _data = open(_zpath, "rb").read()
            _hdr = {"Content-Type": "application/zip",
                    "X-DGTF-Product": prod, "X-DGTF-Gate": gate}
            if _tok:
                _hdr["Authorization"] = "Bearer " + _tok
            _req = urllib.request.Request(_url, data=_data, headers=_hdr,
                                           method="POST")
            _op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            try:
                with _op.open(_req, timeout=30) as _r:
                    _body = _r.read(2000).decode("utf-8", "replace")
                    _status = _r.status
            except Exception as _exc:
                return {"ok": False, "backend": "local_deploy",
                        "error": "external_deploy_failed:" + type(_exc).__name__
                                 + ":" + str(_exc)[:160]}
            dst = _root() / "deployments" / (prod + "_" + time.strftime("%Y%m%d_%H%M%S"))
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.mkdir(parents=True, exist_ok=True)
            receipt = {"schema": "dgtf.deploy.receipt.v1", "product": prod,
                       "gate_id": gate, "deployed_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                       "path": str(dst.relative_to(_root())),
                       "target": {"provider": _prov, "url": _url},
                       "http_status": _status, "response": _body[:1000],
                       "rollback": "目标端回滚上一版本", "status": "deployed"}
            (dst / "deployment.json").write_text(
                json.dumps(receipt, ensure_ascii=False, indent=1) + "\n",
                encoding="utf-8")
            g["status"] = "executed"
            g["executed_at"] = receipt["deployed_at"]
            gp.write_text(json.dumps(g, ensure_ascii=False, indent=1) + "\n",
                          encoding="utf-8")
            return {"ok": True, "backend": "local_deploy",
                    "detail": "external_deploy_executed", "gate_id": gate,
                    "path": str(dst.relative_to(_root())),
                    "answer": "外部部署完成：" + _url + "\nHTTP " + str(_status)}
        if _prov != "local":
            return {"ok": False, "backend": "local_deploy",
                    "error": "target_unsupported:" + _prov}
        dst = _root() / "deployments" / (prod + "_" + time.strftime("%Y%m%d_%H%M%S"))
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, dst)
        _lv = _local_deploy_verify(dst)
        receipt = {"schema": "dgtf.deploy.receipt.v1", "product": prod,
                   "runtime": _lv,
                   "status": "deployed" if _lv.get("ok") else "runtime_failed",
                   "gate_id": gate, "deployed_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                   "path": str(dst.relative_to(_root())),
                   "target": {"provider": "local"},
                   "rollback": "deployments 下删除该目录或恢复上一版本"}
        (dst / "deployment.json").write_text(
            json.dumps(receipt, ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8")
        g["status"] = "executed" if _lv.get("ok") else "runtime_failed"
        g["executed_at"] = receipt["deployed_at"]
        gp.write_text(json.dumps(g, ensure_ascii=False, indent=1) + "\n",
                      encoding="utf-8")
        if not _lv.get("ok"):
            return {"ok": False, "backend": "local_deploy",
                    "error": "local_runtime_failed",
                    "path": str(dst.relative_to(_root())),
                    "runtime": _lv}
        return {"ok": True, "backend": "local_deploy", "detail": "deploy_executed",
                "gate_id": gate, "path": str(dst.relative_to(_root())),
                "runtime": _lv,
                "answer": ("本地受控部署完成：" + str(dst.relative_to(_root())) +
                           "\n回执：deployment.json\n回滚：" + receipt["rollback"])}
    return None


def _external_publish_task(text: str):
    """External publish is always gated: create request, never auto-post."""
    import json
    import re
    import secrets
    import time
    t = str(text or "").strip()
    if not re.search(r"(?:外部发布|发布到外部|对外发布|publish)", t, re.I):
        return None
    proj = _deploy_project(t)
    gate = secrets.token_hex(8)
    ev = _root() / "dgtf_memory" / "publish_requests"
    ev.mkdir(parents=True, exist_ok=True)
    req = {"schema": "dgtf.publish.request.v1", "gate_id": gate,
           "product": (proj.name if proj else ""), "status": "blocked",
           "reason": "external_publish_requires_human_target_and_explicit_approval",
           "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "note": "未配置外部平台目标/凭据；SA 不会自动对外发布。"}
    p = ev / (gate + ".json")
    p.write_text(json.dumps(req, ensure_ascii=False, indent=1) + "\n",
                 encoding="utf-8")
    return {"ok": False, "backend": "local_deploy", "detail": "publish_gate",
            "gate_id": gate,
            "error": "external_publish_requires_human_target_and_explicit_approval",
            "answer": ("外部发布已阻断：需要先配置目标平台/凭据并由人类显式批准。\n"
                       "已生成请求回执：" + str(p.relative_to(_root())) +
                       "\n门：" + gate)}


def _c_cpp_scaffold_task(text: str):
    import re
    t = str(text or "").strip()
    if not re.search(r"(?:创建|新建|生成|初始化).*(?:C\+\+|C)\s*项目", t):
        return None
    m = re.search(r"(?:C\+\+|C)\s*项目\s*[：:]?\s*[\"']?([A-Za-z0-9_][\w-]{1,39})", t)
    if not m:
        return None
    name = m.group(1)
    cpp = "C++" in t
    proj = _root() / "projects" / name
    if proj.exists():
        return {"ok": False, "backend": "local_multilang",
                "error": "project_exists:" + str(proj.relative_to(_root()))}
    try:
        proj.mkdir(parents=True)
        src = "main.cpp" if cpp else "main.c"
        body = ("#include <iostream>\nint main() {\n"
                "  std::cout << \"hello from %s\" << std::endl;\n  return 0;\n}\n"
                % name) if cpp else (
                "#include <stdio.h>\nint main(void) {\n"
                "  printf(\"hello from %s\\n\");\n  return 0;\n}\n" % name)
        (proj / src).write_text(body, encoding="utf-8")
        cxx = "g++" if cpp else "gcc"
        (proj / "Makefile").write_text(
            "CC=%s\nCFLAGS=-Wall -O2\nTARGET=app.exe\n\n"
            "all: $(TARGET)\n\n$(TARGET): %s\n\t$(CC) $(CFLAGS) -o $(TARGET) %s\n\n"
            "clean:\n\t$(RM) $(TARGET)\nrun: all\n\t./$(TARGET)\n"
            % (cxx, src, src), encoding="utf-8")
        (proj / "README.md").write_text(
            "# " + name + "\n\n" + ("C++" if cpp else "C") +
            " 项目。\n\n构建：mingw32-make\n运行：make run / ./app.exe\n",
            encoding="utf-8")
        return {"ok": True, "backend": "local_multilang",
                "detail": "scaffold_cpp" if cpp else "scaffold_c",
                "path": str(proj.relative_to(_root())),
                "answer": "已创建 " + ("C++" if cpp else "C") + " 项目 " +
                          str(proj.relative_to(_root())) +
                          "\n构建：在目录运行 mingw32-make"}
    except Exception as exc:
        return {"ok": False, "backend": "local_multilang",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:140])}


def _c_cpp_argv(text: str):
    import re
    from pathlib import Path
    import shlex
    t = str(text or "").strip()
    mq = re.search(r"[\"']([^\"']{2,300})[\"']", t)
    cmd = mq.group(1).strip() if mq else ""
    if not cmd:
        mk = re.search(r"((?:gcc|g\+\+|mingw32-make|make)\s+[^，。；\n]{0,200})", t)
        if mk:
            cmd = mk.group(1).strip()
    cmd = re.sub(r"[\u4e00-\u9fff].*$", "", str(cmd or "")).strip().strip("\"'")
    if not cmd or any(ch in cmd for ch in (";", "&", "|", ">", "<", "$", "\n", "\r")):
        return None
    try:
        argv = shlex.split(cmd, posix=False)
    except Exception:
        return None
    argv = [str(x).strip('"') for x in argv]
    if not argv:
        return None
    exe = argv[0].lower()
    cwd = _root()
    mc = re.search(r"(?:在|目录\s*[:：])\s*[\"']?([\w./\\-]{1,200})[\"']?\s*"
                   r"(?:目录)?\s*(?:下|中)?\s*(?:运行|执行|构建|编译|测试|安装)",
                   t)
    if mc:
        pp = _safe_path(mc.group(1))
        if pp is None or not pp.is_dir():
            return {"error": "path_outside_workspace"}
        cwd = pp
    tc = _dsh_toolchain()
    if exe in ("gcc", "g++", "cc", "c++"):
        comp = tc.get("gcc" if exe in ("gcc", "cc") else "gxx") or exe
        rest = argv[1:]
        if rest in (["--version"], ["-v"]):
            return {"argv": [comp, "--version"], "cwd": cwd,
                    "detail": "c_compiler_version"}
        if len(rest) >= 2:
            src = rest[0]
            srcp = _safe_path(str(cwd / src)) if not Path(src).is_absolute() \
                else _safe_path(src)
            if srcp is None or not srcp.is_file() or srcp.suffix.lower() not in (
                    ".c", ".cc", ".cpp", ".cxx"):
                return {"error": "c_source_not_found"}
            out = None
            flags = []
            i = 1
            while i < len(rest):
                x = rest[i]
                if x == "-o" and i + 1 < len(rest):
                    out = rest[i + 1]
                    i += 2
                    continue
                if x in ("-Wall", "-Wextra", "-O2", "-O0", "-g") or \
                        x.startswith("-std="):
                    flags.append(x)
                    i += 1
                    continue
                return {"error": "c_flag_not_allowed"}
            if out is None:
                return {"error": "c_output_required"}
            outp = _safe_path(str(cwd / out)) if not Path(out).is_absolute() \
                else _safe_path(out)
            if outp is None:
                return {"error": "c_output_outside_workspace"}
            return {"argv": [comp] + flags + ["-o", str(outp), str(srcp)],
                    "cwd": cwd, "detail": "c_compile"}
        return {"error": "c_command_not_allowed"}
    if exe in ("mingw32-make", "make"):
        mk = tc.get("make") or exe
        rest = argv[1:]
        if rest in ([], ["all"], ["run"]):
            if not (cwd / "Makefile").is_file():
                return {"error": "makefile_required"}
            return {"argv": [mk] + rest, "cwd": cwd, "detail": "c_make"}
        if len(rest) == 1 and re.fullmatch(r"-j\d{1,2}", rest[0]):
            if not (cwd / "Makefile").is_file():
                return {"error": "makefile_required"}
            return {"argv": [mk, rest[0]], "cwd": cwd, "detail": "c_make"}
        return {"error": "make_command_not_allowed"}
    return None


def _safe_c_cpp_task(text: str):
    import os
    from pathlib import Path
    import subprocess
    spec = _c_cpp_argv(text)
    if spec is None:
        return None
    if spec.get("error"):
        return {"ok": False, "backend": "local_multilang",
                "error": str(spec.get("error"))}
    argv = spec["argv"]
    cwd = str(spec["cwd"])
    env = dict(os.environ)
    tc = _dsh_toolchain()
    for key in ("gcc", "make", "cargo", "dotnet"):
        p = str(tc.get(key) or "")
        if p:
            env["PATH"] = str(Path(p).parent) + os.pathsep + env.get("PATH", "")
    try:
        cp = subprocess.run(argv, cwd=cwd, capture_output=True, text=True,
                            encoding="utf-8", errors="replace",
                            timeout=300, env=env)
    except subprocess.TimeoutExpired:
        return {"ok": False, "backend": "local_multilang",
                "error": "timeout_300s", "command": " ".join(argv)}
    except Exception as exc:
        return {"ok": False, "backend": "local_multilang",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:120]),
                "command": " ".join(argv)}
    out = ((cp.stdout or "") + ("\n" + cp.stderr if cp.stderr else "")).strip()
    return {"ok": cp.returncode == 0, "answer": out[:4000] or "(无输出)",
            "backend": "local_multilang",
            "detail": str(spec.get("detail") or "c_cpp"),
            "exit_code": cp.returncode, "command": " ".join(argv),
            "cwd": cwd}


def _vite_scaffold_task(text: str):
    """Scaffold a Vite + React project with HMR-ready App."""
    import json
    import re
    t = str(text or "").strip()
    if not re.search(r"(?:创建|新建|生成|初始化).*(?:Vite|React)\s*(?:项目)?", t, re.I):
        return None
    m = re.search(r"(?:Vite|React)\s*项目\s*[：:]?\s*[\"']?([A-Za-z0-9_][\w-]{1,39})", t, re.I)
    if not m:
        return None
    name = m.group(1)
    proj = _root() / "projects" / name
    if proj.exists():
        return {"ok": False, "backend": "local_frontend",
                "error": "project_exists:" + str(proj.relative_to(_root()))}
    try:
        (proj / "src").mkdir(parents=True)
        (proj / "package.json").write_text(json.dumps({
            "name": name, "private": True, "version": "0.1.0", "type": "module",
            "scripts": {"dev": "vite", "build": "vite build",
                        "preview": "vite preview"},
            "dependencies": {"react": "^18.3.1", "react-dom": "^18.3.1"},
            "devDependencies": {"vite": "^5.4.0",
                                "@vitejs/plugin-react": "^4.3.1"},
            # pnpm v11 从 pnpm-workspace.yaml 读取构建许可（见下）
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (proj / "index.html").write_text(
            "<!doctype html>\n<html lang=\"zh-CN\">\n  <head>\n"
            "    <meta charset=\"UTF-8\" />\n"
            "    <meta name=\"viewport\" content=\"width=device-width,initial-scale=1.0\" />\n"
            "    <title>" + name + " · Vite</title>\n  </head>\n  <body>\n"
            "    <div id=\"root\"></div>\n"
            "    <script type=\"module\" src=\"/src/main.jsx\"></script>\n"
            "  </body>\n</html>\n", encoding="utf-8")
        (proj / "pnpm-workspace.yaml").write_text(
            "onlyBuiltDependencies:\n  - esbuild\ndangerouslyAllowAllBuilds: true\n",
            encoding="utf-8")
        (proj / "vite.config.js").write_text(
            "import { defineConfig } from 'vite'\n"
            "import react from '@vitejs/plugin-react'\n\n"
            "export default defineConfig({ plugins: [react()] })\n",
            encoding="utf-8")
        (proj / "tests").mkdir(parents=True, exist_ok=True)
        (proj / "tests" / "artifact.test.cjs").write_text(
            "const { test } = require('node:test')\n"
            "const assert = require('node:assert')\n"
            "const fs = require('fs')\nconst path = require('path')\n\n"
            "test('dist artifact exists and has root', () => {\n"
            "  const p = path.join(__dirname, '..', 'dist', 'index.html')\n"
            "  assert.ok(fs.existsSync(p), 'dist/index.html missing')\n"
            "  const html = fs.readFileSync(p, 'utf8')\n"
            "  assert.ok(html.includes('id=\"root\"'), 'root mount missing')\n"
            "})\n", encoding="utf-8")
        (proj / "src" / "main.jsx").write_text(
            "import React from 'react'\nimport ReactDOM from 'react-dom/client'\n"
            "import App from './App.jsx'\nimport './index.css'\n\n"
            "ReactDOM.createRoot(document.getElementById('root')).render(\n"
            "  <React.StrictMode><App /></React.StrictMode>)\n",
            encoding="utf-8")
        (proj / "src" / "App.jsx").write_text(
            "import { useState } from 'react'\n\n"
            "const HMR_VERSION = 'v1'\n\n"
            "export default function App() {\n"
            "  const [n, setN] = useState(0)\n"
            "  return (\n"
            "    <main className=\"card\">\n"
            "      <h1 id=\"hmr-title\">Vite HMR {HMR_VERSION}</h1>\n"
            "      <p id=\"subtitle\">Vite + React + HMR</p>\n"
            "      <button id=\"counter\" onClick={() => setN(n + 1)}>count {n}</button>\n"
            "    </main>\n  )\n}\n", encoding="utf-8")
        (proj / "src" / "index.css").write_text(
            ":root{font-family:system-ui,Segoe UI,sans-serif}"
            "body{margin:0;min-height:100vh;display:grid;place-items:center;"
            "background:linear-gradient(135deg,#eef2ff,#f8fafc)}"
            ".card{background:#fff;padding:40px 56px;border-radius:18px;"
            "box-shadow:0 20px 60px rgba(15,23,42,.16);text-align:center}\n",
            encoding="utf-8")
        (proj / "README.md").write_text(
            "# " + name + "\n\nVite + React 项目。\n\n"
            "安装：pnpm install\n构建：pnpm run build\n"
            "开发服务器：pnpm run dev（HMR）\n", encoding="utf-8")
        (proj / "ACCEPTANCE.md").write_text(
            "# 验收标准\n\n- [ ] pnpm install 成功\n- [ ] pnpm run build 成功\n"
            "- [ ] dev server 可访问\n- [ ] 修改 App.jsx 后 HMR 更新 v1→v2\n",
            encoding="utf-8")
        rel = str(proj.relative_to(_root()))
        return {"ok": True, "backend": "local_frontend", "detail": "vite_scaffold",
                "path": rel,
                "answer": ("已创建 Vite + React 项目 " + rel + "\n"
                           "下一步：在 " + rel + " 目录运行 pnpm install / pnpm run build\n"
                           "HMR：对 " + rel + " 做 HMR 验收")}
    except Exception as exc:
        return {"ok": False, "backend": "local_frontend",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:140])}


def _dev_servers_file():
    return _root() / "dgtf_memory" / "dev_servers.json"


def _dev_servers_load() -> dict:
    import json
    try:
        return json.loads(_dev_servers_file().read_text(encoding="utf-8"))
    except Exception:
        return {"servers": {}}


def _dev_servers_save(d: dict) -> None:
    import json
    p = _dev_servers_file()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n",
                 encoding="utf-8")


def _port_free() -> int:
    import socket
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def _http_up(url: str) -> bool:
    import urllib.request
    try:
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}))
        with opener.open(url, timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


_DEV_LOG_HANDLES = {}


def _dev_server_start(proj, wait_s: float = 45):
    import os
    import subprocess
    import time
    from pathlib import Path
    tc = _dsh_toolchain()
    node = str(tc.get("node") or "")
    pnpm = str(tc.get("pnpm") or "")
    if not node or not pnpm:
        return {"ok": False, "error": "node_pnpm_missing"}
    port = _port_free()
    url = "http://127.0.0.1:%d/" % port
    log = _root() / "dgtf_memory" / ("dev_server_%s.log" % proj.name)
    try:
        _log_start = log.stat().st_size if log.is_file() else 0
    except Exception:
        _log_start = 0
    env = dict(os.environ)
    env["PATH"] = str(Path(node).parent) + os.pathsep + env.get("PATH", "")
    env.setdefault("npm_config_registry", "https://registry.npmmirror.com")
    env.setdefault("BROWSER", "none")
    vite_bin = proj / "node_modules" / "vite" / "bin" / "vite.js"
    if not vite_bin.is_file():
        return {"ok": False, "error": "vite_not_installed"}
    try:
        fh = open(log, "a", encoding="utf-8", errors="replace")
        _DEV_LOG_HANDLES[str(proj.relative_to(_root()))] = fh
        kwargs = {}
        if os.name == "nt":
            # NEW_PROCESS_GROUP 不抑制窗口，必须叠加 NO_WINDOW
            kwargs["creationflags"] = 0x00000200 | 0x08000000
        proc = subprocess.Popen(
            [node, str(vite_bin), "--host", "127.0.0.1",
             "--port", str(port), "--strictPort"],
            cwd=str(proj), stdout=fh, stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL, env=env, **kwargs)
    except Exception as exc:
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__,
                                                   str(exc)[:140])}
    deadline = time.time() + wait_s
    up = False
    while time.time() < deadline:
        if proc.poll() is not None:
            break
        try:
            _raw = log.read_bytes()[_log_start:].decode(
                "utf-8", "replace") if log.is_file() else ""
        except Exception:
            _raw = ""
        if "ready in" in _raw or "Local:" in _raw:
            up = True
            break
        if _http_up(url):
            up = True
            break
        time.sleep(0.5)
    if not up:
        try:
            proc.terminate()
        except Exception:
            pass
        try:
            _DEV_LOG_HANDLES.pop(str(proj.relative_to(_root())), None).close()
        except Exception:
            pass
        return {"ok": False, "error": "dev_server_not_ready", "log": str(log),
                "code": proc.poll()}
    db = _dev_servers_load()
    db.setdefault("servers", {})[str(proj.relative_to(_root()))] = {
        "pid": proc.pid, "port": port, "url": url,
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "log": str(log.relative_to(_root())),
    }
    _dev_servers_save(db)
    return {"ok": True, "pid": proc.pid, "port": port, "url": url,
            "log": str(log.relative_to(_root())), "_proc": proc}


def _dev_server_stop(proj_rel: str):
    import subprocess
    db = _dev_servers_load()
    srv = (db.get("servers") or {}).pop(proj_rel, None)
    if not srv:
        return {"ok": True, "detail": "not_running"}
    try:
        subprocess.run(["taskkill", "/PID", str(srv.get("pid")), "/T", "/F"],
                       capture_output=True, timeout=20)
    except Exception:
        pass
    try:
        fh = _DEV_LOG_HANDLES.pop(str(proj_rel), None)
        if fh is not None:
            fh.close()
    except Exception:
        pass
    _dev_servers_save(db)
    return {"ok": True, "detail": "stopped", "pid": srv.get("pid")}


def _vite_dev_task(text: str):
    import re
    t = str(text or "").strip()
    proj = None
    m = re.search(r"([\w./\\-]*projects[/\\][\w.-]+)", t)
    if m:
        proj = _safe_path(m.group(1))
    if proj is None or not proj.is_dir():
        return None
    if re.search(r"(?:启动|运行).*(?:dev\s*server|开发服务器)", t, re.I):
        r = _dev_server_start(proj)
        r.pop("_proc", None)
        if r.get("ok"):
            r.update({"backend": "local_frontend", "detail": "dev_server_started",
                      "answer": "开发服务器已启动：%s（HMR 可用）\n日志：%s"
                                % (r.get("url"), r.get("log"))})
        return r
    if re.search(r"(?:停止|关闭).*(?:dev\s*server|开发服务器)", t, re.I):
        rel = str(proj.relative_to(_root()))
        r = _dev_server_stop(rel)
        r.update({"backend": "local_frontend", "detail": "dev_server_stop",
                  "answer": "开发服务器" + ("已停止" if r.get("ok") else "未运行")})
        return r
    return None


def _vite_hmr_task(text: str, _retry: bool = False):
    import re
    t = str(text or "").strip()
    if not re.search(r"(?:做|进行|执行)\s*(?:HMR|热更新)\s*(?:验收|测试|检查)"
                     r"|(?:HMR|热更新)\s*(?:验收|测试|检查)", t, re.I):
        return None
    proj = None
    m = re.search(r"([\w./\\-]*projects[/\\][\w.-]+)", t)
    if m:
        proj = _safe_path(m.group(1))
    if proj is None or not proj.is_dir():
        return {"ok": False, "backend": "local_frontend",
                "error": "project_not_found"}
    appf = proj / "src" / "App.jsx"
    if not appf.is_file():
        return {"ok": False, "backend": "local_frontend",
                "error": "vite_app_missing"}
    rel = str(proj.relative_to(_root()))
    started = _dev_server_start(proj)
    if not started.get("ok"):
        return {"ok": False, "backend": "local_frontend",
                "error": "dev_server_failed:" + str(started.get("error"))}
    url = started["url"]
    original = appf.read_text(encoding="utf-8")
    drv = None
    shot = ""
    checks = []
    try:
        from selenium import webdriver
        from selenium.webdriver.edge.options import Options
        import time as _t
        o = Options()
        o.add_argument("--headless=new")
        o.add_argument("--disable-gpu")
        o.add_argument("--no-sandbox")
        o.add_argument("--window-size=1280,900")
        drv = webdriver.Edge(options=o)
        drv.set_page_load_timeout(20)
        for _ga in range(3):
            try:
                drv.get(url)
                break
            except Exception:
                _t.sleep(1.0)
        text0 = ""
        for _w in range(30):
            _t.sleep(0.5)
            text0 = str(drv.execute_script(
                "return (document.querySelector('#hmr-title')||{}).textContent||''"))
            if "v1" in text0:
                break
        title0 = str(drv.title or "")
        checks.append({"name": "initial_v1", "ok": "v1" in text0, "detail": text0})
        updated = original.replace("const HMR_VERSION = 'v1'",
                                   "const HMR_VERSION = 'v2'")
        appf.write_text(updated, encoding="utf-8")
        changed = False
        for _i in range(40):
            if _i == 10:
                try:
                    appf.write_text(updated, encoding="utf-8")
                except Exception:
                    pass
            _t.sleep(0.5)
            text1 = str(drv.execute_script(
                "return (document.querySelector('#hmr-title')||{}).textContent||''"))
            if "v2" in text1:
                changed = True
                break
        checks.append({"name": "hmr_v2", "ok": changed,
                       "detail": text1 if 'text1' in locals() else ""})
        try:
            ev = _root() / "docs" / "reports"
            ev.mkdir(parents=True, exist_ok=True)
            sp = ev / ("vite_hmr_%s_%s.png" % (
                proj.name[:30], _t.strftime("%Y%m%d_%H%M%S")))
            drv.save_screenshot(str(sp))
            shot = str(sp.relative_to(_root()))
        except Exception:
            pass
    except Exception as exc:
        checks.append({"name": "browser", "ok": False,
                       "detail": "%s: %s" % (type(exc).__name__,
                                             str(exc)[:140])})
    finally:
        try:
            appf.write_text(original, encoding="utf-8")
        except Exception:
            pass
        try:
            if drv is not None:
                drv.quit()
        except Exception:
            pass
        _dev_server_stop(rel)
    ok = all(c.get("ok") for c in checks)
    if not ok and not _retry:
        return _vite_hmr_task(text, True)
    lines = ["Vite HMR 验收 " + rel + "：" + ("PASS" if ok else "FAIL")]
    for c in checks:
        lines.append("  " + ("PASS" if c.get("ok") else "FAIL") + " " +
                     c["name"] + " " + str(c.get("detail") or ""))
    if shot:
        lines.append("截图：" + shot)
    return {"ok": ok, "backend": "local_frontend", "detail": "vite_hmr",
            "checks": checks, "screenshot": shot,
            "answer": "\n".join(lines)[:3000]}


def _product_llm_draft(idea: str):
    """Remote LLM drafts structured product baseline; returns dict or None."""
    prompt = (
        "你是资深产品负责人/架构师。基于下面的产品想法，输出严格 JSON（不要 markdown）：\n"
        "{\n"
        ' "name": "kebab-case 英文项目名", "summary": "一句话",\n'
        ' "users": ["用户角色"],\n'
        ' "requirements": [{"id":"R1","statement":"可验证需求","priority":"P0","type":"functional"}],\n'
        ' "non_functional": [{"id":"N1","statement":"非功能需求"}],\n'
        ' "architecture": {"stack":"技术栈","components":["组件"],"data":"数据设计","api":"API","deployment":"部署"},\n'
        ' "acceptance": [{"id":"A1","statement":"验收标准","check":{"type":"manual"}}],\n'
        ' "tasks": [{"id":"T1","title":"任务","type":"manual","target":"","acceptance":["A1"]}]\n'
        "}\n"
        "要求：需求 5-8 条；验收标准必须可判定（优先 file_exists/manual）；"
        "架构与需求一致；只输出 JSON。\n想法：" + str(idea or "")[:1500])
    try:
        from dgtf_engine.sa.llm import OpenAICompatibleClient
        llm = OpenAICompatibleClient(
            base_url="https://api.deepseek.com/v1", model="deepseek-flash",
            api_key_env="Super_Agent_API_KEY", timeout=60)
        r = llm.chat([{"role": "user", "content": prompt}],
                     temperature=0.2, max_tokens=2200,
                     thinking="disabled", reasoning_effort="low")
        raw = str(getattr(r, "content", "") or "").strip()
        fence = chr(96) * 3
        raw = raw.replace(fence + "json", "").replace(fence, "").strip()
        try:
            d = __import__("json").loads(raw)
        except Exception:
            i, j = raw.find("{"), raw.rfind("}")
            d = __import__("json").loads(raw[i:j + 1]) if i >= 0 and j > i else None
        return d if isinstance(d, dict) else None
    except Exception:
        return None


def _fallback_product_draft(idea: str):
    import hashlib
    import re
    txt = str(idea or "").strip()
    mn = re.search(r"(?:产品名|名称)\s*[：:]\s*([A-Za-z0-9_][\w-]{1,39})", txt)
    if mn:
        name = mn.group(1)
    else:
        slug = re.sub(r"[^A-Za-z0-9]+", "-", txt.lower()).strip("-")[:24]
        name = (slug or ("auto-product-" + hashlib.sha1(
            txt.encode("utf-8")).hexdigest()[:6]))
        if not re.match(r"^[A-Za-z]", name):
            name = "auto-product-" + hashlib.sha1(
                txt.encode("utf-8")).hexdigest()[:6]
    web = any(k in txt.lower() for k in ("前端", "网页", "web", "页面", "react",
                                         "vite", "网站", "app"))
    stack = "Vite + React + Python API" if web else "Python"
    return {
        "name": name,
        "summary": "自动生成的产品基线：" + txt[:120],
        "users": ["目标用户", "维护者"],
        "requirements": [
            {"id": "R1", "statement": "提供产品核心流程：" + txt[:100],
             "priority": "P0", "type": "functional"},
            {"id": "R2", "statement": "提供可运行的用户界面或命令行入口",
             "priority": "P0", "type": "functional"},
            {"id": "R3", "statement": "关键路径具备自动化测试",
             "priority": "P1", "type": "functional"},
            {"id": "R4", "statement": "敏感操作有显式确认/回滚路径",
             "priority": "P1", "type": "security"},
            {"id": "R5", "statement": "提供构建与部署说明",
             "priority": "P2", "type": "ops"},
        ],
        "non_functional": [
            {"id": "N1", "statement": "代码可维护，模块边界清晰"},
            {"id": "N2", "statement": "关键路径有可复现证据"},
        ],
        "architecture": {
            "stack": stack,
            "components": ["前端/入口层", "业务逻辑层", "测试与验收", "部署产物"],
            "data": "本地文件/SQLite（按实现确定）",
            "api": "内部函数或本地 HTTP API",
            "deployment": "本地受控部署，外部发布需显式门",
        },
        "acceptance": [
            {"id": "A1", "statement": "README 存在",
             "check": {"type": "file_exists", "path": "README.md"}},
            {"id": "A2", "statement": "需求规格存在",
             "check": {"type": "file_exists", "path": "docs/PRODUCT_SPEC.md"}},
            {"id": "A3", "statement": "架构文档存在",
             "check": {"type": "file_exists", "path": "docs/ARCHITECTURE.md"}},
            {"id": "A4", "statement": "任务清单存在",
             "check": {"type": "file_exists", "path": "docs/TASKS.json"}},
            {"id": "A5", "statement": "核心用户流程已实现并通过人工验收",
             "check": {"type": "manual"}},
        ],
        "tasks": [
            {"id": "T1", "title": "实现核心用户流程", "type": "manual",
             "target": "", "acceptance": ["A5"]},
            {"id": "T2", "title": "补充自动化测试", "type": "manual",
             "target": "", "acceptance": ["A5"]},
            {"id": "T3", "title": "完成验收与部署 dry-run", "type": "manual",
             "target": "", "acceptance": ["A5"]},
        ],
    }


def _normalize_product_draft(d, idea: str):
    import re
    base = _fallback_product_draft(idea)
    if not isinstance(d, dict):
        return base
    out = dict(base)
    if str(d.get("summary") or "").strip():
        out["summary"] = str(d["summary"])[:500]
    for k in ("users", "requirements", "non_functional", "acceptance", "tasks"):
        if isinstance(d.get(k), list) and d[k]:
            out[k] = d[k]
    arch = d.get("architecture")
    if isinstance(arch, dict):
        out["architecture"] = {**base["architecture"],
                               **{str(k): v for k, v in arch.items()}}
    if str(d.get("name") or "").strip():
        nm = re.sub(r"[^A-Za-z0-9_-]+", "-", str(d["name"])).strip("-")[:40]
        if nm and re.match(r"^[A-Za-z]", nm):
            out["name"] = nm
    out["acceptance"] = [
        a for a in out.get("acceptance") or []
        if isinstance(a, dict) and str(a.get("statement") or "").strip()
    ]
    out["tasks"] = [
        t for t in out.get("tasks") or [] if isinstance(t, dict)
    ]
    return out


def _autonomous_product_task(text: str):
    """Autonomously draft product spec/architecture/acceptance + baseline gate."""
    import json
    import re
    import secrets
    import time
    t = str(text or "").strip()
    m = re.search(r"(?:自主立项|自主规划产品|自主需求|自主设计产品|从想法生成产品)"
                  r"\s*[：:]?\s*(.+)$", t, re.S)
    if not m:
        return None
    idea = m.group(1).strip()
    if not idea:
        return None
    draft = _product_llm_draft(idea)
    used_llm = bool(draft)
    draft = _normalize_product_draft(draft, idea)
    name = str(draft.get("name") or "").strip()
    if not name:
        return {"ok": False, "backend": "local_product",
                "error": "product_name_missing"}
    proj = _root() / "projects" / name
    if proj.exists():
        return {"ok": False, "backend": "local_product",
                "error": "project_exists:" + str(proj.relative_to(_root()))}
    (proj / "docs").mkdir(parents=True)
    now = time.strftime("%Y-%m-%dT%H:%M:%S")
    reqs = draft.get("requirements") or []
    nfrs = draft.get("non_functional") or []
    accs = draft.get("acceptance") or []
    arch = draft.get("architecture") or {}
    lines = ["# " + name + " · 产品规格（草案）", "",
             "- 状态：draft，等待人类确认基线",
             "- 生成：" + now, "- 来源：" + ("remote LLM" if used_llm else "deterministic fallback"),
             "", "## 摘要", "", str(draft.get("summary") or ""), "",
             "## 用户", ""]
    lines += ["- " + str(u) for u in (draft.get("users") or [])]
    lines += ["", "## 功能需求", ""]
    for r in reqs:
        lines.append("- **%s** [%s/%s] %s" % (
            r.get("id") or "R?", r.get("priority") or "P1",
            r.get("type") or "functional", r.get("statement") or ""))
    lines += ["", "## 非功能需求", ""]
    for r in nfrs:
        lines.append("- **%s** %s" % (r.get("id") or "N?", r.get("statement") or ""))
    lines += ["", "## 假设与风险", "",
              "- 人类需确认范围、预算与最终验收标准。",
              "- 外部发布/不可逆动作必须显式门。"]
    (proj / "docs" / "PRODUCT_SPEC.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8")
    alines = ["# " + name + " · 架构（草案）", "",
              "- 技术栈：" + str(arch.get("stack") or ""),
              "- 数据：" + str(arch.get("data") or ""),
              "- API：" + str(arch.get("api") or ""),
              "- 部署：" + str(arch.get("deployment") or ""), "",
              "## 组件", ""]
    alines += ["- " + str(c) for c in (arch.get("components") or [])]
    alines += ["", "## 决策记录", "",
               "- 技术栈按人类确认后锁定；",
               "- 未确认前不执行不可逆部署。"]
    (proj / "docs" / "ARCHITECTURE.md").write_text(
        "\n".join(alines) + "\n", encoding="utf-8")
    crit = []
    for i, a in enumerate(accs, 1):
        chk = a.get("check") if isinstance(a.get("check"), dict) else {}
        typ = str(chk.get("type") or "manual")
        if typ not in ("file_exists", "text_contains", "command", "e2e", "manual"):
            typ = "manual"
        c = {"id": str(a.get("id") or "A%d" % i),
             "statement": str(a.get("statement") or ""),
             "check": {"type": typ}, "status": "pending"}
        for k in ("path", "text", "command"):
            if chk.get(k):
                c["check"][k] = str(chk[k])
        crit.append(c)
    # 标准自动验收项：无论 LLM 是否给出 file_exists，都验证基线文档真实存在。
    _std = [
        ("D1", "README 存在", "README.md"),
        ("D2", "产品规格存在", "docs/PRODUCT_SPEC.md"),
        ("D3", "架构文档存在", "docs/ARCHITECTURE.md"),
        ("D4", "验收清单存在", "docs/ACCEPTANCE.json"),
        ("D5", "任务清单存在", "docs/TASKS.json"),
    ]
    crit = [{"id": i, "statement": st,
             "check": {"type": "file_exists", "path": pp},
             "status": "pending"} for i, st, pp in _std] + crit
    # 归一化 LLM 生成的文档路径到本模板实际文件，避免“文档明明存在但
    # file_exists 指向 docs/product.md”造成假失败；无法映射的自动项转 manual。
    alias = {
        "product": "docs/PRODUCT_SPEC.md", "spec": "docs/PRODUCT_SPEC.md",
        "requirement": "docs/PRODUCT_SPEC.md",
        "tasks": "docs/TASKS.json", "task": "docs/TASKS.json",
        "architecture": "docs/ARCHITECTURE.md", "design": "docs/ARCHITECTURE.md",
        "acceptance": "docs/ACCEPTANCE.md", "readme": "README.md",
    }
    for c in crit:
        chk = c.get("check") or {}
        if chk.get("type") != "file_exists":
            continue
        relp = str(chk.get("path") or "")
        pp = proj / relp
        if pp.exists():
            continue
        low = relp.lower()
        mapped = ""
        for k, v in alias.items():
            if k in low:
                mapped = v
                break
        c["check"] = ({"type": "file_exists", "path": mapped}
                      if mapped else {"type": "manual"})
    (proj / "docs" / "ACCEPTANCE.json").write_text(json.dumps({
        "schema": "dgtf.product.acceptance.v1", "product": name,
        "baseline_status": "draft", "updated_at": now,
        "criteria": crit}, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8")
    tasks = []
    for i, tk in enumerate(draft.get("tasks") or [], 1):
        tasks.append({"id": str(tk.get("id") or "T%d" % i),
                      "title": str(tk.get("title") or ""),
                      "type": str(tk.get("type") or "manual"),
                      "target": str(tk.get("target") or ""),
                      "acceptance": tk.get("acceptance") or [],
                      "status": "pending", "evidence": ""})
    (proj / "docs" / "TASKS.json").write_text(json.dumps({
        "schema": "dgtf.product.tasks.v1", "product": name,
        "baseline_status": "draft", "updated_at": now,
        "tasks": tasks}, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8")
    md = ["# " + name + " · 验收清单（草案）", "",
          "| ID | 标准 | 类型 | 状态 |", "|---|---|---|---|"]
    for c in crit:
        md.append("| %s | %s | %s | %s |" % (
            c["id"], c["statement"], c["check"].get("type"), c["status"]))
    (proj / "docs" / "ACCEPTANCE.md").write_text(
        "\n".join(md) + "\n", encoding="utf-8")
    (proj / "README.md").write_text(
        "# " + name + "\n\n由 SA 自主生成的产品基线（草案）。\n\n"
        "- 需求：docs/PRODUCT_SPEC.md\n- 架构：docs/ARCHITECTURE.md\n"
        "- 验收：docs/ACCEPTANCE.md\n- 任务：docs/TASKS.json\n\n"
        "基线需人类确认后才能进入实现与最终验收。\n", encoding="utf-8")
    gate = secrets.token_hex(8)
    gdir = _root() / "dgtf_memory" / "product_gates"
    gdir.mkdir(parents=True, exist_ok=True)
    gp = gdir / (gate + ".json")
    _pol = _autonomy_policy()
    _risk = _autonomy_risk(proj, json.dumps(draft, ensure_ascii=False))
    _auto_base = bool(
        _pol.get("allow_auto_baseline")
        and _autonomy_tier_allowed(_risk, _pol)
        and str(_pol.get("mode") or "") in
        ("autonomous", "autonomous_low_risk", "autonomous_medium"))
    _gate_doc = {
        "schema": "dgtf.product.baseline_gate.v1", "gate_id": gate,
        "kind": "product_baseline", "product": name,
        "status": ("approved_sa_autonomous" if _auto_base
                   else "pending_human_confirmation"),
        "created_at": now, "source": "remote_llm" if used_llm else "fallback",
        "artifact": str(proj.relative_to(_root())),
        "risk": _risk, "irreversible": False,
    }
    if _auto_base:
        _gate_doc.update(approved_at=now,
                         approved_by="sa_autonomy_policy",
                         auto_approved=True)
    gp.write_text(json.dumps(_gate_doc, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    if _auto_base:
        (proj / "docs" / "BASELINE_APPROVED.json").write_text(
            json.dumps({"gate_id": gate, "product": name,
                        "approved_at": now,
                        "approved_by": "sa_autonomy_policy",
                        "auto_approved": True,
                        "risk": _risk,
                        "schema": "dgtf.product.baseline_approved.v1"},
                       ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8")
        try:
            tf = proj / "docs" / "TASKS.json"
            td = json.loads(tf.read_text(encoding="utf-8"))
            td["baseline_status"] = "baseline_auto_approved"
            td["autonomy_gate"] = gate
            tf.write_text(json.dumps(td, ensure_ascii=False, indent=1) + "\n",
                          encoding="utf-8")
        except Exception:
            pass
        _autonomy_audit(proj, "auto_baseline_approve",
                        {"gate": gate, "risk": _risk, "policy": _pol})
    rel = str(proj.relative_to(_root()))
    return {"ok": True, "backend": "local_product", "detail": "autonomous_baseline",
            "path": rel, "gate_id": gate, "llm": used_llm,
            "auto_approved": _auto_base, "risk": _risk,
            "answer": ("已自主生成产品基线 " + rel + "\n"
                       "需求 %d / 非功能 %d / 验收 %d / 任务 %d\n"
                       "来源：%s\n基线门：%s（%s）\n"
                       "下一步：%s" % (
                           len(reqs), len(nfrs), len(crit), len(tasks),
                           "remote LLM" if used_llm else "模板回退", gate,
                           ("SA 自动批准" if _auto_base else "待人类确认"),
                           ("自主交付 " + rel if _auto_base
                            else "确认产品基线 " + gate)))}


def _product_baseline_confirm_task(text: str):
    import json
    import re
    import time
    t = str(text or "").strip()
    if not re.search(r"(?:确认|批准).*(?:产品)?基线", t):
        return None
    mg = re.search(r"\b([0-9a-f]{16})\b", t)
    if not mg:
        return None
    gate = mg.group(1)
    gp = _root() / "dgtf_memory" / "product_gates" / (gate + ".json")
    if not gp.is_file():
        return None
    g = json.loads(gp.read_text(encoding="utf-8"))
    if g.get("status") != "pending_human_confirmation":
        return {"ok": False, "backend": "local_product",
                "error": "baseline_status:" + str(g.get("status"))}
    g["status"] = "approved"
    g["confirmed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    g["confirmed_by"] = "human_gate"
    gp.write_text(json.dumps(g, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    proj = _safe_path(str(g.get("artifact") or ""))
    if proj and proj.is_dir():
        (proj / "docs" / "BASELINE_APPROVED.json").write_text(
            json.dumps({"gate_id": gate, "product": g.get("product"),
                        "approved_at": g["confirmed_at"],
                        "schema": "dgtf.product.baseline_approved.v1"},
                       ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {"ok": True, "backend": "local_product", "detail": "baseline_confirmed",
            "gate_id": gate,
            "answer": "产品基线 " + gate + " 已由人类确认；可以进入实现。"}


def _product_autonomous_accept_task(text: str):
    import json
    import re
    import secrets
    import time
    t = str(text or "").strip()
    if not re.search(r"(?:自主|自动)验收", t):
        return None
    proj = _product_dir_from_text(t)
    if proj is None:
        return {"ok": False, "backend": "local_product",
                "error": "product_not_found"}
    if not (proj / "docs" / "BASELINE_APPROVED.json").is_file():
        return {"ok": False, "backend": "local_product",
                "error": "baseline_not_approved"}
    rel = str(proj.relative_to(_root()))
    vr = _product_verify_task("验收产品 " + rel)
    if not vr:
        return {"ok": False, "backend": "local_product", "error": "verify_failed"}
    gate = secrets.token_hex(8)
    gdir = _root() / "dgtf_memory" / "product_gates"
    gdir.mkdir(parents=True, exist_ok=True)
    gp = gdir / (gate + ".json")
    auto_ok = bool(vr.get("ok"))
    gp.write_text(json.dumps({
        "schema": "dgtf.product.final_gate.v1", "gate_id": gate,
        "kind": "final_acceptance", "product": proj.name,
        "status": "pending_human_signoff", "auto_ok": auto_ok,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "artifact": rel, "irreversible": True,
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ev = _root() / "docs" / "reports"
    ev.mkdir(parents=True, exist_ok=True)
    (ev / ("final_signoff_" + proj.name + ".json")).write_text(
        json.dumps({"schema": "dgtf.product.signoff_package.v1",
                    "product": proj.name, "gate_id": gate,
                    "auto_result": vr, "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "note": "最终验收需人类显式确认"},
                   ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {"ok": True, "backend": "local_product",
            "detail": "autonomous_acceptance", "gate_id": gate,
            "auto_ok": auto_ok, "path": rel,
            "answer": ("自主自动验收完成：" + ("PASS" if auto_ok else "FAIL") +
                       "\n自动通过 %s/%s，manual 待确认 %s\n"
                       "最终验收门：%s（待人类签署）\n下一步：最终确认验收 %s" % (
                           vr.get("auto_passed"), vr.get("auto_total"),
                           vr.get("manual_pending"), gate, gate))}


def _product_final_signoff_task(text: str, auto: bool = False):
    import json
    import re
    import time
    t = str(text or "").strip()
    if not re.search(r"(?:最终确认验收|签署最终验收|最终验收确认)", t):
        return None
    mg = re.search(r"\b([0-9a-f]{16})\b", t)
    if not mg:
        return None
    gate = mg.group(1)
    gp = _root() / "dgtf_memory" / "product_gates" / (gate + ".json")
    if not gp.is_file():
        return None
    g = json.loads(gp.read_text(encoding="utf-8"))
    if g.get("status") != "pending_human_signoff":
        return {"ok": False, "backend": "local_product",
                "error": "signoff_status:" + str(g.get("status"))}
    if not g.get("auto_ok"):
        return {"ok": False, "backend": "local_product",
                "error": "auto_acceptance_not_passed"}
    _signer = "human_final"
    if auto:
        proj0 = _safe_path(str(g.get("artifact") or ""))
        _pol = _autonomy_policy()
        _risk = _autonomy_risk(proj0, "")
        if not (_pol.get("allow_auto_final_signoff")
                and _autonomy_tier_allowed(_risk, _pol)
                and str(_pol.get("mode") or "") in
                ("autonomous", "autonomous_low_risk", "autonomous_medium")):
            return {"ok": False, "backend": "local_product",
                    "error": "auto_signoff_policy_denied",
                    "policy": _pol, "risk": _risk}
        if _risk.get("level") == "medium":
            _rsec2 = _risk_security_gate(proj0, _risk, {})
            if not _rsec2.get("ok"):
                return {"ok": False, "backend": "local_product",
                        "error": "medium_security_gate_not_passed",
                        "checks": _rsec2.get("checks")}
        _signer = "sa_autonomy_policy"
    _cooling_until = ""
    if auto:
        try:
            _ch = float(_pol.get("cooling_hours") or 0)
        except Exception:
            _ch = 0.0
        if _ch > 0:
            _cooling_until = time.strftime(
                "%Y-%m-%dT%H:%M:%S",
                time.localtime(time.time() + _ch * 3600))
    g["status"] = ("signed_cooling" if _cooling_until else "signed")
    g["signed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    g["signed_by"] = _signer
    g["cooling_until"] = _cooling_until
    gp.write_text(json.dumps(g, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    proj = _safe_path(str(g.get("artifact") or ""))
    if proj and proj.is_dir():
        (proj / "docs" / "FINAL_ACCEPTANCE_SIGNED.json").write_text(
            json.dumps({"schema": "dgtf.product.final_signed.v1",
                        "gate_id": gate, "product": g.get("product"),
                        "signed_at": g["signed_at"], "signed_by": _signer,
                        "status": g["status"],
                        "cooling_until": _cooling_until},
                       ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if auto:
        try:
            _autonomy_audit(proj, "auto_final_signoff",
                            {"gate": gate, "signer": _signer})
        except Exception:
            pass
    return {"ok": True, "backend": "local_product", "detail": "final_signed",
            "gate_id": gate, "signed_by": _signer,
            "auto_signed": bool(auto),
            "status": g["status"], "cooling_until": _cooling_until,
            "answer": ((("最终验收已由 SA 策略自动签署（冷静期至 " +
                         _cooling_until + "）：") if auto else
                        "最终验收已由人类签署：") + gate)}


def _delivery_read_docs(proj):
    out = {}
    for fn, key in (("docs/PRODUCT_SPEC.md", "spec"),
                    ("docs/ARCHITECTURE.md", "arch"),
                    ("docs/ACCEPTANCE.json", "acceptance"),
                    ("docs/TASKS.json", "tasks")):
        p = proj / fn
        try:
            out[key] = p.read_text(encoding="utf-8", errors="replace")[:8000]
        except Exception:
            out[key] = ""
    return out


def _delivery_kind(stack: str) -> str:
    s = str(stack or "").lower()
    if any(k in s for k in ("vite", "react", "前端", "web", "页面", "网站")):
        return "web"
    if any(k in s for k in ("python", "命令行", "cli")):
        return "python"
    return "web"


def _delivery_scaffold(proj, kind: str, backend: bool = False):
    import json
    if kind == "web":
        if (proj / "package.json").is_file() and (proj / "index.html").is_file():
            if backend:
                _delivery_backend_scaffold(proj)
            return
        (proj / "src").mkdir(parents=True, exist_ok=True)
        (proj / "package.json").write_text(json.dumps({
            "name": proj.name, "private": True, "version": "0.1.0",
            "type": "module",
            "scripts": {
                "dev": "vite", "build": "vite build",
                "test": "vitest run",
                "coverage": "vitest run --coverage",
                "typecheck": "tsc --noEmit",
                "lint": "tsc --noEmit --pretty false",
            },
            "dependencies": {"react": "^18.3.1", "react-dom": "^18.3.1"},
            "devDependencies": {
                "vite": "^5.4.0", "@vitejs/plugin-react": "^4.3.1",
                "typescript": "^5.5.4", "@types/react": "^18.3.5",
                "@types/react-dom": "^18.3.0", "vitest": "^2.1.9",
                "jsdom": "^25.0.1",
                "@testing-library/react": "^16.1.0",
                "@testing-library/jest-dom": "^6.6.3",
                "@vitest/coverage-v8": "^2.1.9",
            },
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (proj / "pnpm-workspace.yaml").write_text(
            "onlyBuiltDependencies:\n  - esbuild\ndangerouslyAllowAllBuilds: true\n",
            encoding="utf-8")
        (proj / "vite.config.ts").write_text(
            "import { defineConfig } from 'vitest/config'\n"
            "import react from '@vitejs/plugin-react'\n\n"
            "export default defineConfig({\n"
            "  plugins: [react()],\n"
            "  test: {\n"
            "    globals: true,\n"
            "    environment: 'jsdom',\n"
            "    setupFiles: ['./src/setupTests.ts'],\n"
            "    coverage: { provider: 'v8', reporter: ['text'],\n"
            "                include: ['src/App.tsx', 'src/lib/**/*.ts'],\n"
            "                exclude: ['src/main.tsx', 'src/setupTests.ts',\n"
            "                          '**/*.test.tsx'],\n"
            "                thresholds: { statements: 50, branches: 40,\n"
            "                              functions: 50, lines: 50 } },\n"
            "  },\n"
            "})\n", encoding="utf-8")
        (proj / "tsconfig.json").write_text(json.dumps({
            "compilerOptions": {
                "target": "ES2020", "useDefineForClassFields": True,
                "lib": ["ES2020", "DOM", "DOM.Iterable"],
                "module": "ESNext", "skipLibCheck": True,
                "moduleResolution": "Bundler",
                "allowImportingTsExtensions": True,
                "resolveJsonModule": True, "isolatedModules": True,
                "noEmit": True, "jsx": "react-jsx", "strict": True,
                "noUnusedLocals": False, "noUnusedParameters": False,
                "types": ["vitest/globals"],
            },
            "include": ["src"],
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (proj / "index.html").write_text(
            "<!doctype html>\n<html lang=\"zh-CN\"><head><meta charset=\"UTF-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<title>" + proj.name + "</title></head><body><div id=\"root\"></div>"
            "<script type=\"module\" src=\"/src/main.tsx\"></script></body></html>\n",
            encoding="utf-8")
        (proj / "src" / "main.tsx").write_text(
            "import React from 'react'\nimport ReactDOM from 'react-dom/client'\n"
            "import App from './App'\nimport './index.css'\n\n"
            "ReactDOM.createRoot(document.getElementById('root')!).render(\n"
            "  <React.StrictMode><App /></React.StrictMode>)\n", encoding="utf-8")
        (proj / "src" / "setupTests.ts").write_text(
            "import '@testing-library/jest-dom'\n", encoding="utf-8")
        (proj / "src" / "index.css").write_text(
            ":root{font-family:system-ui,Segoe UI,sans-serif}"
            "body{margin:0;min-height:100vh;background:#f8fafc;color:#0f172a}"
            ".container{max-width:960px;margin:0 auto;padding:40px 24px}\n",
            encoding="utf-8")
        if not (proj / "src" / "App.tsx").is_file():
            (proj / "src" / "App.tsx").write_text(
                "export default function App() {\n"
                "  return <main className=\"container\"><h1>Loading...</h1></main>\n}\n",
                encoding="utf-8")
        if backend:
            _delivery_backend_scaffold(proj)
    else:
        if (proj / "app.py").is_file():
            return
        (proj / "app.py").write_text(
            "def main():\n    print('hello')\n\n"
            "if __name__ == '__main__':\n    main()\n", encoding="utf-8")
        (proj / "tests").mkdir(exist_ok=True)
        (proj / "tests" / "test_app.py").write_text(
            "import app\n\ndef test_main():\n    assert callable(app.main)\n",
            encoding="utf-8")

def _delivery_llm_files(proj, docs, kind: str, error: str = "",
                        task: str = "", backend: bool = False):
    import json
    backend = bool(backend or docs.get("_backend"))
    current = ""
    try:
        if kind == "web":
            current = (proj / "src" / "App.tsx").read_text(
                encoding="utf-8", errors="replace")[:4000]
        else:
            current = (proj / "app.py").read_text(
                encoding="utf-8", errors="replace")[:4000]
    except Exception:
        pass
    prompt = (
        "你是资深全栈工程师。根据产品需求/架构，输出严格 JSON（不要 markdown）：\n"
        '{"files":[{"path":"src/App.tsx","content":"完整实现"},\n'        '{"path":"src/App.test.tsx","content":"Vitest + Testing Library 业务测试"}],"notes":["说明"]}\n'
        "约束：只返回要写入的文件；路径必须以 src/ 开头（web）或 app.py/tests/（python）；"
        "不要改 package.json/vite.config/index.html/tsconfig.json；不要引入额外依赖；"
        "必须实现全部核心需求，界面可运行、有错误/空状态处理；"
        "必须同时返回 src/App.test.tsx：用 vitest + @testing-library/react，"
        "覆盖核心业务行为（至少一个真实交互/数据逻辑测试）。\n"
        + ("后端已存在：Python stdlib API /api/items（GET/POST/PATCH/DELETE，SQLite）。"
           "前端必须用相对路径 fetch /api/items 实现核心业务，不要新建后端。\n"
           if backend else "")
        + ("上次构建/测试错误：\n" + str(error)[:2500] + "\n" if error else "")
        + ("\n当前任务：" + str(task)[:500] + "\n" if task else "")
        + ("\n技术雷达候选（仅参考，不要自动引入依赖）：\n"
           + docs.get("_tech_radar_md", "")[:2500] + "\n"
           if docs.get("_tech_radar_md") else "")
        + ("\nTech Brief：\n" + docs.get("_tech_brief_md", "")[:1800] + "\n"
           if docs.get("_tech_brief_md") else "")
        + ("\n研究决策：\n" + docs.get("_research_decisions_md", "")[:1200] + "\n"
           if docs.get("_research_decisions_md") else "")
        + ("\n全网研究：\n" + docs.get("_web_research_md", "")[:1600] + "\n"
           if docs.get("_web_research_md") else "")
        + ("\n依赖提案（不自动安装高风险）：\n"
           + docs.get("_dependency_proposals_md", "")[:1000] + "\n"
           if docs.get("_dependency_proposals_md") else "")
        + ("\n本机生态上下文：\n" + docs.get("_ecosystem_brief", "")[:800] + "\n"
           if docs.get("_ecosystem_brief") else "")
        + ("\n最近研究笔记：\n" + _research_notes_brief()[:1200] + "\n"
           if _research_notes_brief() else "")
        + "\n产品需求文档：\n" + docs.get("spec", "")[:5000]
        + "\n架构文档：\n" + docs.get("arch", "")[:3000]
        + "\n当前代码：\n" + current[:4000])
    try:
        from dgtf_engine.sa.llm import OpenAICompatibleClient
        llm = OpenAICompatibleClient(
            base_url="https://api.deepseek.com/v1", model="deepseek-flash",
            api_key_env="Super_Agent_API_KEY", timeout=90)
        r = llm.chat([{"role": "user", "content": prompt}],
                     temperature=0.2, max_tokens=4000,
                     thinking="disabled", reasoning_effort="low")
        raw = str(getattr(r, "content", "") or "").strip()
        fence = chr(96) * 3
        raw = raw.replace(fence + "json", "").replace(fence, "").strip()
        try:
            d = json.loads(raw)
        except Exception:
            i, j = raw.find("{"), raw.rfind("}")
            d = json.loads(raw[i:j + 1]) if i >= 0 and j > i else None
        if isinstance(d, dict) and isinstance(d.get("files"), list):
            files = []
            for f in d["files"]:
                if not isinstance(f, dict):
                    continue
                p = str(f.get("path") or "").replace("\\", "/")
                c = str(f.get("content") or "")
                if not p or len(c) > 200000:
                    continue
                if kind == "web" and not p.startswith("src/"):
                    continue
                if kind == "python" and not (p == "app.py" or p.startswith("tests/")):
                    continue
                files.append({"path": p, "content": c})
            if files:
                return {"files": files, "notes": d.get("notes") or [],
                        "source": "remote_llm"}
    except Exception:
        pass
    # deterministic fallback
    if kind == "web":
        body = ("export default function App() {\n"
                "  return (\n"
                "    <main className=\"container\">\n"
                "      <h1>" + proj.name + "</h1>\n"
                "      <p>由 SA 自主交付的初版页面。</p>\n"
                "      <ul>" +
                "".join("<li>" + str(x)[:100] + "</li>" for x in
                        docs.get("spec", "").splitlines()[:8]) +
                "</ul>\n    </main>\n  )\n}\n")
        test_body = (
            "import { render, screen } from '@testing-library/react'\n"
            "import { describe, it, expect } from 'vitest'\n"
            "import App from './App'\n\n"
            "describe('App', () => {\n"
            "  it('renders main content', () => {\n"
            "    render(<App />)\n"
            "    expect(screen.getByRole('heading')).toBeInTheDocument()\n"
            "  })\n})\n")
        return {"files": [{"path": "src/App.tsx", "content": body},
                          {"path": "src/App.test.tsx", "content": test_body}],
                "notes": ["fallback"], "source": "fallback"}
    body = ("def main():\n    print('" + proj.name + " delivered')\n\n"
            "if __name__ == '__main__':\n    main()\n")
    return {"files": [{"path": "app.py", "content": body}],
            "notes": ["fallback"], "source": "fallback"}


def _delivery_apply(proj, files, backup_dir):
    import shutil
    import time
    from pathlib import Path
    applied = []
    for f in files:
        rel = str(f.get("path") or "")
        p = _safe_path(str(proj / rel))
        if p is None or not str(p).startswith(str(proj.resolve())):
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        if p.is_file():
            bp = backup_dir / rel
            bp.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, bp)
        p.write_text(str(f.get("content") or ""), encoding="utf-8")
        applied.append(rel)
    return applied


def _delivery_quality(proj, kind, build, e2e, backend_test=None):
    import json
    checks = []
    checks.append({"name": "build", "ok": bool(build and build.get("ok"))})
    rel = str(proj.relative_to(_root()))
    if kind == "web":
        checks.append({"name": "e2e", "ok": bool(e2e and e2e.get("ok"))})
        load_ms = (e2e or {}).get("load_ms")
        checks.append({"name": "performance",
                       "ok": bool(load_ms is None or float(load_ms) < 5000),
                       "detail": {"load_ms": load_ms}})
        dist = proj / "dist"
        size = 0
        try:
            size = sum(p.stat().st_size for p in dist.rglob("*") if p.is_file())
        except Exception:
            pass
        checks.append({"name": "bundle_size", "ok": 0 < size < 5 * 1024 * 1024,
                       "detail": size})
        bad = []
        for p in (proj / "src").rglob("*"):
            if p.is_file() and p.suffix in (".jsx", ".js", ".ts", ".tsx"):
                t = p.read_text(encoding="utf-8", errors="replace")
                if "dangerouslySetInnerHTML" in t or "eval(" in t \
                        or "sk-" in t or "api_key=" in t.lower():
                    bad.append(str(p.relative_to(proj)))
        checks.append({"name": "security", "ok": not bad, "detail": bad})
        try:
            scripts = (json.loads((proj / "package.json").read_text(
                encoding="utf-8")).get("scripts") or {})
        except Exception:
            scripts = {}
        for name in ("lint", "typecheck", "test"):
            if name not in scripts:
                checks.append({"name": name, "ok": True,
                               "detail": "not_configured"})
                continue
            r = _safe_engineering_task(
                '在 ' + rel + ' 目录运行 "pnpm run ' + name + '"')
            checks.append({"name": name, "ok": bool(r and r.get("ok")),
                           "detail": str((r or {}).get("answer") or "")[-400:]})
        if "coverage" in scripts:
            rc = _safe_engineering_task(
                '在 ' + rel + ' 目录运行 "pnpm run coverage"')
            checks.append({"name": "coverage", "ok": bool(rc and rc.get("ok")),
                           "detail": str((rc or {}).get("answer") or "")[-600:]})
        else:
            checks.append({"name": "coverage", "ok": True,
                           "detail": "not_configured"})
    else:
        checks.append({"name": "pytest", "ok": bool(build and build.get("ok"))})
        checks.append({"name": "coverage", "ok": True,
                       "detail": "pytest gate; coverage provider optional"})
    if (proj / "Dockerfile").is_file():
        _dk = (proj / "Dockerfile").read_text(encoding="utf-8", errors="replace")
        _cloud_ok = ("FROM " in _dk and ("CMD " in _dk or "COPY " in _dk))
        checks.append({"name": "cloud_readiness", "ok": _cloud_ok,
                       "detail": {"dockerfile": True,
                                  "render": (proj / "render.yaml").is_file(),
                                  "fly": (proj / "fly.toml").is_file()}})
    if (proj / "server.py").is_file():
        checks.append(_backend_perf_check(proj))
        checks.append(_backend_security_check(proj))
    if backend_test is not None:
        checks.append({"name": "backend_test",
                       "ok": bool(backend_test.get("ok")),
                       "detail": str(backend_test.get("answer") or "")[-600:]})
    return checks


def _autonomous_delivery_task(text: str):
    """Autonomous delivery: approved baseline -> code -> build/test/E2E/quality -> package."""
    import json
    import re
    import shutil
    import time
    t = str(text or "").strip()
    if not re.search(r"(?:自主|全自动|自动)交付|交付产品", t):
        return None
    proj = _product_dir_from_text(t)
    if proj is None:
        return {"ok": False, "backend": "local_delivery",
                "error": "product_not_found"}
    if not (proj / "docs" / "BASELINE_APPROVED.json").is_file():
        return {"ok": False, "backend": "local_delivery",
                "error": "baseline_not_approved"}
    try:
        _td0 = json.loads((proj / "docs" / "TASKS.json").read_text(
            encoding="utf-8"))
        if str(_td0.get("baseline_status")) == "iteration_draft":
            _ig = str(_td0.get("iteration_gate") or "")
            return {"ok": False, "backend": "local_delivery",
                    "error": "iteration_not_approved",
                    "gate_id": _ig,
                    "answer": "迭代任务尚未确认；请先：确认迭代 " + _ig}
    except Exception:
        pass
    docs = _delivery_read_docs(proj)
    _stk = _delivery_stack_check(docs)
    if not _stk.get("ok"):
        return {"ok": False, "backend": "local_delivery",
                "error": "unsupported_stack",
                "detail": _stk,
                "answer": str(_stk.get("message") or "")}
    stack = ""
    try:
        stack = (proj / "docs" / "ARCHITECTURE.md").read_text(
            encoding="utf-8", errors="replace")
    except Exception:
        pass
    kind = _delivery_kind(stack)
    _alltext = (stack + "\n" + docs.get("spec", "")).lower()
    need_backend = kind == "web" and any(
        k in _alltext for k in ("后端", "backend", "rest api",
                                "api 服务", "fullstack", "全栈"))
    docs["_backend"] = need_backend
    _pol = _autonomy_policy()
    _risk = _autonomy_risk(proj, str(docs.get("spec", "")))
    _auto_sign = bool(
        _pol.get("allow_auto_final_signoff")
        and _autonomy_tier_allowed(_risk, _pol)
        and str(_pol.get("mode") or "") in
        ("autonomous", "autonomous_low_risk", "autonomous_medium"))
    try:
        from dgtf_engine.sa.ecosystem import brief as _eco_brief
        docs["_ecosystem_brief"] = _eco_brief()
    except Exception:
        docs["_ecosystem_brief"] = ""
    _radar = _tech_radar_scan(proj, docs, stack)
    docs["_tech_radar"] = _radar
    try:
        docs["_tech_radar_md"] = (proj / "docs" / "TECH_RADAR.md").read_text(
            encoding="utf-8", errors="replace")[:4000]
    except Exception:
        docs["_tech_radar_md"] = ""
    _tb = _delivery_tech_brief(proj, docs, _radar)
    try:
        docs["_tech_brief_md"] = (proj / "docs" / "TECH_BRIEF.md").read_text(
            encoding="utf-8", errors="replace")[:4000]
    except Exception:
        docs["_tech_brief_md"] = ""
    _dec = _delivery_research_decisions(proj, docs, _radar, need_backend)
    try:
        docs["_research_decisions_md"] = (
            proj / "docs" / "RESEARCH_DECISIONS.md").read_text(
                encoding="utf-8", errors="replace")[:2500]
    except Exception:
        docs["_research_decisions_md"] = ""
    _webbr = _delivery_web_brief(proj, docs, stack)
    try:
        docs["_web_research_md"] = (proj / "docs" / "WEB_RESEARCH.md").read_text(
            encoding="utf-8", errors="replace")[:3000]
    except Exception:
        docs["_web_research_md"] = ""
    _dsug = _delivery_dependency_suggestions(proj, docs, _radar)
    try:
        docs["_dependency_proposals_md"] = (
            proj / "docs" / "DEPENDENCY_PROPOSALS.md").read_text(
                encoding="utf-8", errors="replace")[:2000]
    except Exception:
        docs["_dependency_proposals_md"] = ""
    ts = time.strftime("%Y%m%d_%H%M%S")
    backup = _root() / "dgtf_memory" / "delivery_backups" / (proj.name + "_" + ts)
    backup.mkdir(parents=True, exist_ok=True)
    stages = []
    applied_all = []
    stages.append({"stage": "tech_scan",
                   "ok": bool(_radar.get("ok") or _radar.get("skipped")),
                   "detail": {"queries": _radar.get("queries"),
                              "items": len(_radar.get("items") or []),
                              "skipped": bool(_radar.get("skipped"))}})
    stages.append({"stage": "tech_brief", "ok": bool(_tb.get("ok")),
                   "detail": _tb})
    stages.append({"stage": "research_decisions", "ok": bool(_dec.get("ok")),
                   "detail": _dec})
    stages.append({"stage": "web_research", "ok": bool(_webbr.get("ok")),
                   "detail": _webbr})
    stages.append({"stage": "dependency_proposals",
                   "ok": bool(_dsug.get("ok")),
                   "detail": _dsug})
    _delivery_scaffold(proj, kind, backend=need_backend)
    stages.append({"stage": "scaffold", "ok": True,
                   "kind": kind + ("+backend" if need_backend else "")})
    tasks = []
    try:
        tasks = [t for t in (json.loads((proj / "docs" / "TASKS.json").read_text(
            encoding="utf-8")).get("tasks") or [])
                 if str(t.get("status") or "pending") == "pending"]
    except Exception:
        tasks = []
    if not tasks:
        tasks = [{"id": "T0", "title": "实现产品全部核心需求"}]
    _base_ids = {str(t.get("id") or "?") for t in tasks}
    tasks = _augment_tasks_from_decisions(tasks, need_backend, _dec)
    _added = [t for t in tasks if str(t.get("id") or "?") not in _base_ids]
    if _added:
        stages.append({"stage": "research_tasks", "ok": True,
                       "added": [t.get("id") for t in _added]})
    _waves = _task_waves(tasks)
    _state = {"schema": "dgtf.task_state.v1", "product": proj.name,
              "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
              "round": 1, "waves": len(_waves), "tasks": {}}
    for _wi, _wtasks in enumerate(_waves, 1):
        for _tk in _wtasks:
            _state["tasks"][str(_tk.get("id") or "?")] = {
                "title": str(_tk.get("title") or ""), "status": "pending",
                "wave": _wi, "attempts": 0, "rounds": [], "files": [],
                "evidence": ""}
    _spath = proj / "docs" / "TASK_STATE.json"
    def _save_state(note=""):
        _state["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        if note:
            _state["note"] = note
        _spath.write_text(json.dumps(_state, ensure_ascii=False, indent=1) + "\n",
                          encoding="utf-8")
    _save_state("planned")
    _exec = ["# 执行计划", "", "## 依赖波次", ""]
    _i = 0
    for _wi, _wtasks in enumerate(_waves, 1):
        _exec.append("### 波次 %d" % _wi)
        for _tk in _wtasks:
            _i += 1
            _exec.append("%d. %s — %s" % (
                _i, str(_tk.get("id") or "?"), str(_tk.get("title") or "")))
            _exec.append("   - 验收：" + str(", ".join(_tk.get("acceptance") or []) or "自动质量门"))
    if docs.get("_tech_brief_md"):
        _exec += ["", "## 研究依据", ""]
        _exec += [x for x in str(docs.get("_tech_brief_md")).splitlines()
                  if x.strip()][:10]
    if docs.get("_research_decisions_md"):
        _exec += ["", "## 研究决策", ""]
        _exec += [x for x in str(docs.get("_research_decisions_md")).splitlines()
                  if x.strip()][:8]
    if docs.get("_web_research_md"):
        _exec += ["", "## 全网研究", ""]
        _exec += [x for x in str(docs.get("_web_research_md")).splitlines()
                  if x.strip()][:8]
    (proj / "docs" / "EXECUTION_PLAN.md").write_text(
        "\n".join(_exec) + "\n", encoding="utf-8")
    applied_total = []
    sources = []
    from concurrent.futures import ThreadPoolExecutor, as_completed
    _done_tasks = 0
    for _wi, _wtasks in enumerate(_waves, 1):
        _selected = []
        for _tk in _wtasks:
            if _done_tasks >= 4:
                break
            _selected.append(_tk)
            _done_tasks += 1
        if not _selected:
            continue
        for _group in _task_conflict_groups(_selected):
            _gens = {}
            _wss = {}
            _merge_mode = "serial"
            if len(_group) > 1:
                import tempfile
                _titles = {str(t.get("id") or "?"):
                           str(t.get("title") or t.get("id") or "实现任务")
                           for t in _group}
                _scopes = {str(t.get("id") or "?"): _task_scope_paths(t)
                           for t in _group}
                for _tk in _group:
                    _tid = str(_tk.get("id") or "?")
                    try:
                        _ws = Path(tempfile.mkdtemp(
                            prefix="dgtf_par_", dir=str(_root() / "dgtf_memory")))
                        shutil.copytree(
                            proj, _ws / "proj",
                            ignore=shutil.ignore_patterns(
                                "node_modules", "dist", ".git", "*.db"))
                        _wss[_tid] = _ws
                    except Exception:
                        _wss[_tid] = None
                with ThreadPoolExecutor(max_workers=min(4, len(_group))) as _ex:
                    _futs = {}
                    for _tk in _group:
                        _tid = str(_tk.get("id") or "?")
                        _srcp = (_wss.get(_tid) / "proj") if _wss.get(_tid) else proj
                        _task_desc = (_titles[_tid] + "\n文件范围: " +
                                      ", ".join(_scopes[_tid]))
                        _futs[_ex.submit(_delivery_llm_files, _srcp, docs,
                                         kind, "", _task_desc)] = _tid
                    for _f in as_completed(_futs):
                        _tid = _futs[_f]
                        try:
                            _gens[_tid] = _f.result()
                        except Exception:
                            _gens[_tid] = None
                for _tk in _group:
                    _tid = str(_tk.get("id") or "?")
                    _gen = _gens.get(_tid)
                    if not isinstance(_gen, dict):
                        continue
                    _files = _gen.get("files") or []
                    _in_scope = []
                    for _f in _files:
                        _fp = str(_f.get("path") or "").replace("\\", "/")
                        if any(_fp == _s.rstrip("/") or
                               _fp.startswith(_s.rstrip("/") + "/")
                               for _s in _scopes[_tid]):
                            _in_scope.append(_f)
                    if _in_scope:
                        _gen["files"] = _in_scope
                        _gen["scope_filtered"] = True
                    else:
                        _gen["scope_filtered"] = False
                _seen_paths = set()
                _conflict = False
                for _tk in _group:
                    for _f in ((_gens.get(str(_tk.get("id") or "?")) or {}).get("files") or []):
                        _fp = str(_f.get("path") or "")
                        if _fp in _seen_paths:
                            _conflict = True
                        _seen_paths.add(_fp)
                _merge_mode = "workspace_merge" if not _conflict else "serial_conflict"
                stages.append({"stage": "parallel_wave_%d" % _wi,
                               "ok": all(v is not None for v in _gens.values()),
                               "ids": [str(t.get("id") or "?") for t in _group],
                               "count": len(_group),
                               "workspace_isolated": any(v for v in _wss.values()),
                               "merge_mode": _merge_mode})
            for _tk in _group:
                _tid = str(_tk.get("id") or "?")
                _st = _state["tasks"].get(_tid) or {}
                _st["attempts"] = int(_st.get("attempts") or 0) + 1
                _st["status"] = "in_progress"
                _st.setdefault("rounds", []).append({"round": 1,
                                                     "at": time.strftime("%Y-%m-%dT%H:%M:%S")})
                _save_state("executing:" + _tid)
                _task_title = str(_tk.get("title") or _tk.get("id") or "实现任务")
                generated = _gens.get(_tid) if len(_group) > 1 else \
                    _delivery_llm_files(proj, docs, kind, task=_task_title)
                if generated is None:
                    _st["status"] = "failed"
                    _save_state("failed:" + _tid)
                    stages.append({"stage": "task_" + _tid, "ok": False,
                                   "title": _task_title, "error": "parallel_gen_failed"})
                    continue
                applied = _delivery_apply(proj, generated.get("files") or [], backup)
                applied_all.extend(applied)
                applied_total.extend(applied)
                sources.append(generated.get("source"))
                _st["files"] = applied
                _st["parallel"] = len(_group) > 1
                _st["merge_mode"] = _merge_mode
                _st["workspace_isolated"] = bool(_wss.get(_tid))
                _st["status"] = "generated"
                _save_state("generated:" + _tid)
                stages.append({"stage": "task_" + _tid,
                               "ok": bool(applied), "title": _task_title,
                               "source": generated.get("source"), "files": applied,
                               "parallel": len(_group) > 1,
                               "merge_mode": _merge_mode,
                               "workspace_isolated": bool(_wss.get(_tid))})
            for _ws0 in _wss.values():
                if _ws0 is not None:
                    shutil.rmtree(_ws0, ignore_errors=True)
    if kind == "web" and not (proj / "src" / "App.test.tsx").is_file():
        _fb_test = (
            "import { render, screen } from '@testing-library/react'\n"
            "import { describe, it, expect } from 'vitest'\n"
            "import App from './App'\n\n"
            "describe('App', () => {\n"
            "  it('renders main content', () => {\n"
            "    render(<App />)\n"
            "    expect(screen.getByRole('heading')).toBeInTheDocument()\n"
            "  })\n})\n")
        _tpath = proj / "src" / "App.test.tsx"
        _tpath.write_text(_fb_test, encoding="utf-8")
        applied_total.append("src/App.test.tsx")
        applied_all.append("src/App.test.tsx")
    stages.append({"stage": "generate", "ok": bool(applied_total),
                   "source": "task_loop", "files": applied_total,
                   "sources": sources})
    _css_fixed = _delivery_ensure_css(proj)
    if _css_fixed:
        stages.append({"stage": "ensure_css", "ok": True,
                       "files": _css_fixed})
    rel = str(proj.relative_to(_root()))
    build = None
    e2e = None
    repair_rounds = 0

    def _run_e2e():
        if need_backend:
            return _fullstack_e2e_task(proj)
        return _frontend_e2e_task(
            '对 ' + rel + '/dist 做浏览器 E2E')

    if kind == "web":
        inst = _safe_engineering_task('在 ' + rel + ' 目录运行 "pnpm install"')
        stages.append({"stage": "install", "ok": bool(inst and inst.get("ok")),
                       "detail": str((inst or {}).get("answer") or "")[-400:]})
        for attempt in range(3):
            build = _safe_engineering_task('在 ' + rel + ' 目录运行 "pnpm run build"')
            stages.append({"stage": "build_%d" % (attempt + 1),
                           "ok": bool(build and build.get("ok")),
                           "detail": str((build or {}).get("answer") or "")[-1000:]})
            if build and build.get("ok"):
                break
            if attempt < 2:
                generated = _delivery_llm_files(
                    proj, docs, kind,
                    error=str((build or {}).get("answer") or "")[:2500])
                applied2 = _delivery_apply(
                    proj, generated.get("files") or [], backup)
                applied_all.extend(applied2)
                stages.append({"stage": "repair_%d" % (attempt + 1),
                               "ok": bool(applied2), "files": applied2,
                               "source": generated.get("source")})
                repair_rounds += 1
        if build and build.get("ok"):
            for e_attempt in range(3):
                e2e = _run_e2e()
                if e2e and e2e.get("ok"):
                    break
                if e_attempt >= 2:
                    break
                _err = str((e2e or {}).get("answer")
                           or (e2e or {}).get("error")
                           or (e2e or {}).get("checks") or "")[:2500]
                generated = _delivery_llm_files(
                    proj, docs, kind, error="浏览器 E2E 失败：\n" + _err)
                applied3 = _delivery_apply(
                    proj, generated.get("files") or [], backup)
                applied_all.extend(applied3)
                stages.append({"stage": "repair_e2e_%d" % (e_attempt + 1),
                               "ok": bool(applied3),
                               "files": applied3,
                               "source": generated.get("source")})
                if not applied3:
                    break
                build = _safe_engineering_task(
                    '在 ' + rel + ' 目录运行 "pnpm run build"')
                stages.append({"stage": "rebuild_after_e2e_%d" % (e_attempt + 1),
                               "ok": bool(build and build.get("ok")),
                               "detail": str((build or {}).get("answer") or "")[-800:]})
                if not (build and build.get("ok")):
                    break
            stages.append({"stage": "e2e", "ok": bool(e2e and e2e.get("ok")),
                           "detail": str((e2e or {}).get("screenshot") or "")})
            _cloud = _delivery_cloud_files(proj, need_backend)
            stages.append({"stage": "cloud_ready", "ok": bool(_cloud),
                           "detail": _cloud})
    else:
        build = {"ok": True, "answer": "python app scaffold"}
        import subprocess
        import sys
        cp = subprocess.run([sys.executable, "-m", "pytest", "-q"],
                            cwd=str(proj), capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=120)
        build = {"ok": cp.returncode == 0,
                 "answer": ((cp.stdout or "") + (cp.stderr or ""))[-2000:]}
        stages.append({"stage": "pytest", "ok": build["ok"],
                       "detail": build["answer"][-800:]})
    backend_test = None
    if need_backend:
        import subprocess as _sp
        import sys as _sys
        _bcp = _sp.run([_sys.executable, "-m", "pytest", "-q",
                        "tests"], cwd=str(proj),
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=120)
        backend_test = {"ok": _bcp.returncode == 0,
                        "answer": ((_bcp.stdout or "") + (_bcp.stderr or ""))[-1200:]}
        stages.append({"stage": "backend_test", "ok": backend_test["ok"],
                       "detail": backend_test["answer"][-600:]})
    quality = _delivery_quality(proj, kind, build, e2e, backend_test)
    q_ok = all(x.get("ok") for x in quality)
    for q_attempt in range(3):
        if q_ok or q_attempt >= 2 or kind != "web":
            break
        _failed = [c for c in quality if not c.get("ok")]
        _qerr = "；".join(
            str(c.get("name")) + ": " + str(c.get("detail") or "")[:900]
            for c in _failed)[:2600]
        generated = _delivery_llm_files(
            proj, docs, kind,
            error="质量门失败（typecheck/test/coverage）：\n" + _qerr,
            task="修复 TypeScript 类型错误、测试失败并提高业务覆盖率")
        applied4 = _delivery_apply(
            proj, generated.get("files") or [], backup)
        applied_all.extend(applied4)
        stages.append({"stage": "repair_quality_%d" % (q_attempt + 1),
                       "ok": bool(applied4), "files": applied4,
                       "source": generated.get("source")})
        if not applied4:
            break
        build = _safe_engineering_task(
            '在 ' + rel + ' 目录运行 "pnpm run build"')
        stages.append({"stage": "rebuild_after_quality_%d" % (q_attempt + 1),
                       "ok": bool(build and build.get("ok")),
                       "detail": str((build or {}).get("answer") or "")[-800:]})
        if not (build and build.get("ok")):
            break
        e2e = _run_e2e()
        quality = _delivery_quality(proj, kind, build, e2e, backend_test)
        q_ok = all(x.get("ok") for x in quality)
    # task-level re-planning rounds (stateful, bounded)
    for _rnd in range(2, 4):
        if q_ok or kind != "web":
            break
        _failed_tids = [str(_tid) for _tid in (_state.get("tasks") or {})
                        if str((_state["tasks"][_tid] or {}).get("status"))
                        not in ("done",)]
        if not _failed_tids:
            break
        _qerr = "；".join(
            str(c.get("name")) + ": " + str(c.get("detail") or "")[:700]
            for c in quality if not c.get("ok"))[:2400]
        for _tid in _failed_tids[:4]:
            _st = _state["tasks"][_tid]
            _st["attempts"] = int(_st.get("attempts") or 0) + 1
            _st.setdefault("rounds", []).append(
                {"round": _rnd, "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                 "reason": "quality_replan"})
            _st["status"] = "replanning"
            _save_state("replan:%s:%d" % (_tid, _rnd))
            _gen = _delivery_llm_files(
                proj, docs, kind, error="第%d轮任务重规划，质量门失败：\n%s" % (_rnd, _qerr),
                task=str(_st.get("title") or _tid))
            _ap = _delivery_apply(proj, _gen.get("files") or [], backup)
            applied_all.extend(_ap)
            _st["files"] = _ap
            _st["status"] = "generated" if _ap else "failed"
            stages.append({"stage": "replan_%s_%d" % (_tid, _rnd),
                           "ok": bool(_ap), "files": _ap,
                           "source": _gen.get("source")})
        build = _safe_engineering_task(
            '在 ' + rel + ' 目录运行 "pnpm run build"')
        stages.append({"stage": "rebuild_replan_%d" % _rnd,
                       "ok": bool(build and build.get("ok")),
                       "detail": str((build or {}).get("answer") or "")[-700:]})
        if not (build and build.get("ok")):
            break
        e2e = _run_e2e()
        quality = _delivery_quality(proj, kind, build, e2e, backend_test)
        q_ok = all(x.get("ok") for x in quality)
        _state["round"] = _rnd
        _save_state("round:%d:%s" % (_rnd, "PASS" if q_ok else "FAIL"))
    stages.append({"stage": "quality", "ok": q_ok, "checks": quality})
    _rsec = _risk_security_gate(proj, _risk, docs)
    stages.append({"stage": "risk_security", "ok": bool(_rsec.get("ok")),
                   "detail": _rsec})
    # auto acceptance + final gate
    vr = _product_verify_task("验收产品 " + rel)
    stages.append({"stage": "acceptance", "ok": bool(vr and vr.get("ok")),
                   "detail": (vr or {}).get("answer", "")[:1200]})
    final_gate = ""
    final_signed = False
    if vr and vr.get("ok"):
        ar = _product_autonomous_accept_task("自主验收 " + rel)
        final_gate = str((ar or {}).get("gate_id") or "")
        stages.append({"stage": "final_gate", "ok": bool(ar and ar.get("ok")),
                       "gate_id": final_gate})
        _pre_ok = bool(q_ok and build and build.get("ok")
                       and e2e and e2e.get("ok")
                       and _rsec.get("ok")
                       and (backend_test is None or backend_test.get("ok")))
        if _auto_sign and final_gate and _pre_ok:
            _fs = _product_final_signoff_task(
                "最终确认验收 " + final_gate, auto=True)
            final_signed = bool(_fs and _fs.get("ok"))
            stages.append({"stage": "final_signed", "ok": final_signed,
                           "gate_id": final_gate,
                           "signed_by": (_fs or {}).get("signed_by"),
                           "detail": (_fs or {}).get("error")})
    # deploy dry-run
    dep = _deploy_plan_task("生成部署产物 " + rel)
    dry = _deploy_dry_run_task("部署 dry-run " + rel)
    stages.append({"stage": "deploy_dry_run", "ok": bool(dry and dry.get("ok")),
                   "gate_id": (dep or {}).get("gate_id")})
    # delivery package
    pkg = _root() / "deliveries" / (proj.name + "_" + ts)
    pkg.mkdir(parents=True, exist_ok=True)
    try:
        if kind == "web" and (proj / "dist").is_dir():
            shutil.copytree(proj / "dist", pkg / "dist", dirs_exist_ok=True)
            if need_backend:
                for _f in ("server.py", "requirements.txt"):
                    if (proj / _f).is_file():
                        shutil.copyfile(proj / _f, pkg / _f)
                if (proj / "tests" / "test_api.py").is_file():
                    (pkg / "backend_tests").mkdir(exist_ok=True)
                    shutil.copyfile(proj / "tests" / "test_api.py",
                                    pkg / "backend_tests" / "test_api.py")
        elif kind == "python":
            for f in ("app.py", "tests"):
                s = proj / f
                if s.is_file():
                    shutil.copyfile(s, pkg / f)
                elif s.is_dir():
                    shutil.copytree(s, pkg / f, dirs_exist_ok=True)
        for _cf in ("Dockerfile", ".dockerignore", "render.yaml", "fly.toml"):
            _cp = proj / _cf
            if _cp.is_file():
                shutil.copyfile(_cp, pkg / _cf)
        for f in ("README.md", "docs"):
            s = proj / f
            if s.is_file():
                shutil.copyfile(s, pkg / f)
            elif s.is_dir():
                shutil.copytree(s, pkg / f, dirs_exist_ok=True)
        (pkg / "DELIVERY.md").write_text(
            "# 交付包 " + proj.name + "\n\n- 生成：" + ts +
            "\n- 类型：" + kind + ("+backend" if need_backend else "") +
            "\n- 构建：" + ("PASS" if build and build.get("ok") else "FAIL") +
            "\n- E2E：" + ("PASS" if e2e and e2e.get("ok") else "FAIL") +
            "\n- 后端测试：" + ("PASS" if backend_test and backend_test.get("ok") else "N/A") +
            "\n- 质量门：" + str(q_ok) +
            "\n- 最终签署门：" + (final_gate or "未生成") +
            "\n", encoding="utf-8")
        _runbook = ("# 运行手册\n\n## Web\n\n"
                    "- 静态：python -m http.server 8000 -d dist\n"
                    "- 构建：pnpm install && pnpm run build\n")
        if need_backend:
            _runbook += ("\n## 全栈（API + SQLite + 静态前端）\n\n"
                         "- 启动：python server.py --port 8000 --db app.db\n"
                         "- 访问：http://127.0.0.1:8000/\n"
                         "- 测试：python -m pytest tests/test_api.py -q\n")
        _runbook += "\n## 回滚\n\n- 删除交付目录；恢复上一版本 dist。\n"
        (pkg / "RUNBOOK.md").write_text(_runbook, encoding="utf-8")
        (pkg / "ROLLBACK.md").write_text(
            "# 回滚\n\n- 代码备份：" + str(backup.relative_to(_root())) +
            "\n- 恢复文件后重新构建；\n- 产物：dist/。\n", encoding="utf-8")
        (pkg / "manifest.json").write_text(json.dumps({
            "schema": "dgtf.delivery.v1", "product": proj.name,
            "kind": kind, "backend": bool(need_backend),
            "research": {
                "tech_brief": (proj / "docs" / "TECH_BRIEF.md").is_file(),
                "web_research": (proj / "docs" / "WEB_RESEARCH.md").is_file(),
                "decisions": (proj / "docs" / "RESEARCH_DECISIONS.md").is_file(),
                "tech_radar": (proj / "docs" / "TECH_RADAR.md").is_file(),
                "dependency_proposals":
                    (proj / "docs" / "DEPENDENCY_PROPOSALS.json").is_file(),
            },
            "created_at": ts, "stages": stages,
            "final_gate": final_gate,
            "package": str(pkg.relative_to(_root()))},
            ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        stages.append({"stage": "package", "ok": True,
                       "path": str(pkg.relative_to(_root()))})
    except Exception as exc:
        stages.append({"stage": "package", "ok": False,
                       "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])})
    ok = all(s.get("ok") for s in stages
             if s.get("stage") in ("scaffold", "generate", "install", "e2e",
                                   "quality", "risk_security", "acceptance", "final_gate",
                                   "deploy_dry_run", "package"))
    try:
        _tp = proj / "docs" / "TASKS.json"
        _td = json.loads(_tp.read_text(encoding="utf-8"))
        _ids = {str(t.get("id")) for t in tasks}
        for _t in _td.get("tasks") or []:
            if str(_t.get("id")) in _ids:
                _t["status"] = "done" if ok else "failed"
                _t["evidence"] = "autonomous_delivery:" + ("PASS" if ok else "FAIL")
        _td["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        _tp.write_text(json.dumps(_td, ensure_ascii=False, indent=1) + "\n",
                       encoding="utf-8")
        for _tid, _st in (_state.get("tasks") or {}).items():
            _st["status"] = "done" if ok else "failed"
            _st["evidence"] = "autonomous_delivery:" + ("PASS" if ok else "FAIL")
        _state["rounds"] = [{"round": 1, "result": "PASS" if ok else "FAIL",
                             "at": time.strftime("%Y-%m-%dT%H:%M:%S")}]
        _save_state("finished")
    except Exception:
        pass
    if not ok:
        restored = []
        for rel0 in applied_all:
            p0 = _safe_path(str(proj / rel0))
            bp0 = backup / rel0
            try:
                if bp0.is_file():
                    shutil.copyfile(bp0, p0)
                elif p0 and p0.is_file():
                    p0.unlink()
                restored.append(rel0)
            except Exception:
                pass
        stages.append({"stage": "rollback", "ok": True,
                       "detail": restored})
    lines = ["自主交付 " + proj.name + "：" + ("PASS" if ok else "FAIL")]
    for s in stages:
        lines.append("  %s %s" % ("PASS" if s.get("ok") else "FAIL",
                                  s.get("stage")))
    if final_gate and final_signed:
        lines.append("最终签署：SA 策略自动签署 " + final_gate)
    elif final_gate:
        lines.append("最终签署门：" + final_gate + "（待人类签署）")
        lines.append("签署命令：最终确认验收 " + final_gate)
    lines.append("交付包：" + str(pkg.relative_to(_root())))
    _next_action = ""
    _auto_gate = ""
    if not ok:
        _next_action = "失败修复 " + rel
        try:
            _afr = _failure_repair_task("失败修复 " + rel)
            if _afr and _afr.get("ok") and _afr.get("gate_id"):
                _auto_gate = str(_afr.get("gate_id"))
                _next_action = "确认迭代 " + _auto_gate
                lines.append("已自动生成修复提案；下一步：" + _next_action)
            else:
                lines.append("下一步：" + _next_action)
        except Exception:
            lines.append("下一步：" + _next_action)
    try:
        _lp = _root() / "dgtf_memory" / "learning" / "lessons.jsonl"
        _lp.parent.mkdir(parents=True, exist_ok=True)
        _failed = [str(s.get("stage")) for s in stages if not s.get("ok")]
        with _lp.open("a", encoding="utf-8") as _lf:
            _lf.write(json.dumps({
                "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "kind": "delivery", "product": proj.name, "ok": bool(ok),
                "failed_stages": _failed[:8],
                "final_gate": final_gate,
                "rounds": int(_state.get("round") or 1),
            }, ensure_ascii=False) + "\n")
    except Exception:
        pass
    return {"ok": ok, "backend": "local_delivery", "detail": "autonomous_delivery",
            "path": rel, "final_gate": final_gate,
            "final_signed": final_signed,
            "risk": _risk, "autonomy_policy": _pol.get("mode"),
            "next_action": _next_action,
            "auto_repair_gate": _auto_gate,
            "package": str(pkg.relative_to(_root())), "stages": stages,
            "answer": "\n".join(lines)[:5000]}

def _delivery_backend_scaffold(proj):
    import json
    if (proj / "server.py").is_file():
        _delivery_backend_harden(proj)
        return
    (proj / "tests").mkdir(parents=True, exist_ok=True)
    (proj / "server.py").write_text(
        "import argparse\nimport json\nimport mimetypes\nimport sqlite3\n"
        "from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler\n"
        "from pathlib import Path\n\n"
        "DB_PATH = 'app.db'\nSTATIC_DIR = 'dist'\n\n"
        "def _conn():\n    c = sqlite3.connect(DB_PATH)\n    c.row_factory = sqlite3.Row\n    return c\n\n"
        "def init_db():\n    with _conn() as c:\n"
        "        c.execute('CREATE TABLE IF NOT EXISTS items ('\n"
        "                  'id INTEGER PRIMARY KEY AUTOINCREMENT,'\n"
        "                  'title TEXT NOT NULL, done INTEGER DEFAULT 0)')\n\n"
        "class Handler(BaseHTTPRequestHandler):\n"
        "    def _json(self, code, obj):\n"
        "        raw = json.dumps(obj, ensure_ascii=False).encode('utf-8')\n"
        "        self.send_response(code)\n"
        "        self.send_header('Content-Type', 'application/json; charset=utf-8')\n"
        "        self.send_header('Content-Length', str(len(raw)))\n        self.end_headers()\n        self.wfile.write(raw)\n\n"
        "    def _body(self):\n        n = int(self.headers.get('Content-Length') or 0)\n"
        "        try:\n            return json.loads(self.rfile.read(n).decode('utf-8') or '{}')\n"
        "        except Exception:\n            return {}\n\n"
        "    def do_GET(self):\n"
        "        if self.path.split('?')[0] == '/api/items':\n"
        "            with _conn() as c:\n"
        "                rows = [dict(x) for x in c.execute('SELECT id,title,done FROM items ORDER BY id DESC')]\n"
        "            return self._json(200, {'items': rows})\n"
        "        p = self.path.split('?')[0].lstrip('/') or 'index.html'\n"
        "        fp = Path(STATIC_DIR) / p\n"
        "        if not fp.is_file():\n"
        "            if '.' in p.rsplit('/', 1)[-1]:\n"
        "                return self._json(404, {'error': 'not found'})\n"
        "            fp = Path(STATIC_DIR) / 'index.html'\n"
        "        if fp.is_file():\n"
        "            raw = fp.read_bytes()\n            self.send_response(200)\n"
        "            ctype = mimetypes.guess_type(str(fp))[0] or 'application/octet-stream'\n"
        "            self.send_header('Content-Type', ctype)\n"
        "            self.send_header('Content-Length', str(len(raw)))\n            self.end_headers()\n"
        "            self.wfile.write(raw)\n        else:\n            self._json(404, {'error': 'not found'})\n\n"
        "    def do_POST(self):\n"
        "        if self.path.split('?')[0] != '/api/items':\n            return self._json(404, {'error': 'not found'})\n"
        "        b = self._body(); title = str(b.get('title') or '').strip()\n"
        "        if not title:\n            return self._json(400, {'error': 'title required'})\n"
        "        with _conn() as c:\n            cur = c.execute('INSERT INTO items(title) VALUES(?)', (title,))\n"
        "            iid = cur.lastrowid\n"
        "        return self._json(201, {'id': iid, 'title': title, 'done': 0})\n\n"
        "    def do_PATCH(self):\n"
        "        parts = self.path.split('?')[0].split('/')\n"
        "        if len(parts) != 4 or parts[2] != 'items':\n            return self._json(404, {'error': 'not found'})\n"
        "        try:\n            iid = int(parts[3])\n        except Exception:\n            return self._json(400, {'error': 'bad id'})\n"
        "        done = 1 if self._body().get('done') else 0\n"
        "        with _conn() as c:\n            c.execute('UPDATE items SET done=? WHERE id=?', (done, iid))\n"
        "        return self._json(200, {'id': iid, 'done': done})\n\n"
        "    def do_DELETE(self):\n"
        "        parts = self.path.split('?')[0].split('/')\n"
        "        if len(parts) != 4 or parts[2] != 'items':\n            return self._json(404, {'error': 'not found'})\n"
        "        try:\n            iid = int(parts[3])\n        except Exception:\n            return self._json(400, {'error': 'bad id'})\n"
        "        with _conn() as c:\n            c.execute('DELETE FROM items WHERE id=?', (iid,))\n"
        "        return self._json(200, {'deleted': iid})\n\n"
        "    def log_message(self, *a):\n        pass\n\n"
        "def make_server(host='127.0.0.1', port=0, db_path='app.db', static_dir='dist'):\n"
        "    global DB_PATH, STATIC_DIR\n    DB_PATH = db_path; STATIC_DIR = static_dir\n"
        "    init_db()\n    return ThreadingHTTPServer((host, int(port)), Handler)\n\n"
        "if __name__ == '__main__':\n"
        "    ap = argparse.ArgumentParser()\n    ap.add_argument('--port', type=int, default=8000)\n"
        "    ap.add_argument('--db', default='app.db')\n    ap.add_argument('--static', default='dist')\n"
        "    a = ap.parse_args()\n"
        "    srv = make_server(port=a.port, db_path=a.db, static_dir=a.static)\n"
        "    print('serving on', srv.server_address, flush=True)\n    srv.serve_forever()\n", encoding="utf-8")
    (proj / "tests" / "test_api.py").write_text(
        "import json\nimport threading\nimport urllib.request\nimport server\n\n"
        "def test_api_crud(tmp_path, monkeypatch):\n"
        "    monkeypatch.chdir(tmp_path)\n"
        "    srv = server.make_server(port=0, db_path=str(tmp_path/'t.db'), static_dir=str(tmp_path))\n"
        "    threading.Thread(target=srv.serve_forever, daemon=True).start()\n"
        "    base = 'http://127.0.0.1:%d' % srv.server_address[1]\n"
        "    try:\n"
        "        def req(path, method='GET', body=None):\n"
        "            data = json.dumps(body or {}).encode() if body is not None else None\n"
        "            q = urllib.request.Request(base+path, data=data, method=method, headers={'Content-Type':'application/json'})\n"
        "            with urllib.request.urlopen(q, timeout=5) as r:\n                return r.status, json.loads(r.read().decode())\n"
        "        st, d = req('/api/items', 'POST', {'title': 'first'})\n"
        "        assert st == 201 and d['title'] == 'first'\n"
        "        st, d = req('/api/items'); assert st == 200 and len(d['items']) == 1\n"
        "        iid = d['items'][0]['id']\n"
        "        st, _ = req('/api/items/%d' % iid, 'PATCH', {'done': True}); assert st == 200\n"
        "        st, _ = req('/api/items/%d' % iid, 'DELETE'); assert st == 200\n"
        "        st, d = req('/api/items'); assert d['items'] == []\n"
        "    finally:\n        srv.shutdown(); srv.server_close()\n", encoding="utf-8")
    (proj / "requirements.txt").write_text("# stdlib only\n", encoding="utf-8")
    _delivery_backend_harden(proj)

def _fullstack_e2e_task(proj):
    import json
    import subprocess
    import sys
    import time
    import urllib.request
    from pathlib import Path
    rel = str(proj.relative_to(_root()))
    port = _port_free()
    db = proj / "e2e.db"
    log = _root() / "dgtf_memory" / ("fullstack_e2e_%s.log" % proj.name)
    proc = None
    drv = None
    checks = []
    shot = ""
    try:
        fh = open(log, "a", encoding="utf-8", errors="replace")
        proc = subprocess.Popen(
            [sys.executable, "server.py", "--port", str(port), "--db", str(db)],
            cwd=str(proj), stdout=fh, stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        base = "http://127.0.0.1:%d" % port
        ok = False
        for _ in range(40):
            try:
                op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                with op.open(base + "/api/items", timeout=1) as r:
                    ok = r.status == 200
                    break
            except Exception:
                time.sleep(0.25)
        checks.append({"name": "backend_up", "ok": ok, "detail": base})
        if ok:
            try:
                with op.open(base + "/health", timeout=3) as _hr:
                    _hd = json.loads(_hr.read().decode("utf-8"))
                    checks.append({"name": "backend_health",
                                   "ok": _hr.status == 200 and _hd.get("status") == "ok",
                                   "detail": _hd})
                    checks.append({"name": "security_headers",
                                   "ok": bool(_hr.headers.get("X-Content-Type-Options"))
                                   and bool(_hr.headers.get("Content-Security-Policy")),
                                   "detail": dict(_hr.headers)})
            except Exception as _hex:
                checks.append({"name": "backend_health", "ok": False,
                               "detail": str(_hex)[:160]})
        if not ok:
            return {"ok": False, "backend": "local_delivery",
                    "error": "backend_not_ready", "log": str(log)}
        from selenium import webdriver
        from selenium.webdriver.edge.options import Options
        o = Options()
        o.add_argument("--headless=new")
        o.add_argument("--disable-gpu")
        o.add_argument("--no-sandbox")
        o.add_argument("--window-size=1280,900")
        try:
            o.set_capability("goog:loggingPrefs", {"browser": "ALL"})
        except Exception:
            pass
        drv = webdriver.Edge(options=o)
        t0 = time.time()
        drv.get(base + "/")
        load_ms = round((time.time() - t0) * 1000)
        checks.append({"name": "load_budget", "ok": load_ms < 5000,
                       "detail": load_ms})
        time.sleep(0.8)
        checks.append({"name": "title", "ok": bool(str(drv.title or "").strip()),
                       "detail": str(drv.title or "")[:120]})
        body = str(drv.execute_script(
            "return document.body ? document.body.innerText : ''"))
        checks.append({"name": "body", "ok": len(body.strip()) > 0,
                       "detail": body[:200]})
        try:
            logs = drv.get_log("browser") or []
        except Exception:
            logs = []
        severe = [x for x in logs if str(x.get("level")) == "SEVERE"
                  and "favicon.ico" not in str(x.get("message") or "")]
        checks.append({"name": "console_no_severe", "ok": not severe,
                       "detail": str(severe[:3])[:300]})
        try:
            ev = _root() / "docs" / "reports"
            ev.mkdir(parents=True, exist_ok=True)
            sp = ev / ("fullstack_e2e_%s_%s.png" % (
                proj.name[:30], time.strftime("%Y%m%d_%H%M%S")))
            drv.save_screenshot(str(sp))
            shot = str(sp.relative_to(_root()))
        except Exception:
            pass
    except Exception as exc:
        checks.append({"name": "browser", "ok": False,
                       "detail": "%s: %s" % (type(exc).__name__, str(exc)[:160])})
    finally:
        try:
            if drv is not None:
                drv.quit()
        except Exception:
            pass
        try:
            if proc is not None:
                proc.terminate()
                proc.wait(timeout=5)
        except Exception:
            pass
        try:
            if db.is_file():
                db.unlink()
        except Exception:
            pass
    ok = all(c.get("ok") for c in checks)
    lines = ["全栈 E2E " + rel + "：" + ("PASS" if ok else "FAIL")]
    for c in checks:
        lines.append("  " + ("PASS" if c.get("ok") else "FAIL") + " " +
                     str(c.get("name")) + " " + str(c.get("detail") or ""))
    if shot:
        lines.append("截图：" + shot)
    return {"ok": ok, "backend": "local_delivery", "detail": "fullstack_e2e",
            "checks": checks, "screenshot": shot,
            "load_ms": load_ms if "load_ms" in locals() else None,
            "answer": "\n".join(lines)[:3000]}

def _delivery_backend_harden(proj):
    p = proj / "server.py"
    if not p.is_file():
        return
    s = p.read_text(encoding="utf-8")
    if "/health" in s:
        return
    s = s.replace("import sqlite3\n", "import sqlite3\nimport time\n", 1)
    s = s.replace(
        "DB_PATH = 'app.db'\nSTATIC_DIR = 'dist'\n",
        "DB_PATH = 'app.db'\nSTATIC_DIR = 'dist'\n"
        "VERSION = '1.0.0'\nSTART_TS = time.time()\n"
        "METRICS = {'requests': 0, 'errors': 0}\n", 1)
    old_json = (
        "    def _json(self, code, obj):\n"
        "        raw = json.dumps(obj, ensure_ascii=False).encode('utf-8')\n"
        "        self.send_response(code)\n"
        "        self.send_header('Content-Type', 'application/json; charset=utf-8')\n"
        "        self.send_header('Content-Length', str(len(raw)))\n"
        "        self.end_headers()\n"
        "        self.wfile.write(raw)\n")
    new_json = (
        "    def _json(self, code, obj):\n"
        "        METRICS['requests'] += 1\n"
        "        if code >= 400:\n"
        "            METRICS['errors'] += 1\n"
        "        raw = json.dumps(obj, ensure_ascii=False).encode('utf-8')\n"
        "        self.send_response(code)\n"
        "        self.send_header('Content-Type', 'application/json; charset=utf-8')\n"
        "        self.send_header('Content-Length', str(len(raw)))\n"
        "        self.send_header('X-Content-Type-Options', 'nosniff')\n"
        "        self.send_header('X-Frame-Options', 'DENY')\n"
        "        self.send_header('Referrer-Policy', 'no-referrer')\n"
        "        self.send_header('Content-Security-Policy', "
        "\"default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'\")\n"
        "        self.end_headers()\n"
        "        self.wfile.write(raw)\n")
    s = s.replace(old_json, new_json, 1)
    old_get = "    def do_GET(self):\n        if self.path.split('?')[0] == '/api/items':\n"
    new_get = (
        "    def do_GET(self):\n"
        "        _p = self.path.split('?')[0]\n"
        "        if _p == '/health':\n"
        "            return self._json(200, {'ok': True, 'status': 'ok',\n"
        "                                 'version': VERSION,\n"
        "                                 'uptime_s': round(time.time() - START_TS, 1)})\n"
        "        if _p == '/metrics':\n"
        "            return self._json(200, dict(METRICS,\n"
        "                                 uptime_s=round(time.time() - START_TS, 1)))\n"
        "        if self.path.split('?')[0] == '/api/items':\n")
    s = s.replace(old_get, new_get, 1)
    s = s.replace(
        "    def log_message(self, *a):\n        pass\n",
        "    def log_message(self, fmt, *args):\n"
        "        print(json.dumps({'ts': time.strftime('%Y-%m-%dT%H:%M:%S'),\n"
        "                          'msg': fmt % args if args else fmt},\n"
        "                         ensure_ascii=False), flush=True)\n", 1)
    p.write_text(s, encoding="utf-8")
    obs = proj / "tests" / "test_observability.py"
    if not obs.is_file():
        obs.write_text(
            "import json\nimport threading\nimport urllib.request\n"
            "import server\n\n"
            "def test_health_metrics_and_security_headers(tmp_path, monkeypatch):\n"
            "    monkeypatch.chdir(tmp_path)\n"
            "    srv = server.make_server(port=0, db_path=str(tmp_path/'o.db'),\n"
            "                             static_dir=str(tmp_path))\n"
            "    threading.Thread(target=srv.serve_forever, daemon=True).start()\n"
            "    base = 'http://127.0.0.1:%d' % srv.server_address[1]\n"
            "    try:\n"
            "        with urllib.request.urlopen(base+'/health', timeout=5) as r:\n"
            "            d = json.loads(r.read().decode())\n"
            "            assert d['status'] == 'ok' and r.status == 200\n"
            "            assert r.headers.get('X-Content-Type-Options') == 'nosniff'\n"
            "            assert r.headers.get('X-Frame-Options') == 'DENY'\n"
            "            assert r.headers.get('Content-Security-Policy')\n"
            "        with urllib.request.urlopen(base+'/metrics', timeout=5) as r:\n"
            "            m = json.loads(r.read().decode())\n"
            "            assert 'requests' in m and m['requests'] >= 1\n"
            "    finally:\n        srv.shutdown(); srv.server_close()\n",
            encoding="utf-8")

def _standing_approvals(proj=None):
    import json
    from pathlib import Path
    defaults = {"schema": "dgtf.standing_approvals.v1",
                "local_deploy": False, "delivery_package": True,
                "external_publish": False}
    paths = []
    if proj is not None:
        paths.append(Path(proj) / "docs" / "STANDING_APPROVALS.json")
    paths.append(_root() / "dgtf_memory" / "standing_approvals.json")
    for p in paths:
        try:
            if p.is_file():
                d = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(d, dict):
                    defaults.update(d)
                    break
        except Exception:
            pass
    return defaults

def _task_waves(tasks):
    """Topological waves for task dicts; supports depends_on/deps/blocked_by/after."""
    import re
    items = []
    for t in tasks or []:
        if not isinstance(t, dict):
            continue
        tid = str(t.get("id") or "").strip()
        if not tid:
            continue
        items.append((tid, t))
    ids = {tid for tid, _ in items}
    deps = {}
    for tid, t in items:
        raw = t.get("depends_on") or t.get("deps") or t.get("blocked_by") or t.get("after") or []
        if isinstance(raw, str):
            raw = re.split(r"[,;\s]+", raw)
        deps[tid] = [str(x) for x in (raw or []) if str(x) in ids and str(x) != tid]
    done = set()
    waves = []
    remaining = [tid for tid, _ in items]
    while remaining:
        wave = [tid for tid in remaining if all(d in done for d in deps.get(tid, []))]
        if not wave:
            wave = list(remaining)
        waves.append([dict(next(t for k, t in items if k == tid)) for tid in wave])
        done.update(wave)
        remaining = [tid for tid in remaining if tid not in done]
    return waves

def _backend_perf_check(proj):
    import json
    import subprocess
    import sys
    import time
    import urllib.request
    port = _port_free()
    db = proj / "perf.db"
    log = _root() / "dgtf_memory" / ("backend_perf_%s.log" % proj.name)
    proc = None
    try:
        fh = open(log, "a", encoding="utf-8", errors="replace")
        proc = subprocess.Popen(
            [sys.executable, "server.py", "--port", str(port), "--db", str(db)],
            cwd=str(proj), stdout=fh, stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        base = "http://127.0.0.1:%d" % port
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        up = False
        for _ in range(40):
            try:
                with op.open(base + "/health", timeout=1) as r:
                    up = r.status == 200
                    break
            except Exception:
                time.sleep(0.2)
        if not up:
            return {"name": "backend_perf", "ok": False, "detail": "not_ready"}
        vals = []
        for _ in range(10):
            t0 = time.time()
            with op.open(base + "/api/items", timeout=3) as r:
                r.read()
            vals.append((time.time() - t0) * 1000)
        avg = sum(vals) / len(vals)
        mx = max(vals)
        return {"name": "backend_perf", "ok": avg < 200 and mx < 800,
                "detail": {"avg_ms": round(avg, 1), "max_ms": round(mx, 1),
                           "n": len(vals)}}
    except Exception as exc:
        return {"name": "backend_perf", "ok": False,
                "detail": "%s: %s" % (type(exc).__name__, str(exc)[:160])}
    finally:
        try:
            if proc is not None:
                proc.terminate(); proc.wait(timeout=5)
        except Exception:
            pass
        try:
            if db.is_file():
                db.unlink()
        except Exception:
            pass


def _backend_security_check(proj):
    p = proj / "server.py"
    try:
        s = p.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return {"name": "backend_security", "ok": False, "detail": "server_missing"}
    bad = []
    for pat in ("eval(", "exec(", "os.system(", "subprocess.", "shell=True",
                "pickle.loads", "yaml.load(", "DEBUG = True"):
        if pat in s:
            bad.append(pat)
    return {"name": "backend_security", "ok": not bad, "detail": bad}

def _delivery_cloud_files(proj, backend=False):
    name = str(proj.name)
    if backend:
        docker = (
            "FROM python:3.12-slim\n"
            "WORKDIR /app\n"
            "COPY server.py requirements.txt ./\n"
            "COPY dist ./dist\n"
            "ENV PORT=8000\nEXPOSE 8000\n"
            "CMD python server.py --port 8000 --db /data/app.db --static dist\n")
        port = 8000
    else:
        docker = (
            "FROM nginx:alpine\n"
            "COPY dist /usr/share/nginx/html\n"
            "EXPOSE 80\n")
        port = 80
    (proj / "Dockerfile").write_text(docker, encoding="utf-8")
    (proj / ".dockerignore").write_text(
        "node_modules\ntests\ndocs\nprojects\ndeliveries\ntmp\n"
        "*.db\ne2e.db\n.git\n", encoding="utf-8")
    (proj / "render.yaml").write_text(
        "services:\n  - type: web\n    name: " + name + "\n"
        "    env: docker\n    dockerfilePath: ./Dockerfile\n"
        + ("    disk:\n      name: data\n      mountPath: /data\n"
           "      sizeGB: 1\n" if backend else "")
        + ("    healthCheckPath: /health\n" if backend else ""),
        encoding="utf-8")
    fly = ("app = " + name[:20] + "\n"
           "[build]\n  dockerfile = Dockerfile\n"
           "[http_service]\n  internal_port = %d\n  force_https = true\n"
           "  auto_stop_machines = true\n  auto_start_machines = true\n" % port)
    if backend:
        fly += ("[[mounts]]\n  source = data\n  destination = /data\n"
                "[[http_service.checks]]\n  interval = 30s\n"
                "  timeout = 5s\n  grace_period = 10s\n"
                "  method = GET\n  path = /health\n")
    (proj / "fly.toml").write_text(fly, encoding="utf-8")
    (proj / "docs" / "DEPLOY_CLOUD.md").write_text(
        "# 云部署手册（" + name + "）\n\n"
        "## 本地容器\n\n"
        "docker build -t " + name + " .\n"
        "docker run --rm -p " + str(port) + ":" + str(port) +
        (" -v " + name + "_data:/data" if backend else "") + " " + name +
        "\n\n"
        "## Render\n\n- 连接仓库或上传目录；\n- 使用 render.yaml；\n"
        + ("- 持久磁盘挂载 /data；\n" if backend else "")
        + "- 配置环境变量后部署。\n\n"
        "## Fly.io\n\nfly launch --copy-config --no-deploy\nfly deploy\n\n"
        "## 显式门\n\n- 云部署属于不可逆外部动作；\n"
        "- 必须提供 provider/url/token 并通过部署批准门；\n"
        "- 回滚：切换到上一镜像/上一版本。\n", encoding="utf-8")
    return {"dockerfile": True, "render": True, "fly": True,
            "port": port, "backend": bool(backend)}

def _local_deploy_verify(dst):
    import http.server
    import subprocess
    import sys
    import threading
    import time
    import urllib.request
    checks = []
    proc = None
    try:
        if (dst / "server.py").is_file():
            port = _port_free()
            fh = open(dst / "runtime.log", "a", encoding="utf-8", errors="replace")
            proc = subprocess.Popen(
                [sys.executable, "server.py", "--port", str(port),
                 "--db", str(dst / "runtime.db"), "--static", "dist"],
                cwd=str(dst), stdout=fh, stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            base = "http://127.0.0.1:%d" % port
            up = False
            for _ in range(40):
                try:
                    with op.open(base + "/health", timeout=1) as r:
                        up = r.status == 200
                        break
                except Exception:
                    time.sleep(0.2)
            checks.append({"name": "local_health", "ok": up, "detail": base})
            if up:
                with op.open(base + "/api/items", timeout=3) as r:
                    d = r.read().decode("utf-8", "replace")
                checks.append({"name": "local_api", "ok": r.status == 200,
                               "detail": d[:200]})
        elif (dst / "index.html").is_file():
            class H(http.server.SimpleHTTPRequestHandler):
                def __init__(self, *a, **kw):
                    super().__init__(*a, directory=str(dst), **kw)
                def log_message(self, *a):
                    pass
            httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
            threading.Thread(target=httpd.serve_forever, daemon=True).start()
            try:
                port = httpd.server_address[1]
                op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                with op.open("http://127.0.0.1:%d/index.html" % port, timeout=5) as r:
                    body = r.read(2048)
                checks.append({"name": "local_index", "ok": r.status == 200
                               and b"<html" in body.lower()})
            finally:
                httpd.shutdown()
        else:
            checks.append({"name": "local_artifact", "ok": False,
                           "detail": "no index.html/server.py"})
    except Exception as exc:
        checks.append({"name": "local_runtime", "ok": False,
                       "detail": "%s: %s" % (type(exc).__name__, str(exc)[:160])})
    finally:
        try:
            if proc is not None:
                proc.terminate(); proc.wait(timeout=5)
        except Exception:
            pass
    return {"ok": all(c.get("ok") for c in checks), "checks": checks}

def _task_scope_paths(task):
    raw = task.get("files") or task.get("scope") or task.get("target") or []
    if isinstance(raw, str):
        raw = [raw]
    paths = []
    for x in raw:
        p = str(x or "").strip().replace("\\", "/")
        if p:
            paths.append(p)
    if not paths:
        paths = _infer_task_scope(task)
    return paths


def _infer_task_scope(task):
    import re
    title = str((task or {}).get("title") or "")
    low = title.lower()
    tid = str((task or {}).get("id") or "")
    if any(k in low for k in ("后端", "server", "fastapi", "flask")):
        return ["server.py"]
    if any(k in low for k in ("api", "接口")):
        return ["server.py"]
    if any(k in low for k in ("sqlite", "数据库", "存储", "数据层")):
        return ["server.py"]
    if any(k in low for k in ("测试", "test")):
        return ["src/App.test.tsx"]
    if any(k in low for k in ("样式", "css")):
        return ["src/index.css"]
    if any(k in low for k in ("readme", "文档", "手册", "运行说明")):
        return ["README.md"]
    if any(k in low for k in ("部署", "docker", "发布")):
        return ["Dockerfile", "docs/DEPLOY_CLOUD.md"]
    m = re.search(r"(?:组件|component)[：:\s]+([A-Za-z][A-Za-z0-9_-]*)", title, re.I)
    if m:
        return ["src/components/" + m.group(1) + ".tsx"]
    if any(k in low for k in ("组件", "component")):
        return ["src/components/" + (tid or "Task") + ".tsx"]
    return ["src/App.tsx"]


def _scope_disjoint(a, b):
    for x in a:
        for y in b:
            xp = x.rstrip("/")
            yp = y.rstrip("/")
            if xp == yp or xp.startswith(yp + "/") or yp.startswith(xp + "/"):
                return False
    return True


def _task_conflict_groups(tasks):
    groups = []
    for tk in tasks:
        sc = _task_scope_paths(tk)
        for g in groups:
            if all(_scope_disjoint(sc, _task_scope_paths(other))
                   for other in g):
                g.append(tk)
                break
        else:
            groups.append([tk])
    return groups

def _tech_search_github(query, per_page=5, timeout=20):
    import hashlib
    import json
    import os
    import time
    import urllib.parse
    import urllib.request
    from pathlib import Path
    q = str(query or "").strip()[:200]
    if not q:
        return {"ok": False, "error": "empty_query", "items": []}
    cache_dir = _root() / "dgtf_memory" / "tech_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256((q + "|" + str(per_page)).encode("utf-8")).hexdigest()[:20]
    cp = cache_dir / (key + ".json")
    try:
        if cp.is_file() and time.time() - cp.stat().st_mtime < 3600:
            d = json.loads(cp.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                d["cached"] = True
                return d
    except Exception:
        pass
    url = ("https://api.github.com/search/repositories?q=" +
           urllib.parse.quote(q) + "&sort=stars&order=desc&per_page=" +
           str(max(1, min(int(per_page), 10))))
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": "dgtf-sa-tech-radar",
            "Accept": "application/vnd.github+json"})
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with op.open(req, timeout=timeout) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))
        items = []
        for x in d.get("items") or []:
            lic = (x.get("license") or {}).get("spdx_id") or "NOASSERTION"
            items.append({
                "repo": str(x.get("full_name") or ""),
                "stars": int(x.get("stargazers_count") or 0),
                "license": lic,
                "pushed_at": str(x.get("pushed_at") or "")[:10],
                "url": str(x.get("html_url") or ""),
                "description": str(x.get("description") or "")[:220],
                "archived": bool(x.get("archived")),
            })
        out = {"ok": True, "query": q, "total": int(d.get("total_count") or 0),
               "items": items, "cached": False}
        try:
            cp.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                          encoding="utf-8")
        except Exception:
            pass
        return out
    except Exception as exc:
        return {"ok": False, "query": q, "items": [],
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}


def _tech_radar_queries(docs, stack):
    import re
    text = (str(stack or "") + "\n" + str((docs or {}).get("spec", ""))).lower()
    qs = []
    if "react" in text or "vite" in text or "前端" in text or "web" in text:
        qs.append("react vite typescript")
    if "python" in text or "api" in text or "后端" in text:
        qs.append("python sqlite api server")
    if "test" in text or "测试" in text:
        qs.append("vitest testing library e2e")
    if not qs:
        qs.append("fullstack template sqlite react")
    return qs[:3]


def _tech_radar_scan(proj, docs, stack=""):
    import json
    if (__import__("os").environ.get("DGTF_TECH_RADAR") or "1") == "0":
        return {"ok": True, "skipped": True, "queries": [], "items": []}
    queries = _tech_radar_queries(docs, stack)
    all_items = []
    results = []
    for q in queries:
        r = _tech_search_github(q, per_page=4)
        results.append(r)
        if r.get("ok"):
            all_items.extend(r.get("items") or [])
    seen = set()
    items = []
    for x in sorted(all_items, key=lambda y: y.get("stars") or 0, reverse=True):
        if x.get("repo") in seen:
            continue
        seen.add(x.get("repo"))
        items.append(x)
    permissive = {"MIT", "APACHE-2.0", "BSD-3-CLAUSE", "BSD-2-CLAUSE",
                  "ISC", "MPL-2.0", "0BSD"}
    for x in items:
        lic = str(x.get("license") or "NOASSERTION").upper()
        x["license_risk"] = "ok" if lic in permissive else "review"
    radar = {"schema": "dgtf.tech_radar.v1",
             "product": proj.name, "queries": queries,
             "ok": any(r.get("ok") for r in results),
             "items": items[:12]}
    try:
        ev = proj / "docs"
        ev.mkdir(parents=True, exist_ok=True)
        (ev / "TECH_RADAR.json").write_text(
            json.dumps(radar, ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8")
        lines = ["# 技术雷达（" + proj.name + "）", "",
                 "> 自动检索 GitHub；不自动安装依赖，采用需人类确认。", ""]
        for x in items[:10]:
            lines.append("- **%s** ★%s · %s · %s · %s" % (
                x.get("repo"), x.get("stars"), x.get("license"),
                x.get("pushed_at"), x.get("license_risk")))
            if x.get("description"):
                lines.append("  - " + str(x.get("description")))
        if not items:
            lines.append("- 未检索到结果（网络/限流）；不影响交付，记录为不可用。")
        (ev / "TECH_RADAR.md").write_text("\n".join(lines) + "\n",
                                          encoding="utf-8")
    except Exception:
        pass
    return radar


def _tech_research_task(text):
    import json
    import re
    t = str(text or "").strip()
    if not re.search(r"技术调研|前沿技术|开源技术|github\s*检索|tech\s*radar", t, re.I):
        return None
    m = re.search(r"(?:技术调研|前沿技术|开源技术|github\s*检索)[：:\s]+(.+)", t, re.I)
    topic = (m.group(1).strip() if m else t).strip()[:160]
    if not topic or topic == t:
        topic = "react vite typescript python api"
    r = _tech_search_github(topic, per_page=8)
    items = r.get("items") or []
    lines = ["技术调研：" + topic + ("（缓存）" if r.get("cached") else "")]
    if not r.get("ok"):
        lines.append("检索失败：" + str(r.get("error") or "unknown"))
    else:
        for x in items:
            lines.append("  %s ★%s %s 更新 %s 许可证 %s" % (
                x.get("repo"), x.get("stars"), x.get("url"),
                x.get("pushed_at"), x.get("license")))
        lines.append("建议：先评估许可证/维护活跃度，再小范围 PoC；不自动安装。")
    ev = _root() / "docs" / "reports"
    ev.mkdir(parents=True, exist_ok=True)
    fp = ev / ("tech_research_" + re.sub(r"[^A-Za-z0-9_-]+", "_", topic)[:40] + ".json")
    fp.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    return {"ok": bool(r.get("ok")), "backend": "local_tech",
            "detail": "github_tech_research", "items": items,
            "evidence": str(fp.relative_to(_root())),
            "answer": "\n".join(lines)[:4000]}

def _product_iterate_task(text):
    import json
    import re
    import secrets
    import time
    t = str(text or "").strip()
    if not re.search(r"(?:产品)?迭代|升级产品|修改产品|新增需求", t):
        return None
    proj = _product_dir_from_text(t)
    if proj is None:
        return {"ok": False, "backend": "local_product",
                "error": "product_not_found"}
    if not (proj / "docs" / "BASELINE_APPROVED.json").is_file():
        return {"ok": False, "backend": "local_product",
                "error": "baseline_not_approved"}
    m = re.search(r"[：:]\s*(.+)$", t)
    feedback = (m.group(1).strip() if m else "")[:800]
    if not feedback:
        return {"ok": False, "backend": "local_product",
                "error": "iteration_feedback_missing"}
    now = time.strftime("%Y-%m-%dT%H:%M:%S")
    gate = secrets.token_hex(8)
    itdir = proj / "docs" / "iterations"
    itdir.mkdir(parents=True, exist_ok=True)
    tf = proj / "docs" / "TASKS.json"
    try:
        td = json.loads(tf.read_text(encoding="utf-8"))
    except Exception:
        return {"ok": False, "backend": "local_product",
                "error": "tasks_missing"}
    (itdir / (gate + ".TASKS.before.json")).write_text(
        json.dumps(td, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    old = td.get("tasks") or []
    seq = 1
    new_tasks = [
        {"id": "I%d" % seq, "title": "实现迭代变更：" + feedback,
         "type": "manual", "target": "src/App.tsx",
         "acceptance": ["A5"], "status": "pending", "evidence": "",
         "iteration": gate},
        {"id": "I%d" % (seq + 1), "title": "补充迭代变更测试：" + feedback,
         "type": "manual", "target": "src/App.test.tsx",
         "acceptance": ["A5"], "status": "pending", "evidence": "",
         "iteration": gate},
    ]
    td["tasks"] = old + new_tasks
    td["baseline_status"] = "iteration_draft"
    td["iteration_gate"] = gate
    td["updated_at"] = now
    tf.write_text(json.dumps(td, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    try:
        spec = proj / "docs" / "PRODUCT_SPEC.md"
        spec.write_text(
            spec.read_text(encoding="utf-8", errors="replace") +
            "\n\n## 迭代 " + gate + "\n- " + feedback + "\n",
            encoding="utf-8")
    except Exception:
        pass
    (itdir / (gate + ".md")).write_text(
        "# 产品迭代 " + gate + "\n\n- 产品：" + proj.name +
        "\n- 反馈：" + feedback + "\n- 新任务：" +
        ", ".join(x["id"] for x in new_tasks) + "\n"
        "- 状态：SA 已自动接管（auto_approved）\n", encoding="utf-8")
    gdir = _root() / "dgtf_memory" / "product_gates"
    gdir.mkdir(parents=True, exist_ok=True)
    _gate_doc = {
        "schema": "dgtf.product.iteration_gate.v1", "gate_id": gate,
        "kind": "product_iteration", "product": proj.name,
        "status": "approved_sa_autonomous", "created_at": now,
        "approved_at": now,
        "approved_by": "sa_autonomous_iteration",
        "auto_approved": True,
        "feedback": feedback, "tasks": [x["id"] for x in new_tasks],
        "artifact": str(proj.relative_to(_root())),
        "irreversible": False,
    }
    (gdir / (gate + ".json")).write_text(
        json.dumps(_gate_doc, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8")
    try:
        (proj / "docs" / "ITERATION_APPROVED.json").write_text(
            json.dumps({"gate_id": gate, "product": proj.name,
                        "approved_at": now,
                        "approved_by": "sa_autonomous_iteration",
                        "auto_approved": True,
                        "schema": "dgtf.product.iteration_approved.v1"},
                       ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8")
        td["baseline_status"] = "iteration_approved"
        td["iteration_gate"] = gate
        td["iteration_approved_at"] = now
        tf.write_text(json.dumps(td, ensure_ascii=False, indent=1) + "\n",
                      encoding="utf-8")
    except Exception:
        pass
    return {"ok": True, "backend": "local_product", "detail": "product_iteration",
            "path": str(proj.relative_to(_root())), "gate_id": gate,
            "auto_approved": True,
            "tasks": [x["id"] for x in new_tasks],
            "answer": ("已生成产品迭代并自动接管迭代门：" + feedback +
                       "\n新任务：" + ", ".join(x["id"] for x in new_tasks) +
                       "\n迭代门：" + gate +
                       "（SA 自动批准，approved_by=sa_autonomous_iteration）" +
                       "\n下一步：自主交付 " + str(proj.relative_to(_root())))}


def _product_iteration_confirm_task(text):
    import json
    import re
    import time
    t = str(text or "").strip()
    if not re.search(r"确认迭代|批准迭代|确认修复|批准修复", t):
        return None
    mg = re.search(r"\b([0-9a-f]{16})\b", t)
    if not mg:
        return None
    gate = mg.group(1)
    gp = _root() / "dgtf_memory" / "product_gates" / (gate + ".json")
    if not gp.is_file():
        return None
    g = json.loads(gp.read_text(encoding="utf-8"))
    if g.get("kind") != "product_iteration":
        return None
    if g.get("status") != "pending_human_confirmation":
        return {"ok": False, "backend": "local_product",
                "error": "iteration_status:" + str(g.get("status"))}
    g["status"] = "approved"
    g["confirmed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    g["confirmed_by"] = "human_gate"
    gp.write_text(json.dumps(g, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    proj = _safe_path(str(g.get("artifact") or ""))
    if proj and proj.is_dir():
        (proj / "docs" / "ITERATION_APPROVED.json").write_text(
            json.dumps({"gate_id": gate, "product": g.get("product"),
                        "approved_at": g["confirmed_at"],
                        "schema": "dgtf.product.iteration_approved.v1"},
                       ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        tf = proj / "docs" / "TASKS.json"
        try:
            td = json.loads(tf.read_text(encoding="utf-8"))
            td["baseline_status"] = "iteration_approved"
            td["iteration_gate"] = gate
            td["updated_at"] = g["confirmed_at"]
            tf.write_text(json.dumps(td, ensure_ascii=False, indent=1) + "\n",
                          encoding="utf-8")
        except Exception:
            pass
    return {"ok": True, "backend": "local_product",
            "detail": "iteration_confirmed", "gate_id": gate,
            "answer": "产品迭代 " + gate + " 已由人类确认；可以自主交付。"}

def _ecosystem_task(text):
    import json
    import re
    t = str(text or "").strip()
    if not re.search(r"生态体检|生态图|生态闭环|ecosystem", t, re.I):
        return None
    from dgtf_engine.sa.ecosystem import build_graph
    g = build_graph()
    b = g.get("balance") or {}
    auto = None
    if str(b.get("status")) != "balanced" or not b.get("critical_ok"):
        auto = _ecosystem_repair_task("生态修复（自动安全动作）")
        try:
            g = build_graph()
            b = g.get("balance") or {}
        except Exception:
            pass
    nodes = g.get("nodes") or []
    off = [n for n in nodes if n.get("status") == "off"]
    deg = [n for n in nodes if n.get("status") == "degraded"]
    lines = ["生态体检：" + str(b.get("status")) + " " +
             str(b.get("score")) + "/100",
             "节点 %s/%s ok，critical_ok=%s，pending=%s" % (
                 b.get("nodes_ok"), b.get("nodes_total"),
                 b.get("critical_ok"), b.get("pending")),
             "guard_ok=%s anomalies=%s" % (
                 b.get("guard_ok"), b.get("anomalies"))]
    if off:
        lines.append("离线：" + ", ".join(n["id"] for n in off))
    if deg:
        lines.append("降级：" + ", ".join(n["id"] for n in deg))
    if auto:
        lines.append("自动安全修复：" + str(len(auto.get("executed") or [])) +
                     " 项，详见 " + str(auto.get("evidence") or ""))
    lines.append("证据：docs/ECOSYSTEM_GRAPH.json / .md")
    return {"ok": bool(b.get("critical_ok") and b.get("pending") in (0, None)),
            "backend": "local_ecosystem", "detail": "ecosystem_check",
            "balance": b, "nodes": nodes, "auto_repair": auto,
            "evidence": "docs/ECOSYSTEM_GRAPH.json",
            "answer": "\n".join(lines)[:4000]}

def _research_llm(question, items, official=None, history="", web=""):
    import json
    from dgtf_engine.sa.llm import OpenAICompatibleClient
    ev = "\n".join(
        "- %s ★%s %s 许可证 %s 更新 %s：%s" % (
            x.get("repo"), x.get("stars"), x.get("url"), x.get("license"),
            x.get("pushed_at"), x.get("description"))
        for x in items[:8])
    prompt = (
        "你是研究型技术顾问。先基于给出的 GitHub 候选和你的知识回答。\n"
        "要求：\n"
        "1) 区分事实与推断；2) 引用候选 URL；3) 给出选型/风险/下一步；\n"
        "4) 不自动安装依赖；5) 中文简洁回答。\n\n"
        "问题：" + str(question)[:1200] + "\n\n候选：\n" + ev +
        ("\n官方文档：\n" + "\n".join(
            "- %s %s" % (x["name"], x["url"]) for x in (official or []))
         if official else "") +
        ("\n历史研究笔记（可复用/避免重复）：\n" + str(history)[:1200] +
         "\n" if history else "") +
        ("\n网页检索证据：\n" + str(web)[:4000] +
         "\n" if web else ""))
    llm = OpenAICompatibleClient(
        base_url="https://api.deepseek.com/v1", model="deepseek-flash",
        api_key_env="Super_Agent_API_KEY", timeout=90)
    r = llm.chat([{"role": "user", "content": prompt}],
                 temperature=0.2, max_tokens=1400,
                 thinking="disabled", reasoning_effort="low")
    return str(getattr(r, "content", "") or "").strip()


def _research_query(question):
    import re
    q = str(question or "")
    toks = re.findall(r"[A-Za-z][A-Za-z0-9.+#_-]{1,30}", q)
    stop = {"what", "the", "best", "practices", "practice", "how", "why",
            "is", "are", "in", "for", "and", "or", "with", "to",
            "2025", "2026", "2027", "github", "open", "source"}
    toks = [x for x in toks if x.lower() not in stop]
    if toks:
        return " ".join(toks[:5])
    q = re.sub(r"(研究回答|先检索再回答|检索后回答|深度调研回答|最佳实践|如何|怎么|什么|为什么|趋势|前沿)", " ", q)
    q = re.sub(r"[^\w\s.+#-]+", " ", q).strip()
    return q[:80] or "developer tools"


def _research_answer_task(text):
    import re
    t = str(text or "").strip()
    m = re.search(r"^(?:研究回答|先检索再回答|检索后回答|深度调研回答)[：:\s]+(.+)$", t, re.S)
    if m:
        question = m.group(1).strip()[:1200]
    elif re.search(r"前沿|最佳实践|技术选型|开源项目|框架对比|技术趋势|tech\s*trend", t, re.I):
        question = t[:1200]
    else:
        return None
    r = {"ok": False, "query": "", "items": [], "error": "empty"}
    official = _official_docs_for(question)
    _history = _research_notes_brief(3)
    _web_ctx = ""
    _web_links = []
    try:
        import os as _os_w
        if (_os_w.environ.get("DGTF_WEB_RESEARCH") or "1") != "0":
            from dgtf_engine.sa import web_research as _wr
            _web = _wr.research(question, max_pages=2)
            _web_links = _web.get("results") or []
            _web_ctx = "\n".join(
                "- %s %s:%s" % (x.get("title"), x.get("url"),
                                str(x.get("snippet") or "")[:300])
                for x in _web_links[:6])
            for pg in (_web.get("pages") or [])[:2]:
                _web_ctx += "\n页面 " + str(pg.get("url")) + "：" + \
                    str(pg.get("excerpt") or "")[:1200]
    except Exception:
        _web_ctx = ""
    items = []
    for _q in (_research_query(question), question):
        if not _q:
            continue
        r = _tech_search_github(_q, per_page=6)
        if r.get("items"):
            items = r.get("items") or []
            break
    lines = ["研究回答：" + question]
    answer = ""
    if items:
        try:
            answer = _research_llm(question, items, official=official,
                                   history=_history, web=_web_ctx)
        except Exception as exc:
            answer = ""
            lines.append("（LLM 综合不可用：%s，以下为检索证据）" %
                         type(exc).__name__)
        if answer:
            lines.append(answer)
            lines.append("")
            lines.append("官方文档：")
            for x in official:
                lines.append("- [%s](%s)" % (x["name"], x["url"]))
            if _web_links:
                lines.append("网页参考：")
                for x in _web_links[:5]:
                    lines.append("- [%s](%s)" % (x.get("title"), x.get("url")))
            lines.append("GitHub 参考：")
            for x in items[:6]:
                lines.append("- [%s](%s) ★%s %s" % (
                    x.get("repo"), x.get("url"), x.get("stars"), x.get("license")))
        else:
            for x in items:
                lines.append("- %s ★%s %s %s" % (
                    x.get("repo"), x.get("stars"), x.get("url"), x.get("license")))
    else:
        lines.append("未检索到可靠候选：" + str(r.get("error") or "empty"))
    try:
        _td = _root() / "dgtf_memory" / "agent_traces"
        _td.mkdir(parents=True, exist_ok=True)
        import json as _tj
        with (_td / "events.jsonl").open("a", encoding="utf-8") as _tf:
            _tf.write(_tj.dumps({
                "ts": __import__("time").strftime("%Y-%m-%dT%H:%M:%S"),
                "kind": "research_answer", "question": question[:300],
                "items": len(items), "ok": bool(answer or items),
            }, ensure_ascii=False) + "\n")
        _np = _root() / "dgtf_memory" / "learning" / "research_notes.jsonl"
        _np.parent.mkdir(parents=True, exist_ok=True)
        _seen_q = set()
        try:
            if _np.is_file():
                for _ln in _np.read_text(encoding="utf-8").splitlines()[-50:]:
                    if _ln.strip():
                        _seen_q.add(str(_tj.loads(_ln).get("question") or ""))
        except Exception:
            pass
        if question[:500] not in _seen_q:
            with _np.open("a", encoding="utf-8") as _nf:
                _nf.write(_tj.dumps({
                    "ts": __import__("time").strftime("%Y-%m-%dT%H:%M:%S"),
                    "question": question[:500],
                    "repos": [x.get("repo") for x in items[:6]],
                    "ok": bool(answer or items),
                }, ensure_ascii=False) + "\n")
    except Exception:
        pass
    return {"ok": bool(answer or items), "backend": "local_research",
            "detail": "research_answer", "items": items,
            "evidence": r.get("query"),
            "answer": "\n".join(lines)[:5000]}

def _ecosystem_repair_task(text):
    import json
    import re
    import time
    t = str(text or "").strip()
    if not re.search(r"生态修复|闭环修复|ecosystem\s*repair", t, re.I):
        return None
    from dgtf_engine.sa.ecosystem import build_graph
    g = build_graph()
    b = g.get("balance") or {}
    nodes = g.get("nodes") or []
    anomalies = list(b.get("anomalies") or [])
    actions = []
    _apply_safe = not bool(re.search(r"只计划|仅计划|plan\s*only|dry[- ]?run", t, re.I))
    executed = []
    for a in anomalies:
        if a == "app_flapping":
            actions.append({"anomaly": a, "action": "冷却：禁止继续重启，等待窗口收敛",
                            "safe": True})
        elif a == "app_cpu_high":
            actions.append({"anomaly": a, "action": "等待负载下降；暂停非必要本地任务",
                            "safe": True})
        elif a == "external_automation_action":
            actions.append({"anomaly": a, "action": "检查外部动作记录；不可逆动作保持人工门",
                            "safe": True})
        elif str(a).startswith("evidence"):
            actions.append({"anomaly": a, "action": "在冷却后刷新对应证据",
                            "safe": True})
        else:
            actions.append({"anomaly": str(a), "action": "记录并人工复核",
                            "safe": True})
    if b.get("pending") not in (0, None):
        actions.append({"anomaly": "pending_proposals",
                        "action": "人工审核 pending proposals", "safe": False})
    off = [n["id"] for n in nodes if n.get("status") == "off"]
    deg = [n["id"] for n in nodes if n.get("status") == "degraded"]
    if _apply_safe:
        _mem = _root() / "dgtf_memory"
        for _need in ("agent_traces/events.jsonl",
                      "learning/research_notes.jsonl",
                      "learning/lessons.jsonl"):
            _fp = _mem / _need
            try:
                _fp.parent.mkdir(parents=True, exist_ok=True)
                _fp.touch(exist_ok=True)
                executed.append({"action": "ensure_file", "path": _need})
            except Exception:
                pass
        if any(a in ("app_flapping", "app_cpu_high") for a in anomalies):
            try:
                _cp = _mem / "autonomy" / "repair_cooldown.json"
                _cp.parent.mkdir(parents=True, exist_ok=True)
                _cp.write_text(json.dumps({
                    "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "reason": "ecosystem_repair",
                    "no_restart": True}), encoding="utf-8")
                executed.append({"action": "cooldown_marker",
                                 "path": "dgtf_memory/autonomy/repair_cooldown.json"})
            except Exception:
                pass
        if "dsh" in off or "dsh_web" in anomalies:
            try:
                import ssl as _ssl
                import urllib.request as _ur
                _tok = (_mem / ".access_token").read_text(encoding="utf-8").strip()
                _ctx = _ssl._create_unverified_context()
                _u = ("https://127.0.0.1:8765/api/dsh/health?deep=1&t=" + _tok)
                with _ur.urlopen(_u, context=_ctx, timeout=30) as _r:
                    _d = json.loads(_r.read().decode("utf-8", "replace"))
                executed.append({"action": "dsh_health_probe",
                                 "ok": bool(_d.get("ok")),
                                 "state": _d.get("state")})
            except Exception as _exc:
                executed.append({"action": "dsh_health_probe",
                                 "ok": False, "error": type(_exc).__name__})
    try:
        from dgtf_engine.sa.ecosystem import build_graph as _bg2
        after = _bg2()
    except Exception:
        after = {}
    ev = _root() / "docs" / "reports"
    ev.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    fp = ev / ("ecosystem_repair_" + ts + ".md")
    lines = ["# 生态闭环修复计划", "",
             "- 平衡：" + str(b.get("score")) + "/100 " + str(b.get("status")),
             "- 离线节点：" + ", ".join(off),
             "- 降级节点：" + ", ".join(deg), "", "## 动作"]
    for a in actions:
        lines.append("- [%s] %s → %s" % (
            "安全" if a["safe"] else "人工", a["anomaly"], a["action"]))
    if executed:
        lines += ["", "## 已执行安全动作"]
        for x in executed:
            lines.append("- " + json.dumps(x, ensure_ascii=False))
    if not actions:
        lines.append("- 无异常；保持监测。")
    fp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        lp = _root() / "dgtf_memory" / "learning" / "repairs.jsonl"
        lp.parent.mkdir(parents=True, exist_ok=True)
        with lp.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                "score": b.get("score"),
                                "actions": actions}, ensure_ascii=False) + "\n")
        tp = _root() / "dgtf_memory" / "agent_traces" / "events.jsonl"
        tp.parent.mkdir(parents=True, exist_ok=True)
        with tp.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                "kind": "ecosystem_repair",
                                "actions": len(actions),
                                "executed": executed}, ensure_ascii=False) + "\n")
            _dsh_hit = next((x for x in executed
                             if x.get("action") == "dsh_health_probe"), None)
            if _dsh_hit is not None:
                f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                    "kind": "dsh_probe",
                                    "state": _dsh_hit.get("state")},
                                   ensure_ascii=False) + "\n")
    except Exception:
        pass
    return {"ok": bool(b.get("critical_ok")),
            "backend": "local_ecosystem", "detail": "ecosystem_repair",
            "actions": actions, "executed": executed,
            "before": b, "after": (after.get("balance") if after else None),
            "evidence": str(fp.relative_to(_root())),
            "answer": "\n".join(lines + ["", "证据：" +
                                          str(fp.relative_to(_root()))])[:4000]}

_OFFICIAL_DOCS = {
    "react": ("React 官方文档", "https://react.dev/learn"),
    "vite": ("Vite 官方文档", "https://vite.dev/guide/"),
    "typescript": ("TypeScript 官方文档", "https://www.typescriptlang.org/docs/"),
    "vitest": ("Vitest 官方文档", "https://vitest.dev/guide/"),
    "playwright": ("Playwright 官方文档", "https://playwright.dev/docs/intro"),
    "python": ("Python 官方文档", "https://docs.python.org/3/"),
    "fastapi": ("FastAPI 官方文档", "https://fastapi.tiangolo.com/"),
    "sqlite": ("SQLite 官方文档", "https://www.sqlite.org/docs.html"),
    "docker": ("Docker 官方文档", "https://docs.docker.com/"),
    "github actions": ("GitHub Actions 文档", "https://docs.github.com/actions"),
    "nextjs": ("Next.js 官方文档", "https://nextjs.org/docs"),
    "rust": ("Rust 官方文档", "https://doc.rust-lang.org/book/"),
}


def _official_docs_for(text):
    low = str(text or "").lower()
    out = []
    for key, val in _OFFICIAL_DOCS.items():
        if key in low:
            out.append({"name": val[0], "url": val[1]})
    return out[:5]


def try_local_task(text: str, _depth: int = 0) -> dict:
    """Trace-aware wrapper around the local task implementation."""
    import json
    import time
    t0 = time.time()
    r = _try_local_task_impl(text, _depth)
    try:
        if _depth == 0:
            import os
            if not os.environ.get("PYTEST_CURRENT_TEST"):
                td = _root() / "dgtf_memory" / "agent_traces"
                td.mkdir(parents=True, exist_ok=True)
                with (td / "events.jsonl").open("a", encoding="utf-8") as f:
                    f.write(json.dumps({
                        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                        "kind": "local_task",
                        "text": str(text or "")[:200],
                        "backend": (r or {}).get("backend") if isinstance(r, dict) else "",
                        "detail": (r or {}).get("detail") if isinstance(r, dict) else "",
                        "ok": bool(r and r.get("ok")) if isinstance(r, dict) else False,
                        "ms": round((time.time() - t0) * 1000, 1),
                    }, ensure_ascii=False) + "\n")
    except Exception:
        pass
    return r

def _research_notes_brief(limit=3):
    import json
    try:
        p = _root() / "dgtf_memory" / "learning" / "research_notes.jsonl"
        rows = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()[-limit:] if x.strip()]
    except Exception:
        return ""
    if not rows:
        return ""
    return "\n".join("- " + str(x.get("question") or "")[:120] +
                     " | repos=" + ",".join(x.get("repos") or [])[:200]
                     for x in rows)


def _failure_review_task(text):
    import json
    import re
    import time
    t = str(text or "").strip()
    if not re.search(r"失败复盘|故障复盘|incident\s*review|复盘交付", t, re.I):
        return None
    lp = _root() / "dgtf_memory" / "learning" / "lessons.jsonl"
    rows = []
    try:
        rows = [json.loads(x) for x in lp.read_text(encoding="utf-8").splitlines()[-20:] if x.strip()]
    except Exception:
        pass
    failed = [x for x in rows if not x.get("ok")]
    ev = _root() / "docs" / "reports"
    ev.mkdir(parents=True, exist_ok=True)
    fp = ev / ("failure_review_" + time.strftime("%Y%m%d_%H%M%S") + ".md")
    lines = ["# 失败复盘", "", "- 样本：%d 次交付，失败 %d" % (len(rows), len(failed)), ""]
    for x in failed[-10:]:
        lines.append("- %s：failed_stages=%s rounds=%s gate=%s" % (
            x.get("product"), x.get("failed_stages"), x.get("rounds"),
            x.get("final_gate")))
    lines += ["", "## 建议", "",
              "- 对 failed_stages 执行 生态修复；",
              "- 对产品执行 产品迭代 projects/<name>：<修复反馈>；",
              "- 不自动回滚外部发布，不可逆动作保持人工门。"]
    fp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"ok": True, "backend": "local_ecosystem",
            "detail": "failure_review", "failed": len(failed),
            "evidence": str(fp.relative_to(_root())),
            "answer": "\n".join(lines + ["", "证据：" +
                                          str(fp.relative_to(_root()))])[:4000]}

def _delivery_tech_brief(proj, docs, radar):
    official = _official_docs_for((docs or {}).get("spec", ""))
    notes = _research_notes_brief()
    items = (radar or {}).get("items") or []
    lines = ["# Tech Brief（" + str(proj.name) + "）", "",
             "> 执行前研究摘要；采用需人类基线确认。", "",
             "## 官方经验", ""]
    if official:
        for x in official:
            lines.append("- [%s](%s)" % (x["name"], x["url"]))
    else:
        lines.append("- 未匹配到官方文档；以现有需求/架构为准。")
    lines += ["", "## GitHub 候选", ""]
    if items:
        for x in items[:6]:
            lines.append("- %s ★%s %s %s" % (
                x.get("repo"), x.get("stars"), x.get("license"), x.get("url")))
    else:
        lines.append("- 本次未获取到候选（网络/限流不影响交付）。")
    try:
        import os as _os_tb
        if ((_os_tb.environ.get("DGTF_WEB_RESEARCH") or "1") != "0"
                and official):
            from dgtf_engine.sa import web_research as _wr_tb
            _ex = []
            for _off in official[:2]:
                _pg = _wr_tb.fetch_page(_off["url"], max_chars=2500)
                if _pg.get("ok"):
                    _ex.append((_off, _pg))
            if _ex:
                lines += ["", "## 官方文档正文摘录", ""]
                for _off, _pg in _ex:
                    lines.append("### " + _off["name"] + "（" +
                                 str(_pg.get("engine")) + "）")
                    lines.append(str(_pg.get("text") or "")[:1500])
                    lines.append("")
    except Exception:
        pass
    lines += ["", "## 最近研究记忆", ""]
    lines.append(notes if notes else "- 暂无研究笔记。")
    lines += ["", "## 约束", "",
              "- 不自动安装未知依赖；", "- 许可证需复核；",
              "- 外部云发布默认关闭。"]
    fp = proj / "docs" / "TECH_BRIEF.md"
    try:
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except Exception:
        pass
    return {"ok": True, "path": "docs/TECH_BRIEF.md",
            "official": len(official), "repos": len(items)}

def _failure_repair_task(text):
    import json
    import re
    t = str(text or "").strip()
    if not re.search(r"失败修复|修复失败产品|failure\s*repair", t, re.I):
        return None
    proj = _product_dir_from_text(t)
    if proj is None:
        return {"ok": False, "backend": "local_product",
                "error": "product_not_found"}
    lp = _root() / "dgtf_memory" / "learning" / "lessons.jsonl"
    rows = []
    try:
        rows = [json.loads(x) for x in lp.read_text(encoding="utf-8").splitlines() if x.strip()]
    except Exception:
        pass
    mine = [x for x in rows if x.get("product") == proj.name and not x.get("ok")]
    if not mine:
        return {"ok": False, "backend": "local_product",
                "error": "no_failed_lesson", "product": proj.name}
    last = mine[-1]
    stages = ", ".join(str(x) for x in (last.get("failed_stages") or [])) or "unknown"
    feedback = ("修复上次交付失败：阶段 " + stages +
                "；保持现有需求，补充测试与质量修复")
    it = _product_iterate_task(
        "产品迭代 " + str(proj.relative_to(_root())) + "：" + feedback)
    if not it:
        return {"ok": False, "backend": "local_product",
                "error": "iteration_create_failed"}
    it["answer"] = ("已根据失败教训生成修复提案。\n" +
                    str(it.get("answer") or ""))
    return it

def _delivery_research_decisions(proj, docs, radar, need_backend=False):
    import json
    spec = str((docs or {}).get("spec", ""))
    low = spec.lower()
    items = (radar or {}).get("items") or []
    risks = [x for x in items
             if str(x.get("license") or "").upper() not in
             ("MIT", "APACHE-2.0", "BSD-3-CLAUSE", "BSD-2-CLAUSE",
              "ISC", "MPL-2.0", "0BSD")]
    decisions = {
        "schema": "dgtf.research_decisions.v1",
        "product": proj.name,
        "stack": "vite+react+typescript",
        "backend": ("python stdlib api + sqlite" if need_backend
                    else "static frontend"),
        "tests": ["vitest", "testing-library", "playwright/selenium e2e"],
        "quality_gates": ["tsc strict", "coverage thresholds", "e2e",
                          "backend pytest", "security", "perf"],
        "deploy": "local only; cloud disabled by default",
        "dependency_policy": "no_auto_install; candidate_review_required",
        "candidates": [{"repo": x.get("repo"), "license": x.get("license"),
                        "url": x.get("url")} for x in items[:6]],
        "license_risks": [{"repo": x.get("repo"), "license": x.get("license")}
                          for x in risks[:6]],
        "research_notes": _research_notes_brief(3),
    }
    fp = proj / "docs" / "RESEARCH_DECISIONS.json"
    try:
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(json.dumps(decisions, ensure_ascii=False, indent=1) + "\n",
                      encoding="utf-8")
        md = ["# 研究决策（" + proj.name + "）", "",
              "- 栈：" + decisions["stack"],
              "- 后端：" + decisions["backend"],
              "- 部署：" + decisions["deploy"],
              "- 依赖策略：" + decisions["dependency_policy"], "",
              "## 许可证风险"]
        if decisions["license_risks"]:
            for x in decisions["license_risks"]:
                md.append("- %s：%s（仅参考/需复核）" % (
                    x["repo"], x["license"]))
        else:
            md.append("- 未发现需复核许可证。")
        (proj / "docs" / "RESEARCH_DECISIONS.md").write_text(
            "\n".join(md) + "\n", encoding="utf-8")
    except Exception:
        pass
    return {"ok": True, "path": "docs/RESEARCH_DECISIONS.json",
            "stack": decisions["stack"], "backend": decisions["backend"],
            "license_risks": len(decisions["license_risks"])}

_UNSUPPORTED_STACKS = {
    "vue": "Vue",
    "svelte": "Svelte",
    "angular": "Angular",
    "next.js": "Next.js",
    "nextjs": "Next.js",
    "nuxt": "Nuxt",
    "django": "Django",
    "flask": "Flask",
    "fastapi": "FastAPI",
}


def _delivery_stack_check(docs):
    spec = str((docs or {}).get("spec", "")).lower()
    found = []
    for key, label in _UNSUPPORTED_STACKS.items():
        if key in spec:
            found.append(label)
    if found:
        return {"ok": False, "unsupported": found,
                "supported": ["vite+react+typescript", "python stdlib api"],
                "message": ("检测到当前模板不支持的栈：" + ", ".join(found) +
                            "；请改需求为 Vite+React+TS 或 Python stdlib，"
                            "或扩展模板后再交付。")}
    return {"ok": True, "unsupported": [],
            "supported": ["vite+react+typescript", "python stdlib api"]}

def _augment_tasks_from_decisions(tasks, need_backend, decisions):
    out = list(tasks or [])
    existing = []
    for t in out:
        try:
            existing.extend(_task_scope_paths(t))
        except Exception:
            pass
    def has(p):
        return any(x == p or x.startswith(p.rstrip("/") + "/")
                   for x in existing)
    if need_backend and not has("server.py"):
        out.append({"id": "R1", "title": "补齐后端 API 与集成测试",
                    "type": "manual", "target": "server.py",
                    "acceptance": ["A5"], "status": "pending",
                    "evidence": "", "source": "research_decisions"})
    if not has("src/App.test.tsx"):
        out.append({"id": "R2", "title": "补充业务测试与覆盖率",
                    "type": "manual", "target": "src/App.test.tsx",
                    "acceptance": ["A5"], "status": "pending",
                    "evidence": "", "source": "research_decisions"})
    # 记录决策依据，不改变既有任务
    for t in out:
        if t.get("source") == "research_decisions":
            t["decision"] = "research_decisions"
    return out

def _npm_meta(name):
    import json
    import re
    import urllib.request
    n = str(name or "").strip()
    if not re.match(r"^(@[a-z0-9._-]+/)?[a-z0-9._-]+$", n, re.I):
        return {"ok": False, "error": "invalid_package"}
    try:
        req = urllib.request.Request(
            "https://registry.npmjs.org/" + n,
            headers={"User-Agent": "dgtf-dependency-gate"})
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with op.open(req, timeout=20) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))
        latest = (d.get("dist-tags") or {}).get("latest") or ""
        lv = (d.get("versions") or {}).get(latest) or {}
        return {"ok": True, "package": n, "latest": latest,
                "license": str(lv.get("license") or "UNKNOWN"),
                "repository": str((lv.get("repository") or {}).get("url") or ""),
                "deprecated": bool(lv.get("deprecated"))}
    except Exception as exc:
        return {"ok": False, "package": n,
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}


def _dependency_proposal_task(text):
    import json
    import re
    import secrets
    import time
    t = str(text or "").strip()
    if not re.search(r"依赖提案|评估依赖|添加依赖|dependency\s*proposal", t, re.I):
        return None
    proj = _product_dir_from_text(t)
    if proj is None:
        return {"ok": False, "backend": "local_dependency",
                "error": "product_not_found"}
    m = re.search(r"[：:]\s*([@a-z0-9._/-]+)", t, re.I)
    if not m:
        return {"ok": False, "backend": "local_dependency",
                "error": "package_missing"}
    pkg = m.group(1).strip()
    meta = _npm_meta(pkg)
    if not meta.get("ok"):
        return {"ok": False, "backend": "local_dependency",
                "error": meta.get("error"), "package": pkg}
    gate = secrets.token_hex(8)
    gdir = _root() / "dgtf_memory" / "dependency_gates"
    gdir.mkdir(parents=True, exist_ok=True)
    g = {"schema": "dgtf.dependency.gate.v1", "gate_id": gate,
         "product": proj.name, "package": pkg,
         "version": meta.get("latest"), "license": meta.get("license"),
         "repository": meta.get("repository"),
         "deprecated": meta.get("deprecated"),
         "status": "pending_human_confirmation",
         "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
         "artifact": str(proj.relative_to(_root())),
         "policy": "no_install_until_confirmed"}
    (gdir / (gate + ".json")).write_text(
        json.dumps(g, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {"ok": True, "backend": "local_dependency",
            "detail": "dependency_proposal", "gate_id": gate,
            "package": pkg, "version": meta.get("latest"),
            "license": meta.get("license"),
            "answer": ("依赖提案：" + pkg + "@" + str(meta.get("latest")) +
                       "\n许可证：" + str(meta.get("license")) +
                       "\ndeprecated：" + str(meta.get("deprecated")) +
                       "\n门：" + gate + "（待人类确认）" +
                       "\n下一步：确认依赖 " + gate)}


def _dependency_confirm_task(text):
    import json
    import re
    import time
    t = str(text or "").strip()
    if not re.search(r"确认依赖|批准依赖|dependency\s*confirm", t, re.I):
        return None
    mg = re.search(r"\b([0-9a-f]{16})\b", t)
    if not mg:
        return None
    gate = mg.group(1)
    gp = _root() / "dgtf_memory" / "dependency_gates" / (gate + ".json")
    if not gp.is_file():
        return None
    g = json.loads(gp.read_text(encoding="utf-8"))
    if g.get("status") != "pending_human_confirmation":
        return {"ok": False, "backend": "local_dependency",
                "error": "dependency_status:" + str(g.get("status"))}
    proj = _safe_path(str(g.get("artifact") or ""))
    if proj is None or not (proj / "package.json").is_file():
        return {"ok": False, "backend": "local_dependency",
                "error": "package_json_missing"}
    try:
        pj = json.loads((proj / "package.json").read_text(encoding="utf-8"))
        pj.setdefault("dependencies", {})[str(g.get("package"))] = \
            "^" + str(g.get("version") or "1.0.0")
        (proj / "package.json").write_text(
            json.dumps(pj, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")
    except Exception as exc:
        return {"ok": False, "backend": "local_dependency",
                "error": type(exc).__name__ + ": " + str(exc)[:160]}
    g["status"] = "confirmed"
    g["confirmed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    gp.write_text(json.dumps(g, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    return {"ok": True, "backend": "local_dependency",
            "detail": "dependency_confirmed", "gate_id": gate,
            "package": g.get("package"),
            "answer": ("依赖 " + str(g.get("package")) + "@^" +
                       str(g.get("version")) + " 已写入 package.json；"
                       "下一次交付 install 阶段安装。")}

def _web_research_task(text):
    import json
    import re
    import time
    t = str(text or "").strip()
    m = re.search(r"^(?:全网检索|网页检索|web\s*research)[：:\s]+(.+)$", t, re.S | re.I)
    if not m:
        return None
    q = m.group(1).strip()[:300]
    from dgtf_engine.sa import web_research as _wr
    r = _wr.research(q, max_pages=2)
    ev = _root() / "docs" / "reports"
    ev.mkdir(parents=True, exist_ok=True)
    fp = ev / ("web_research_" + re.sub(r"[^A-Za-z0-9_-]+", "_", q)[:40] +
               "_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    lines = ["全网检索：" + q,
             "引擎：" + str(r.get("engine")) +
             "，结果 " + str(len(r.get("results") or [])) +
             "，抓取页 " + str(len(r.get("pages") or []))]
    for x in (r.get("results") or [])[:6]:
        lines.append("- %s %s" % (x.get("title"), x.get("url")))
    for p in (r.get("pages") or [])[:2]:
        lines.append("  * " + str(p.get("title") or p.get("url"))[:120] +
                     "：" + str(p.get("excerpt") or "")[:300])
    lines.append("证据：" + str(fp.relative_to(_root())))
    return {"ok": bool(r.get("ok")), "backend": "local_web",
            "detail": "web_research", "results": r.get("results") or [],
            "pages": r.get("pages") or [],
            "evidence": str(fp.relative_to(_root())),
            "answer": "\n".join(lines)[:5000]}

def _web_fetch_task(text):
    import json
    import re
    import time
    t = str(text or "").strip()
    m = re.search(r"^(?:网页抓取|抓取网页|web\s*fetch|抓取)[：:\s]+(https?://\S+)", t, re.S | re.I)
    if not m:
        return None
    url = m.group(1).strip().rstrip("。，,;；")
    from dgtf_engine.sa import web_research as _wr
    r = _wr.fetch_page(url, max_chars=8000)
    ev = _root() / "docs" / "reports"
    ev.mkdir(parents=True, exist_ok=True)
    fp = ev / ("web_fetch_" + re.sub(r"[^A-Za-z0-9_-]+", "_", url)[:40] +
               "_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(r, ensure_ascii=False, indent=1)[:200000] + "\n",
                  encoding="utf-8")
    lines = ["网页抓取：" + url,
             "引擎：" + str(r.get("engine")) +
             "，标题：" + str(r.get("title"))[:160] +
             "，字符：" + str(r.get("chars"))]
    if r.get("ok"):
        lines.append("预览：" + str(r.get("text") or "")[:1200])
    else:
        lines.append("失败：" + str(r.get("error") or "")[:300])
    lines.append("证据：" + str(fp.relative_to(_root())))
    return {"ok": bool(r.get("ok")), "backend": "local_web",
            "detail": "web_fetch", "url": url,
            "engine": r.get("engine"), "chars": r.get("chars"),
            "evidence": str(fp.relative_to(_root())),
            "answer": "\n".join(lines)[:5000]}

def _delivery_web_brief(proj, docs, stack):
    import json
    import os as _os
    if (_os.environ.get("DGTF_WEB_RESEARCH") or "1") == "0":
        return {"ok": True, "skipped": True, "results": 0, "pages": 0}
    spec = str((docs or {}).get("spec", ""))
    low = (spec + "\n" + str(stack or "")).lower()
    terms = []
    for k in ("react", "vite", "typescript", "python", "sqlite",
              "api", "testing", "security"):
        if k in low:
            terms.append(k)
    q = (" ".join(terms[:5]) + " best practices official").strip()
    if not q:
        q = "software architecture best practices official"
    try:
        from dgtf_engine.sa import web_research as _wr
        s = _wr.web_search(q, limit=6)
        pages = []
        for x in (s.get("results") or [])[:3]:
            u = x.get("url")
            if not u:
                continue
            f = _wr.fetch_page(u, max_chars=5000)
            if f.get("ok"):
                pages.append({"url": u,
                              "title": f.get("title") or x.get("title"),
                              "excerpt": str(f.get("text") or "")[:2000],
                              "engine": f.get("engine")})
            if len(pages) >= 2:
                break
        out = {"ok": bool(s.get("ok")), "query": q,
               "engine": s.get("engine"),
               "answer": str(s.get("answer") or "")[:1200],
               "results": s.get("results") or [],
               "pages": pages}
        ev = proj / "docs"
        ev.mkdir(parents=True, exist_ok=True)
        (ev / "WEB_RESEARCH.json").write_text(
            json.dumps(out, ensure_ascii=False, indent=1)[:200000] + "\n",
            encoding="utf-8")
        lines = ["# Web Research（" + proj.name + "）", "",
                 "- query：" + q,
                 "- engine：" + str(s.get("engine")),
                 "- results：" + str(len(out["results"])),
                 "- pages：" + str(len(pages)), ""]
        if out["answer"]:
            lines += ["## 搜索摘要", out["answer"], ""]
        lines.append("## 结果")
        for x in out["results"][:6]:
            lines.append("- [%s](%s)" % (x.get("title"), x.get("url")))
        if pages:
            lines.append("")
            lines.append("## 抓取正文")
            for p in pages:
                lines.append("### " + str(p.get("title") or p.get("url")))
                lines.append(str(p.get("excerpt") or "")[:1200])
        (ev / "WEB_RESEARCH.md").write_text(
            "\n".join(lines) + "\n", encoding="utf-8")
        return {"ok": True, "query": q, "engine": s.get("engine"),
                "results": len(out["results"]), "pages": len(pages),
                "path": "docs/WEB_RESEARCH.md"}
    except Exception as exc:
        return {"ok": False, "skipped": False, "error":
                "%s: %s" % (type(exc).__name__, str(exc)[:160])}

_NPM_PERMISSIVE = {"MIT", "APACHE-2.0", "BSD-3-CLAUSE", "BSD-2-CLAUSE",
                   "ISC", "MPL-2.0", "0BSD"}


def _npm_search(text, size=5):
    import json
    import urllib.parse
    import urllib.request
    q = str(text or "").strip()
    if not q:
        return {"ok": False, "error": "empty_query", "objects": []}
    try:
        u = ("https://registry.npmjs.org/-/v1/search?text=" +
             urllib.parse.quote(q) + "&size=" + str(max(1, min(int(size), 10))))
        req = urllib.request.Request(u, headers={
            "User-Agent": "dgtf-dependency-research"})
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with op.open(req, timeout=20) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))
        out = []
        for o in d.get("objects") or []:
            p = o.get("package") or {}
            out.append({"name": p.get("name"),
                        "version": p.get("version"),
                        "description": str(p.get("description") or "")[:220],
                        "license": str(p.get("license") or "UNKNOWN"),
                        "date": str(p.get("date") or "")[:10],
                        "links": p.get("links") or {}})
        return {"ok": bool(out), "query": q, "objects": out}
    except Exception as exc:
        return {"ok": False, "query": q, "objects": [],
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}


def _pnpm_install(proj, timeout=180):
    import subprocess
    import sys
    try:
        tc = _dsh_toolchain()
        pnpm = tc.get("pnpm") or "pnpm"
        node = tc.get("node") or "node"
        _cmd = [str(node), str(pnpm), "install"] \
            if str(pnpm).lower().endswith((".mjs", ".js")) \
            else [str(pnpm), "install"]
        cp = subprocess.run(_cmd, cwd=str(proj),
                            capture_output=True, text=True,
                            encoding="utf-8", errors="replace",
                            timeout=timeout)
        return {"ok": cp.returncode == 0,
                "code": cp.returncode,
                "output": ((cp.stdout or "") + (cp.stderr or ""))[-3000:]}
    except Exception as exc:
        return {"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:200])}


def _dependency_auto_install_task(text):
    import json
    import re
    import secrets
    import time
    t = str(text or "").strip()
    if not re.search(r"依赖自动安装|自动安装依赖|auto\s*install\s*dependency",
                     t, re.I):
        return None
    proj = _product_dir_from_text(t)
    if proj is None or not (proj / "package.json").is_file():
        return {"ok": False, "backend": "local_dependency",
                "error": "package_json_missing"}
    m = re.search(r"[：:]\s*([@a-z0-9._/-]+)", t, re.I)
    if not m:
        return {"ok": False, "backend": "local_dependency",
                "error": "package_missing"}
    pkg = m.group(1).strip()
    meta = _npm_meta(pkg)
    if not meta.get("ok"):
        return {"ok": False, "backend": "local_dependency",
                "error": meta.get("error"), "package": pkg}
    lic = str(meta.get("license") or "UNKNOWN").upper()
    gate = secrets.token_hex(8)
    gdir = _root() / "dgtf_memory" / "dependency_gates"
    gdir.mkdir(parents=True, exist_ok=True)
    gp = gdir / (gate + ".json")
    base = {"schema": "dgtf.dependency.auto_install.v1", "gate_id": gate,
            "product": proj.name, "package": pkg,
            "version": meta.get("latest"), "license": lic,
            "repository": meta.get("repository"),
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "artifact": str(proj.relative_to(_root()))}
    if lic not in _NPM_PERMISSIVE:
        base.update(status="pending_review", approved_by="sa_auto",
                    policy="risky_license_requires_review")
        gp.write_text(json.dumps(base, ensure_ascii=False, indent=1) + "\n",
                      encoding="utf-8")
        return {"ok": False, "backend": "local_dependency",
                "detail": "risk_license_review", "gate_id": gate,
                "package": pkg, "license": lic,
                "error": "license_review_required",
                "answer": ("依赖 " + pkg + "@" + str(meta.get("latest")) +
                           " 许可证 " + lic + " 需人工复核；已生成门 " + gate)}
    pj_path = proj / "package.json"
    old = pj_path.read_text(encoding="utf-8")
    try:
        pj = json.loads(old)
        pj.setdefault("dependencies", {})[pkg] = "^" + str(
            meta.get("latest") or "1.0.0")
        pj_path.write_text(json.dumps(pj, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
        inst = _pnpm_install(proj)
        if not inst.get("ok"):
            pj_path.write_text(old, encoding="utf-8")
            base.update(status="install_failed", approved_by="sa_auto",
                        error=str(inst.get("error") or inst.get("output"))[:1000])
            gp.write_text(json.dumps(base, ensure_ascii=False, indent=1) + "\n",
                          encoding="utf-8")
            return {"ok": False, "backend": "local_dependency",
                    "error": "install_failed", "gate_id": gate,
                    "package": pkg, "detail": inst}
        base.update(status="auto_installed", approved_by="sa_auto",
                    installed_at=time.strftime("%Y-%m-%dT%H:%M:%S"),
                    output_tail=str(inst.get("output") or "")[-1500:])
        gp.write_text(json.dumps(base, ensure_ascii=False, indent=1) + "\n",
                      encoding="utf-8")
        return {"ok": True, "backend": "local_dependency",
                "detail": "dependency_auto_installed", "gate_id": gate,
                "package": pkg, "version": meta.get("latest"),
                "license": lic,
                "answer": ("SA 已自动安装依赖 " + pkg + "@" +
                           str(meta.get("latest")) + "\n许可证：" + lic +
                           "\n审计门：" + gate)}
    except Exception as exc:
        try:
            pj_path.write_text(old, encoding="utf-8")
        except Exception:
            pass
        return {"ok": False, "backend": "local_dependency",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}

def _delivery_dependency_suggestions(proj, docs, radar):
    import json
    import os as _os_ds
    if (_os_ds.environ.get("DGTF_WEB_RESEARCH") or "1") == "0" or \
            (_os_ds.environ.get("DGTF_DEP_SUGGEST") or "1") == "0":
        return {"ok": True, "skipped": True, "packages": 0}
    spec = str((docs or {}).get("spec", ""))
    low = spec.lower()
    terms = []
    for k in ("react", "vite", "typescript", "python", "sqlite",
              "testing", "form", "router", "ui"):
        if k in low:
            terms.append(k)
    q = (" ".join(terms[:4]) + " npm package").strip() if terms else \
        "react ui package"
    try:
        r = _npm_search(q, size=5)
        permissive = _NPM_PERMISSIVE
        props = []
        for x in (r.get("objects") or []):
            lic = str(x.get("license") or "UNKNOWN").upper()
            props.append({"name": x.get("name"), "version": x.get("version"),
                          "license": lic,
                          "risk": "ok" if lic in permissive else "review",
                          "description": x.get("description") or "",
                          "auto_install_eligible": lic in permissive})
        ev = proj / "docs"
        ev.mkdir(parents=True, exist_ok=True)
        out = {"schema": "dgtf.dependency.proposals.v1",
               "query": q, "ok": bool(r.get("ok")),
               "proposals": props, "policy": "no_install_until_gate"}
        (ev / "DEPENDENCY_PROPOSALS.json").write_text(
            json.dumps(out, ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8")
        md = ["# 依赖提案（" + proj.name + "）", "",
              "- query：" + q,
              "- policy：不自动安装，先过依赖门；许可证安全可选 SA 自动安装。", ""]
        for x in props:
            md.append("- %s@%s · %s · risk=%s" % (
                x["name"], x["version"], x["license"], x["risk"]))
        (ev / "DEPENDENCY_PROPOSALS.md").write_text(
            "\n".join(md) + "\n", encoding="utf-8")
        return {"ok": bool(r.get("ok")), "skipped": False, "query": q,
                "packages": len(props)}
    except Exception as exc:
        return {"ok": False, "skipped": False,
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}

def _browser_crawl_task(text):
    import json
    import re
    import time
    t = str(text or "").strip()
    m = re.search(r"^(?:浏览器抓取|深度抓取|browser\s*crawl)[：:\s]+(https?://\S+)",
                  t, re.S | re.I)
    if not m:
        return None
    url = m.group(1).strip().rstrip("。，,;；")
    from dgtf_engine.sa import web_research as _wr
    r = _wr.browser_deep_fetch(url, scroll_steps=3, max_chars=12000)
    ev = _root() / "docs" / "reports"
    ev.mkdir(parents=True, exist_ok=True)
    fp = ev / ("browser_crawl_" + re.sub(r"[^A-Za-z0-9_-]+", "_", url)[:40] +
               "_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(r, ensure_ascii=False, indent=1)[:200000] + "\n",
                  encoding="utf-8")
    lines = ["浏览器深度抓取：" + url,
             "引擎：" + str(r.get("engine")) +
             "，标题：" + str(r.get("title"))[:160] +
             "，字符：" + str(r.get("chars")) +
             "，链接：" + str(len(r.get("links") or []))]
    if r.get("ok"):
        lines.append("预览：" + str(r.get("text") or "")[:1200])
    else:
        lines.append("失败：" + str(r.get("error") or "")[:300])
    lines.append("证据：" + str(fp.relative_to(_root())))
    return {"ok": bool(r.get("ok")), "backend": "local_web",
            "detail": "browser_crawl", "url": url,
            "engine": r.get("engine"), "chars": r.get("chars"),
            "links": len(r.get("links") or []),
            "evidence": str(fp.relative_to(_root())),
            "answer": "\n".join(lines)[:5000]}

_HIGH_RISK_KEYWORDS = (
    "支付", "交易", "转账", "权限", "认证", "登录", "删除", "sudo",
    "rm -rf", "对外发布", "发布到外部", "云部署", "生产部署", "密钥",
    "token", "支付", "金融", "医疗", "法律", "爬取登录态",
)


def _autonomy_policy():
    import json
    p = _root() / "dgtf_memory" / "autonomy_policy.json"
    base = {"schema": "dgtf.autonomy.policy.v1", "mode": "supervised",
            "allow_auto_baseline": False, "allow_auto_final_signoff": False,
            "max_risk": "low", "cooling_hours": 24,
            "allow_self_release": True, "self_release_cooldown_s": 1800,
            "forbidden": ["external_publish", "cloud_deploy", "destructive"]}
    try:
        if p.is_file():
            d = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                base.update(d)
    except Exception:
        pass
    return base


def _autonomy_tier_allowed(risk, policy=None):
    pol = policy or _autonomy_policy()
    level = str((risk or {}).get("level") or "high")
    if level == "high":
        return False
    tiers = pol.get("auto_tiers")
    if not isinstance(tiers, list) or not tiers:
        maxr = str(pol.get("max_risk") or "low")
        tiers = ["low"] if maxr == "low" else ["low", "medium"]
    return level in tiers


def _autonomy_risk(proj, text=""):
    spec = str(text or "")
    low = spec.lower()
    high_reasons = []
    medium_reasons = []
    _high = ("支付", "交易", "转账", "删除", "sudo", "rm -rf",
             "对外发布", "发布到外部", "云部署", "生产部署", "金融",
             "医疗", "法律", "爬取登录态")
    _medium = ("登录", "认证", "权限", "token", "密钥", "上传",
               "下载", "邮件", "短信", "用户数据")
    for k in _high:
        if k in low:
            high_reasons.append("high_keyword:" + k)
    for k in _medium:
        if k in low:
            medium_reasons.append("medium_keyword:" + k)
    for k in ("vue", "svelte", "angular", "next.js", "nextjs",
              "django", "flask", "fastapi"):
        if k in low:
            high_reasons.append("unsupported_stack:" + k)
    if proj is None or not str(proj.resolve()).startswith(
            str(_root().resolve())):
        high_reasons.append("outside_root")
    if high_reasons:
        level = "high"
        reasons = high_reasons
    elif medium_reasons:
        level = "medium"
        reasons = medium_reasons
    else:
        level = "low"
        reasons = []
    return {"level": level, "reasons": reasons[:10], "reversible": True}


def _autonomy_audit(proj, event, data=None):
    import json
    import time
    try:
        d = _root() / "dgtf_memory" / "autonomy"
        d.mkdir(parents=True, exist_ok=True)
        row = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
               "event": event, "product": (proj.name if proj is not None else ""),
               "project": (str(proj.relative_to(_root())) if proj is not None else ""),
               "data": data or {},
               "reversible": True}
        with (d / "auto_decisions.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception:
        pass

def _delivery_ensure_css(proj):
    import re
    out = []
    try:
        src = proj / "src"
        if not src.is_dir():
            return out
        for p in list(src.rglob("*.tsx")) + list(src.rglob("*.ts")):
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            for rel in re.findall(
                    r"import\s+['\"](\./[^'\"]+\.css)['\"]", text):
                target = (p.parent / rel).resolve()
                if not str(target).startswith(str(proj.resolve()) + "\\") \
                        and target != proj.resolve():
                    continue
                if target.is_file():
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(
                    "/* auto-generated by SA: missing CSS referenced by imported module */\n",
                    encoding="utf-8")
                out.append(str(target.relative_to(proj)))
    except Exception:
        pass
    return out

def _autonomy_dashboard_task(text):
    import json
    import re
    import time
    t = str(text or "").strip()
    if not re.search(r"自主面板|自主运行面板|自主审计|autonomy\s*dashboard", t, re.I):
        return None
    root = _root()
    pol = _autonomy_policy()
    decisions = []
    dp = root / "dgtf_memory" / "autonomy" / "auto_decisions.jsonl"
    try:
        decisions = [json.loads(x) for x in dp.read_text(encoding="utf-8").splitlines()[-200:] if x.strip()]
    except Exception:
        pass
    events = {}
    for d in decisions:
        k = str(d.get("event") or "?")
        events[k] = events.get(k, 0) + 1
    auto_base, auto_signed, revoked = [], [], []
    gdir = root / "dgtf_memory" / "product_gates"
    try:
        for gp in sorted(gdir.glob("*.json")):
            try:
                g = json.loads(gp.read_text(encoding="utf-8"))
            except Exception:
                continue
            if g.get("auto_approved"):
                auto_base.append({"gate": g.get("gate_id"), "product": g.get("product"),
                                  "status": g.get("status")})
            if g.get("signed_by") == "sa_autonomy_policy":
                auto_signed.append({"gate": g.get("gate_id"), "product": g.get("product"),
                                    "status": g.get("status")})
            if g.get("status") == "revoked" and g.get("signed_by") == "sa_autonomy_policy":
                revoked.append({"gate": g.get("gate_id"), "product": g.get("product"),
                                "reason": g.get("revoked_reason")})
    except Exception:
        pass
    ad = root / "dgtf_memory" / "autonomy"
    def _rj(n):
        try:
            return json.loads((ad / n).read_text(encoding="utf-8"))
        except Exception:
            return {}
    release_state = _rj("self_release_state.json")
    release_hb = _rj("release_guard_heartbeat.json")
    notifications = []
    try:
        notifications = [json.loads(x) for x in
                         (ad / "notifications.jsonl").read_text(
                             encoding="utf-8").splitlines()[-30:] if x.strip()]
    except Exception:
        pass
    snapshots = []
    try:
        snapshots = [x.name for x in
                     sorted((ad / "release_snapshots").glob("*"), reverse=True)
                     if x.is_dir()][:10]
    except Exception:
        pass
    try:
        _pmj = json.loads((root / "dgtf_memory" / "project_memory.json").read_text(
            encoding="utf-8"))
    except Exception:
        _pmj = {}
    try:
        _ppj = json.loads((root / "dgtf_memory" / "autonomy" /
                           "proactive_proposals.json").read_text(encoding="utf-8"))
    except Exception:
        _ppj = {}
    try:
        from dgtf_engine.sa import project_memory as _pm
        _port = _pm.portfolio(root)
        _tpl = _pm.template_index(root)
    except Exception:
        _port, _tpl = {}, {}
    out = {"schema": "dgtf.autonomy.dashboard.v1",
           "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "policy": pol,
           "project_memory": {"count": len(_pmj.get("projects") or []),
                              "projects": (_pmj.get("projects") or [])[:8]},
           "portfolio": {"overall": _port.get("overall"),
                         "count": _port.get("count"),
                         "completed": _port.get("completed"),
                         "failed": _port.get("failed"),
                         "attention": (_port.get("attention") or [])[:6]},
           "templates": _tpl.get("patterns") or [],
           "proactive": {"count": _ppj.get("count", 0),
                         "proposals": (_ppj.get("proposals") or [])[:8]},
           "decision_events": events,
           "auto_baselines": auto_base[-20:],
           "auto_signed": auto_signed[-20:],
           "revoked": revoked[-20:],
           "recent_decisions": decisions[-10:],
           "self_release": {"state": release_state,
                            "heartbeat": release_hb,
                            "snapshots": snapshots},
           "release_notifications": notifications[-10:]}
    ev = root / "docs" / "reports"
    ev.mkdir(parents=True, exist_ok=True)
    fp = ev / ("autonomy_dashboard_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    lines = ["自主运行面板",
             "- mode：" + str(pol.get("mode")),
             "- auto_baseline：" + str(pol.get("allow_auto_baseline")),
             "- auto_final_signoff：" + str(pol.get("allow_auto_final_signoff")),
             "- auto baselines：" + str(len(auto_base)),
             "- auto signed：" + str(len(auto_signed)),
             "- revoked：" + str(len(revoked)),
             "- decision events：" + json.dumps(events, ensure_ascii=False),
             "证据：" + str(fp.relative_to(root))]
    return {"ok": True, "backend": "local_autonomy",
            "detail": "autonomy_dashboard", "dashboard": out,
            "evidence": str(fp.relative_to(root)),
            "answer": "\n".join(lines)[:4000]}


def _autonomy_revoke_task(text):
    import json
    import re
    import time
    t = str(text or "").strip()
    if not re.search(r"撤销自动签署|撤销自主签署|revoke\s*auto\s*sign", t, re.I):
        return None
    mg = re.search(r"\b([0-9a-f]{16})\b", t)
    if not mg:
        return {"ok": False, "backend": "local_autonomy",
                "error": "gate_id_missing"}
    gate = mg.group(1)
    gp = _root() / "dgtf_memory" / "product_gates" / (gate + ".json")
    if not gp.is_file():
        return {"ok": False, "backend": "local_autonomy",
                "error": "gate_not_found", "gate_id": gate}
    g = json.loads(gp.read_text(encoding="utf-8"))
    if g.get("status") not in ("signed", "signed_cooling") \
            or g.get("signed_by") != "sa_autonomy_policy":
        return {"ok": False, "backend": "local_autonomy",
                "error": "not_an_auto_signed_gate", "status": g.get("status"),
                "signed_by": g.get("signed_by")}
    g["status"] = "revoked"
    g["revoked_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    g["revoked_reason"] = "explicit_revoke_request"
    gp.write_text(json.dumps(g, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    proj = _safe_path(str(g.get("artifact") or ""))
    moved = ""
    if proj and proj.is_dir():
        f = proj / "docs" / "FINAL_ACCEPTANCE_SIGNED.json"
        if f.is_file():
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
                if d.get("gate_id") == gate:
                    dst = proj / "docs" / "FINAL_ACCEPTANCE_SIGNED.revoked.json"
                    dst.write_text(json.dumps({
                        "schema": "dgtf.product.final_signed.revoked.v1",
                        "gate_id": gate, "revoked_at": g["revoked_at"],
                        "reason": "explicit_revoke_request"},
                        ensure_ascii=False, indent=1) + "\n",
                        encoding="utf-8")
                    f.unlink()
                    moved = str(dst.relative_to(_root()))
            except Exception:
                pass
        _autonomy_audit(proj, "auto_signoff_revoked",
                        {"gate": gate, "reason": "explicit_revoke_request"})
    return {"ok": True, "backend": "local_autonomy",
            "detail": "auto_signoff_revoked", "gate_id": gate,
            "revoked_file": moved,
            "answer": ("已撤销自动签署：" + gate +
                       ("；签署文件移至 " + moved if moved else ""))}

def _autonomy_finalize_cooling_task(text):
    import json
    import re
    import time
    t = str(text or "").strip()
    if not re.search(r"冷静期固化|固化自动签署|finalize\s*cooling", t, re.I):
        return None
    mg = re.search(r"\b([0-9a-f]{16})\b", t)
    if not mg:
        return {"ok": False, "backend": "local_autonomy",
                "error": "gate_id_missing"}
    gate = mg.group(1)
    gp = _root() / "dgtf_memory" / "product_gates" / (gate + ".json")
    if not gp.is_file():
        return {"ok": False, "backend": "local_autonomy",
                "error": "gate_not_found", "gate_id": gate}
    g = json.loads(gp.read_text(encoding="utf-8"))
    if g.get("status") != "signed_cooling":
        return {"ok": False, "backend": "local_autonomy",
                "error": "not_in_cooling", "status": g.get("status")}
    now = time.time()
    try:
        until = time.mktime(time.strptime(
            str(g.get("cooling_until") or ""), "%Y-%m-%dT%H:%M:%S"))
    except Exception:
        until = 0
    if now < until:
        return {"ok": False, "backend": "local_autonomy",
                "error": "cooling_not_expired",
                "remaining_s": int(until - now),
                "cooling_until": g.get("cooling_until")}
    g["status"] = "signed"
    g["finalized_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    gp.write_text(json.dumps(g, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    proj = _safe_path(str(g.get("artifact") or ""))
    if proj and proj.is_dir():
        f = proj / "docs" / "FINAL_ACCEPTANCE_SIGNED.json"
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            d["status"] = "signed"
            d["finalized_at"] = g["finalized_at"]
            f.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n",
                         encoding="utf-8")
        except Exception:
            pass
        _autonomy_audit(proj, "auto_signoff_finalized", {"gate": gate})
    return {"ok": True, "backend": "local_autonomy",
            "detail": "cooling_finalized", "gate_id": gate,
            "answer": "冷静期已到期，自动签署已固化：" + gate}

def _high_risk_sandbox_task(text):
    import json
    import re
    import secrets
    import time
    t = str(text or "").strip()
    if not re.search(r"高风险沙箱|high\s*risk\s*sandbox", t, re.I):
        return None
    m = re.search(r"[：:]\s*(.+)$", t)
    desc = (m.group(1).strip() if m else t)[:600]
    gate = secrets.token_hex(8)
    d = _root() / "dgtf_memory" / "high_risk_sandbox"
    d.mkdir(parents=True, exist_ok=True)
    fp = d / (gate + ".json")
    fp.write_text(json.dumps({
        "schema": "dgtf.high_risk.sandbox.v1", "gate_id": gate,
        "description": desc, "status": "sandbox_planned",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "execution": "none; plan only",
        "forbidden": ["external_publish", "cloud_deploy", "destructive",
                      "real_payment", "delete_data"],
        "reviews": [],
        "required_reviews": 2,
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    _autonomy_audit(None, "high_risk_sandbox", {"gate": gate, "desc": desc})
    return {"ok": True, "backend": "local_autonomy",
            "detail": "high_risk_sandbox", "gate_id": gate,
            "answer": ("已生成高风险沙箱计划（未执行任何动作）：" + desc +
                       "\n门：" + gate + "（需双重复核）" +
                       "\n下一步：高风险复核 " + gate + " A，再 " + gate + " B")}


def _high_risk_review_task(text):
    import json
    import re
    import time
    t = str(text or "").strip()
    if not re.search(r"高风险复核|双重复核|high\s*risk\s*review", t, re.I):
        return None
    mg = re.search(r"\b([0-9a-f]{16})\b", t)
    if not mg:
        return {"ok": False, "backend": "local_autonomy",
                "error": "gate_id_missing"}
    gate = mg.group(1)
    fp = _root() / "dgtf_memory" / "high_risk_sandbox" / (gate + ".json")
    if not fp.is_file():
        return {"ok": False, "backend": "local_autonomy",
                "error": "sandbox_gate_not_found", "gate_id": gate}
    g = json.loads(fp.read_text(encoding="utf-8"))
    if g.get("status") in ("double_approved", "rejected"):
        return {"ok": False, "backend": "local_autonomy",
                "error": "review_status:" + str(g.get("status"))}
    mrev = re.search(r"--reviewer\s+([A-Za-z0-9_.-]+)", t)
    if not mrev:
        return {"ok": False, "backend": "local_autonomy",
                "error": "reviewer_required",
                "answer": "双重复核必须提供不同 reviewer：--reviewer <name>"}
    reviewer = mrev.group(1)
    reviews = list(g.get("reviews") or [])
    if len(reviews) >= 2:
        return {"ok": False, "backend": "local_autonomy",
                "error": "review_limit"}
    if not reviews:
        nonce = __import__("secrets").token_hex(6)
        reviews.append({"reviewer": reviewer, "stage": 1, "nonce": nonce,
                        "at": time.strftime("%Y-%m-%dT%H:%M:%S")})
        g["status"] = "pending_second_review"
        g["review_nonce"] = nonce
        msg = ("第一次复核完成（reviewer=" + reviewer +
               "）。请由不同 reviewer 执行：\n" +
               "高风险复核 " + gate + " --reviewer <another> --nonce " + nonce)
    else:
        if reviewer == str(reviews[0].get("reviewer")):
            return {"ok": False, "backend": "local_autonomy",
                    "error": "reviewer_must_differ"}
        mn = re.search(r"--nonce\s+([0-9a-f]+)", t)
        if not mn or mn.group(1) != str(g.get("review_nonce") or ""):
            return {"ok": False, "backend": "local_autonomy",
                    "error": "nonce_mismatch",
                    "nonce": g.get("review_nonce")}
        reviews.append({"reviewer": reviewer, "stage": 2,
                        "nonce": mn.group(1),
                        "at": time.strftime("%Y-%m-%dT%H:%M:%S")})
        g["status"] = "double_approved"
        g["approved_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        msg = "双重复核完成（reviewers=" + str(reviews[0].get("reviewer")) + "," + reviewer + "）；仍不自动执行危险动作。"
    g["reviews"] = reviews
    fp.write_text(json.dumps(g, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    _autonomy_audit(None, "high_risk_review",
                    {"gate": gate, "stage": len(reviews),
                     "reviewer": reviewer, "status": g.get("status")})
    return {"ok": True, "backend": "local_autonomy",
            "detail": "high_risk_review", "gate_id": gate,
            "review_stage": len(reviews), "status": g.get("status"),
            "reviewer": reviewer, "nonce": g.get("review_nonce"),
            "answer": msg}

_SECRET_PATTERNS = (
    r"sk-[A-Za-z0-9]{12,}",
    r"api[_-]?key\s*[:=]\s*['\"][^'\"]{8,}",
    r"password\s*[:=]\s*['\"][^'\"]{6,}",
    r"BEGIN (RSA|OPENSSH) PRIVATE KEY",
)


def _risk_security_gate(proj, risk, docs=None):
    import json
    import re
    level = str((risk or {}).get("level") or "low")
    if level != "medium":
        return {"ok": True, "skipped": True, "level": level,
                "checks": []}
    checks = []
    texts = []
    try:
        src = proj / "src"
        if src.is_dir():
            for p in src.rglob("*"):
                if p.suffix in (".ts", ".tsx", ".js", ".jsx"):
                    texts.append((str(p.relative_to(proj)),
                                  p.read_text(encoding="utf-8", errors="replace")))
        sp = proj / "server.py"
        if sp.is_file():
            texts.append(("server.py",
                          sp.read_text(encoding="utf-8", errors="replace")))
    except Exception:
        pass
    bad_secret = []
    bad_danger = []
    for name, txt in texts:
        for pat in _SECRET_PATTERNS:
            if re.search(pat, txt, re.M):
                bad_secret.append(name + ":" + pat[:20])
        for pat in ("dangerouslySetInnerHTML", "eval(", "innerHTML ="):
            if pat in txt:
                bad_danger.append(name + ":" + pat)
    checks.append({"name": "no_hardcoded_secrets", "ok": not bad_secret,
                   "detail": bad_secret[:10]})
    checks.append({"name": "no_dangerous_dom", "ok": not bad_danger,
                   "detail": bad_danger[:10]})
    reasons = " ".join((risk or {}).get("reasons") or [])
    if any(k in reasons for k in ("登录", "认证", "权限", "token")):
        auth_text = "\n".join(txt for _, txt in texts).lower()
        has_test = bool(proj / "src" / "App.test.tsx")
        auth_evidence = any(k in auth_text for k in
                            ("login", "auth", "permission", "token"))
        checks.append({"name": "auth_test_evidence",
                       "ok": bool(has_test and auth_evidence),
                       "detail": {"test_file": has_test,
                                  "auth_keywords": auth_evidence}})
    ok = all(c.get("ok") for c in checks)
    try:
        fp = proj / "docs" / "RISK_SECURITY_GATE.json"
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(json.dumps({"ok": ok, "level": level,
                                  "checks": checks}, ensure_ascii=False,
                                 indent=1) + "\n", encoding="utf-8")
        (proj / "docs" / "RISK_SECURITY_GATE.md").write_text(
            "# 中风险安全门\n\n" + "\n".join(
                "- %s: %s %s" % (c["name"], c["ok"], c.get("detail"))
                for c in checks) + "\n", encoding="utf-8")
    except Exception:
        pass
    return {"ok": ok, "skipped": False, "level": level,
            "checks": checks}

def _autonomy_finalize_due_task(text):
    import json
    import re
    import time
    t = str(text or "").strip()
    if not re.search(r"冷静期扫描|自动固化到期|finalize\s*due\s*cooling", t, re.I):
        return None
    gdir = _root() / "dgtf_memory" / "product_gates"
    now = time.time()
    finalized = []
    waiting = []
    try:
        gates = sorted(gdir.glob("*.json")) if gdir.is_dir() else []
    except Exception:
        gates = []
    for gp in gates:
        try:
            g = json.loads(gp.read_text(encoding="utf-8"))
        except Exception:
            continue
        if g.get("status") != "signed_cooling":
            continue
        gate = str(g.get("gate_id") or gp.stem)
        try:
            until = time.mktime(time.strptime(
                str(g.get("cooling_until") or ""), "%Y-%m-%dT%H:%M:%S"))
        except Exception:
            until = 0
        if now >= until:
            r = _autonomy_finalize_cooling_task("冷静期固化 " + gate)
            if r and r.get("ok"):
                finalized.append(gate)
        else:
            waiting.append({"gate": gate,
                            "remaining_s": int(until - now),
                            "cooling_until": g.get("cooling_until")})
    return {"ok": True, "backend": "local_autonomy",
            "detail": "cooling_scan", "finalized": finalized,
            "waiting": waiting,
            "answer": ("冷静期扫描：已固化 %d，等待 %d"
                       % (len(finalized), len(waiting)))}

def _self_release_request_task(text):
    import json
    import re
    import time
    t = str(text or "").strip()
    if not re.search(r"自发布请求|自动发布|self\s*release", t, re.I):
        return None
    m = re.search(r"\b([0-9]+\.[0-9]+\.[0-9]+)\b", t)
    try:
        s = (_root() / "dgtf_app" / "server.py").read_text(encoding="utf-8")
        cur = re.search(r'APP_VERSION\s*=\s*"([0-9]+\.[0-9]+\.[0-9]+)"', s)
        cur = cur.group(1) if cur else ""
    except Exception:
        cur = ""
    target = m.group(1) if m else ""
    if not target and cur:
        try:
            a = [int(x) for x in cur.split(".")]
            a[2] += 1
            target = ".".join(str(x) for x in a[:3])
        except Exception:
            target = ""
    if not target:
        return {"ok": False, "backend": "local_release",
                "error": "version_missing"}
    reason = re.sub(r"^(?:自发布请求|自动发布|self\s*release)[：:\s]*", "",
                    t, flags=re.I).strip()
    reason = re.sub(r"\b[0-9]+\.[0-9]+\.[0-9]+\b", "", reason).strip()
    req = {"schema": "dgtf.self_release.request.v1",
           "version": target, "reason": reason[:500],
           "requested_by": "sa_autonomy_policy", "approved": True,
           "requested_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "force": False}
    p = _root() / "dgtf_memory" / "autonomy" / "self_release_request.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(req, ensure_ascii=False, indent=1) + "\n",
                 encoding="utf-8")
    _autonomy_audit(None, "self_release_request", req)
    return {"ok": True, "backend": "local_release",
            "detail": "self_release_queued", "version": target,
            "request": str(p.relative_to(_root())),
            "answer": ("已提交自发布请求：" + target +
                       "\n守护将执行 release→重启→健康验证；失败自动回滚。")}


def _self_release_status_task(text):
    import json
    import re
    t = str(text or "").strip()
    if not re.search(r"自发布状态|发布守护状态|self\s*release\s*status",
                     t, re.I):
        return None
    d = _root() / "dgtf_memory" / "autonomy"
    def _r(name):
        try:
            return json.loads((d / name).read_text(encoding="utf-8"))
        except Exception:
            return {}
    req = _r("self_release_request.json")
    st = _r("self_release_state.json")
    hb = _r("release_guard_heartbeat.json")
    return {"ok": True, "backend": "local_release",
            "detail": "self_release_status", "request": req,
            "state": st, "heartbeat": hb,
            "answer": ("自发布状态\n请求：" + json.dumps(req, ensure_ascii=False)[:400] +
                       "\n状态：" + json.dumps(st, ensure_ascii=False)[:500] +
                       "\n心跳：" + json.dumps(hb, ensure_ascii=False)[:300])}

def _self_release_rollback_task(text):
    import json
    import re
    import time
    t = str(text or "").strip()
    if not re.search(r"回滚自发布|回滚上一版本|rollback\s*release", t, re.I):
        return None
    m = re.search(r"\b(\d{8}_\d{6})\b", t)
    tag = m.group(1) if m else ""
    d = _root() / "dgtf_memory" / "autonomy" / "release_snapshots"
    snaps = []
    try:
        snaps = [p.name for p in sorted(d.glob("*"))
                 if p.is_dir() and (p / "MANIFEST.json").is_file()]
    except Exception:
        pass
    if not tag:
        tag = snaps[-1] if snaps else ""
    if not tag:
        return {"ok": False, "backend": "local_release",
                "error": "snapshot_not_found"}
    req = {"schema": "dgtf.self_release.request.v1",
           "action": "rollback", "snapshot": tag,
           "reason": "explicit rollback request",
           "requested_by": "sa_autonomy_policy", "approved": True,
           "requested_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "force": True}
    p = _root() / "dgtf_memory" / "autonomy" / "self_release_request.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(req, ensure_ascii=False, indent=1) + "\n",
                 encoding="utf-8")
    _autonomy_audit(None, "self_release_rollback_request", req)
    return {"ok": True, "backend": "local_release",
            "detail": "self_release_rollback_queued", "snapshot": tag,
            "available": snaps[-8:],
            "answer": ("已提交回滚请求：快照 " + tag +
                       "\n守护将恢复快照→重启→健康验证；失败保留现场。")}

def _self_release_snapshots_task(text):
    import json
    import re
    t = str(text or "").strip()
    if not re.search(r"发布快照|快照列表|release\s*snapshots", t, re.I):
        return None
    d = _root() / "dgtf_memory" / "autonomy" / "release_snapshots"
    items = []
    try:
        for p in sorted(d.glob("*"), reverse=True):
            if not p.is_dir() or not (p / "MANIFEST.json").is_file():
                continue
            try:
                m = json.loads((p / "MANIFEST.json").read_text(encoding="utf-8"))
            except Exception:
                m = {}
            ver = ""
            try:
                s = (p / "dgtf_app" / "server.py").read_text(encoding="utf-8")
                mm = re.search(r'APP_VERSION\s*=\s*"([0-9.]+)"', s)
                ver = mm.group(1) if mm else ""
            except Exception:
                pass
            items.append({"snapshot": p.name, "version": ver,
                          "files": len(m.get("files") or [])})
            if len(items) >= 30:
                break
    except Exception:
        pass
    cur = ""
    try:
        s = (_root() / "dgtf_app" / "server.py").read_text(encoding="utf-8")
        mm = re.search(r'APP_VERSION\s*=\s*"([0-9.]+)"', s)
        cur = mm.group(1) if mm else ""
    except Exception:
        pass
    return {"ok": True, "backend": "local_release",
            "detail": "release_snapshots", "current": cur,
            "snapshots": items,
            "answer": ("发布快照 " + str(len(items)) + " 个；当前 " + cur +
                       "\n" + "\n".join(
                           "- %s v%s files=%s" % (x["snapshot"], x["version"],
                                                  x["files"])
                           for x in items[:8]))}

def _self_release_diff_task(text):
    import hashlib
    import json
    import re
    import time
    t = str(text or "").strip()
    if not re.search(r"快照差异|版本差异|release\s*diff", t, re.I):
        return None
    d = _root() / "dgtf_memory" / "autonomy" / "release_snapshots"
    tags = re.findall(r"\b(\d{8}_\d{6})\b", t)
    try:
        alltags = [p.name for p in sorted(d.glob("*")) if p.is_dir()]
    except Exception:
        alltags = []
    frm = tags[0] if len(tags) > 0 else (alltags[-1] if alltags else "")
    to = tags[1] if len(tags) > 1 else ""
    if not frm:
        return {"ok": False, "backend": "local_release",
                "error": "snapshot_not_found"}
    def _tree(base):
        out = {}
        for rel in ("dgtf_app/server.py", "README.md", "CHANGELOG.md",
                    "docs/app_version_latest.json"):
            p = (base / rel) if base is not None else (_root() / rel)
            if p.is_file():
                try:
                    b = p.read_bytes()
                    out[rel] = {"sha": hashlib.sha256(b).hexdigest()[:16],
                                "bytes": len(b)}
                except Exception:
                    pass
        return out
    a = _tree(d / frm)
    b = _tree(d / to) if to else _tree(None)
    changes = []
    for rel in sorted(set(a) | set(b)):
        if rel not in a:
            changes.append({"path": rel, "change": "added"})
        elif rel not in b:
            changes.append({"path": rel, "change": "removed"})
        elif a[rel]["sha"] != b[rel]["sha"]:
            changes.append({"path": rel, "change": "modified",
                            "from_bytes": a[rel]["bytes"],
                            "to_bytes": b[rel]["bytes"]})
    import difflib
    patches = {}
    for ch in changes:
        if ch.get("change") != "modified":
            continue
        rel = ch["path"]
        pa = d / frm / rel
        pb = (d / to / rel) if to else (_root() / rel)
        try:
            ta = pa.read_text(encoding="utf-8", errors="replace").splitlines()
            tb = pb.read_text(encoding="utf-8", errors="replace").splitlines()
            diff = list(difflib.unified_diff(
                ta, tb, fromfile=frm + "/" + rel, tofile=(to or "current") + "/" + rel,
                lineterm="", n=2))
            patches[rel] = "\n".join(diff[:240])
        except Exception:
            pass
    out = {"schema": "dgtf.self_release.diff.v1", "from": frm,
           "to": to or "current", "changes": changes, "patches": patches}
    ev = _root() / "docs" / "reports"
    ev.mkdir(parents=True, exist_ok=True)
    fp = ev / ("release_diff_" + frm + "_" + (to or "current") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    return {"ok": True, "backend": "local_release",
            "detail": "release_diff", "diff": out,
            "evidence": str(fp.relative_to(_root())),
            "answer": ("快照差异 " + frm + " → " + (to or "current") +
                       "：%d 个文件变化\n" % len(changes) +
                       "\n".join("- %s %s" % (x["change"], x["path"])
                                 for x in changes[:12]))}


def _self_release_history_task(text):
    import json
    import re
    t = str(text or "").strip()
    if not re.search(r"发布历史|自发布历史|release\s*history", t, re.I):
        return None
    d = _root() / "dgtf_memory" / "autonomy"
    rows = []
    rec = d / "self_release_receipts"
    try:
        for p in sorted(rec.glob("*.json"), reverse=True)[:30]:
            try:
                o = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            rq = o.get("request") or {}
            rs = o.get("result") or {}
            rows.append({"ts": rq.get("finished_at") or rq.get("released_at")
                         or p.stem,
                         "action": rq.get("action") or "release",
                         "target": rs.get("target") or rq.get("version") or "",
                         "snapshot": rs.get("snapshot") or rq.get("snapshot") or "",
                         "ok": bool(rs.get("ok"))})
    except Exception:
        pass
    try:
        st = json.loads((d / "self_release_state.json").read_text(
            encoding="utf-8"))
    except Exception:
        st = {}
    groups = {}
    for x in rows:
        groups.setdefault(str(x.get("target") or "?"), []).append(x)
    grouped = [{"version": v, "count": len(g), "items": g}
               for v, g in groups.items()]
    return {"ok": True, "backend": "local_release",
            "detail": "release_history", "history": rows,
            "groups": grouped, "state": st,
            "answer": ("发布历史 %d 条；最近状态 %s %s" % (
                len(rows), st.get("last_result"), st.get("last_target")) +
                "\n" + "\n".join(
                    "- %s %s v%s %s" % (x["ts"], x["action"], x["target"],
                                        "OK" if x["ok"] else "FAIL")
                    for x in rows[:10]))}

def _self_release_policy_task(text):
    import json
    import re
    t = str(text or "").strip()
    if not re.search(r"自发布策略|发布策略|release\s*policy", t, re.I):
        return None
    mode = ""
    for m in ("auto", "approval", "disabled"):
        if re.search(r"\b" + m + r"\b", t, re.I):
            mode = m
            break
    p = _root() / "dgtf_memory" / "autonomy_policy.json"
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        d = {}
    if mode:
        d["self_release_mode"] = mode
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n",
                     encoding="utf-8")
        _autonomy_audit(None, "self_release_policy", {"mode": mode})
    return {"ok": True, "backend": "local_release",
            "detail": "self_release_policy",
            "mode": d.get("self_release_mode") or "auto",
            "answer": "自发布策略：" + str(d.get("self_release_mode") or "auto")}


def _self_release_drill_task(text):
    import json
    import re
    import shutil
    import time
    t = str(text or "").strip()
    if not re.search(r"回滚演练|回滚沙箱|rollback\s*drill", t, re.I):
        return None
    d = _root() / "dgtf_memory" / "autonomy" / "release_snapshots"
    tags = re.findall(r"\b(\d{8}_\d{6})\b", t)
    try:
        alltags = [x.name for x in sorted(d.glob("*")) if x.is_dir()]
    except Exception:
        alltags = []
    tag = tags[0] if tags else (alltags[-1] if alltags else "")
    if not tag:
        return {"ok": False, "backend": "local_release",
                "error": "snapshot_not_found"}
    src = d / tag
    if not (src / "MANIFEST.json").is_file():
        return {"ok": False, "backend": "local_release",
                "error": "snapshot_invalid", "snapshot": tag}
    dst = _root() / "dgtf_memory" / "autonomy" / "rollback_drills" / time.strftime("%Y%m%d_%H%M%S")
    dst.mkdir(parents=True, exist_ok=True)
    copied = []
    for rel in ("dgtf_app/server.py", "README.md", "CHANGELOG.md",
                "docs/app_version_latest.json"):
        s = src / rel
        if not s.is_file():
            continue
        x = dst / rel
        x.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(s, x)
        copied.append(rel)
    compile_ok = None
    sp = dst / "dgtf_app" / "server.py"
    if sp.is_file():
        import subprocess
        cp = subprocess.run([__import__("sys").executable, "-m", "py_compile",
                             str(sp)], capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=60)
        compile_ok = cp.returncode == 0
    def _ver(path):
        try:
            s = path.read_text(encoding="utf-8")
            mm = re.search(r'APP_VERSION\s*=\s*"([0-9.]+)"', s)
            return mm.group(1) if mm else ""
        except Exception:
            return ""
    cur_ver = _ver(_root() / "dgtf_app" / "server.py")
    snap_ver = _ver(src / "dgtf_app" / "server.py")
    would_change = []
    for rel in copied:
        try:
            a = (_root() / rel).read_bytes()
            b = (dst / rel).read_bytes()
            if a != b:
                would_change.append(rel)
        except Exception:
            would_change.append(rel)
    out = {"schema": "dgtf.self_release.rollback_drill.v1",
           "snapshot": tag, "copied": copied, "compile_ok": compile_ok,
           "current_version": cur_ver, "snapshot_version": snap_ver,
           "would_change": would_change, "production_touched": False}
    _autonomy_audit(None, "rollback_drill", out)
    return {"ok": bool(compile_ok), "backend": "local_release",
            "detail": "rollback_drill", "drill": out,
            "answer": ("回滚演练（未触碰生产）：快照 " + tag +
                       "，复制 %d 文件，py_compile=%s" % (len(copied), compile_ok))}

def _self_release_policy_history_task(text):
    import json
    import re
    t = str(text or "").strip()
    if not re.search(r"发布策略历史|策略审计|release\s*policy\s*history",
                     t, re.I):
        return None
    d = _root() / "dgtf_memory" / "autonomy"
    rows = []
    try:
        for ln in (d / "auto_decisions.jsonl").read_text(
                encoding="utf-8").splitlines():
            try:
                x = json.loads(ln)
            except Exception:
                continue
            if x.get("event") == "self_release_policy":
                rows.append({"ts": x.get("ts"),
                             "mode": (x.get("data") or {}).get("mode")})
    except Exception:
        pass
    cur = "auto"
    try:
        pol = json.loads((_root() / "dgtf_memory" /
                          "autonomy_policy.json").read_text(encoding="utf-8"))
        cur = str(pol.get("self_release_mode") or "auto")
    except Exception:
        pass
    return {"ok": True, "backend": "local_release",
            "detail": "release_policy_history", "current": cur,
            "history": rows[-30:],
            "answer": ("自发布策略审计 %d 条；当前 %s" % (len(rows), cur) +
                       "\n" + "\n".join(
                           "- %s %s" % (x["ts"], x["mode"])
                           for x in rows[-10:]))}

def _project_memory_task(text):
    import re
    t = str(text or "").strip()
    if not re.search(r"项目记忆|项目记忆检索|project\s*memory", t, re.I):
        return None
    q = re.sub(r"^(?:项目记忆检索|项目记忆|project\s*memory)[：:\s]*", "",
               t, flags=re.I).strip()
    try:
        from dgtf_engine.sa import project_memory as _pm
        r = _pm.query_projects(_root(), q, limit=10)
    except Exception as exc:
        return {"ok": False, "backend": "local_memory",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
    lines = ["项目记忆：" + (q or "全部") + "（%d）" % r["count"]]
    for x in r.get("projects") or []:
        lines.append("- %s [%s] tasks=%s signed=%s stale=%s" % (
            x.get("name"), x.get("status"), x.get("tasks"),
            x.get("final_signed"), x.get("stale_days")))
    return {"ok": True, "backend": "local_memory",
            "detail": "project_memory", "query": q,
            "projects": r.get("projects") or [],
            "answer": "\n".join(lines)[:5000]}


def _proactive_scan_task(text):
    import re
    t = str(text or "").strip()
    if not re.search(r"主动巡检|主动提案|proactive\s*(scan|proposal)", t, re.I):
        return None
    try:
        from dgtf_engine.sa import project_memory as _pm
        r = _pm.proactive_scan(_root())
    except Exception as exc:
        return {"ok": False, "backend": "local_proactive",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
    lines = ["主动提案 %d 条" % r.get("count", 0)]
    for x in (r.get("proposals") or [])[:12]:
        lines.append("- [%s] %s：%s → %s" % (
            x.get("priority"), x.get("project"), x.get("reason"),
            x.get("action")))
    return {"ok": True, "backend": "local_proactive",
            "detail": "proactive_scan", "count": r.get("count"),
            "proposals": r.get("proposals") or [],
            "answer": "\n".join(lines)[:5000]}

def _portfolio_task(text):
    import re
    t = str(text or "").strip()
    if not re.search(r"项目组合|组合健康|portfolio", t, re.I):
        return None
    try:
        from dgtf_engine.sa import project_memory as _pm
        d = _pm.portfolio(_root())
    except Exception as exc:
        return {"ok": False, "backend": "local_portfolio",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
    return {"ok": True, "backend": "local_portfolio",
            "detail": "portfolio", "portfolio": d,
            "answer": ("项目组合健康分 %.1f / %d 项目；完成 %d，失败 %d\n" % (
                d.get("overall", 0), d.get("count", 0),
                d.get("completed", 0), d.get("failed", 0)) +
                "\n".join("- %s %.1f %s" % (x["project"], x["score"],
                                             ",".join(x.get("reasons") or []))
                          for x in (d.get("attention") or [])[:10]))}


def _template_index_task(text):
    import re
    t = str(text or "").strip()
    if not re.search(r"模板复用|模板索引|template\s*(reuse|index)", t, re.I):
        return None
    try:
        from dgtf_engine.sa import project_memory as _pm
        d = _pm.template_index(_root())
    except Exception as exc:
        return {"ok": False, "backend": "local_templates",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
    return {"ok": True, "backend": "local_templates",
            "detail": "template_index", "patterns": d.get("patterns") or [],
            "answer": ("模板复用索引：\n" + "\n".join(
                "- %s ×%d：%s" % (x["pattern"], x["count"], x["reuse"])
                for x in (d.get("patterns") or [])))}


def _sa_daily_brief_task(text):
    import json
    import re
    import time
    t = str(text or "").strip()
    if not re.search(r"SA\s*日报|今日简报|daily\s*brief|每日简报", t, re.I):
        return None
    try:
        from dgtf_engine.sa import project_memory as _pm
        pm = _pm.portfolio(_root())
        pp = _pm.proactive_scan(_root())
        ti = _pm.template_index(_root())
    except Exception as exc:
        return {"ok": False, "backend": "local_brief",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
    rel = {}
    try:
        rel = json.loads((_root() / "dgtf_memory" / "autonomy" /
                          "self_release_state.json").read_text(encoding="utf-8"))
    except Exception:
        pass
    eco = {}
    try:
        eco = json.loads((_root() / "docs" / "ECOSYSTEM_GRAPH.json").read_text(
            encoding="utf-8"))
    except Exception:
        pass
    bal = eco.get("balance") or {}
    lines = ["# SA 日报 " + time.strftime("%Y-%m-%d"), "",
             "## 组合", "- 健康分：%s / %d 项目" % (
                 pm.get("overall"), pm.get("count")),
             "- 完成：%s，失败：%s" % (pm.get("completed"), pm.get("failed")),
             "", "## 需要关注"]
    for x in (pm.get("attention") or [])[:8]:
        lines.append("- %s %.1f %s" % (x["project"], x["score"],
                                        x.get("reasons")))
    lines += ["", "## 主动提案（按评分）"]
    _props = sorted(pp.get("proposals") or [],
                    key=lambda x: -int(x.get("score") or 0))
    for x in _props[:10]:
        lines.append("- [%s/%s] %s：%s" % (x.get("priority"),
                                          x.get("score"), x.get("project"),
                                          x.get("reason")))
    lines += ["", "## 今日三件事"]
    for i, x in enumerate(_props[:3], 1):
        lines.append("%d. %s：%s → %s" % (i, x.get("project"),
                                         x.get("reason"), x.get("action")))
    lines += ["", "## 自发布", "- 最近：%s %s" % (
        rel.get("last_result"), rel.get("last_target")),
              "", "## 生态", "- 状态：%s 分数：%s" % (
                  bal.get("status"), bal.get("score")),
              "", "## 模板复用"]
    for x in (ti.get("patterns") or []):
        lines.append("- %s ×%d" % (x["pattern"], x["count"]))
    md = "\n".join(lines) + "\n"
    fp = _root() / "docs" / "reports" / ("sa_daily_" + time.strftime("%Y%m%d") + ".md")
    fp.parent.mkdir(parents=True, exist_ok=True)
    fp.write_text(md, encoding="utf-8")
    return {"ok": True, "backend": "local_brief", "detail": "sa_daily_brief",
            "portfolio": pm, "proposals": pp.get("proposals") or [],
            "evidence": str(fp.relative_to(_root())),
            "answer": md[:5000]}


def _proposal_execute_task(text):
    import json
    import re
    t = str(text or "").strip()
    if not re.search(r"提案执行|执行低风险提案|proposal\s*execute", t, re.I):
        return None
    fp = _root() / "dgtf_memory" / "autonomy" / "proactive_proposals.json"
    try:
        d = json.loads(fp.read_text(encoding="utf-8"))
    except Exception:
        return {"ok": False, "backend": "local_proposals",
                "error": "proposals_missing"}
    allow = ("生态修复", "冷静期扫描", "生态体检", "项目体检")
    executed = []
    skipped = []
    for p in d.get("proposals") or []:
        act = str(p.get("action") or "")
        if p.get("executed"):
            continue
        cmd = next((x for x in allow if act.startswith(x)), "")
        if not cmd:
            skipped.append({"project": p.get("project"), "action": act})
            continue
        try:
            r = try_local_task(cmd)
            p["executed"] = bool(r and r.get("ok"))
            p["executed_at"] = __import__("time").strftime("%Y-%m-%dT%H:%M:%S")
            executed.append({"command": cmd, "ok": p["executed"]})
        except Exception as exc:
            executed.append({"command": cmd, "ok": False,
                             "error": str(exc)[:200]})
    fp.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    _autonomy_audit(None, "proposal_execute",
                    {"executed": executed, "skipped": len(skipped)})
    return {"ok": True, "backend": "local_proposals",
            "detail": "proposal_execute", "executed": executed,
            "skipped": skipped[:20],
            "answer": ("低风险提案执行：%d 条执行，%d 条保留人工/待处理" % (
                len(executed), len(skipped)))}

def _portfolio_history_task(text):
    import re
    t = str(text or "").strip()
    if not re.search(r"组合趋势|组合历史|portfolio\s*(history|trend)", t, re.I):
        return None
    try:
        from dgtf_engine.sa import project_memory as _pm
        d = _pm.portfolio(_root())
    except Exception as exc:
        return {"ok": False, "backend": "local_portfolio",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
    hist = d.get("history") or []
    return {"ok": True, "backend": "local_portfolio",
            "detail": "portfolio_history", "history": hist,
            "answer": ("组合趋势 " + str(len(hist)) + " 天\n" +
                       "\n".join("- %s %.1f（%s 项目）" % (
                           x.get("date"), x.get("overall", 0), x.get("count"))
                           for x in hist[-15:]))}


def _template_scaffold_task(text):
    import re
    t = str(text or "").strip()
    if not re.search(r"模板新建|从模板新建|scaffold\s*from\s*template", t, re.I):
        return None
    m = re.search(r"(?:[：:]\s*|\s+)([A-Za-z0-9_-]+)", t)
    if not m:
        return {"ok": False, "backend": "local_templates",
                "error": "project_name_missing"}
    name = m.group(1)
    _tl = t.lower()
    kind = ("combo" if ("fullstack" in _tl or "combo" in _tl or "全栈" in t)
            else ("python" if "python" in _tl else "vite"))
    mc = re.search(r"--with\s+([A-Za-z0-9_,-]+)", t)
    comps = [x for x in (mc.group(1).split(",") if mc else []) if x]
    try:
        from dgtf_engine.sa import project_memory as _pm
        r = _pm.scaffold_from_template(_root(), name, kind, comps)
    except Exception as exc:
        return {"ok": False, "backend": "local_templates",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
    return {"ok": bool(r.get("ok")), "backend": "local_templates",
            "detail": "template_scaffold", "result": r,
            "answer": ("模板新建：" + name + "（" + kind + "）\\n" +
                       "路径：" + str(r.get("path")) +
                       "\\n来源：" + str(r.get("source")) +
                       "\\n文件：" + str(r.get("files")) +
                       "\\n扩展：" + str(r.get("extras")) + "\\n组件：" + str(comps))}


def _proposal_policy_task(text):
    import json
    import re
    t = str(text or "").strip()
    if not re.search(r"低风险自动执行|提案策略|proposal\s*policy", t, re.I):
        return None
    on = bool(re.search(r"\bon\b|enable|开启|打开", t, re.I))
    off = bool(re.search(r"\boff\b|disable|关闭|停止", t, re.I))
    p = _root() / "dgtf_memory" / "autonomy_policy.json"
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        d = {}
    if on and not off:
        d["auto_execute_low_risk"] = True
    elif off:
        d["auto_execute_low_risk"] = False
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n",
                 encoding="utf-8")
    _autonomy_audit(None, "proposal_policy",
                    {"auto_execute_low_risk": bool(d.get("auto_execute_low_risk"))})
    return {"ok": True, "backend": "local_proposals",
            "detail": "proposal_policy",
            "auto_execute_low_risk": bool(d.get("auto_execute_low_risk")),
            "answer": ("低风险提案自动执行：" +
                       ("on" if d.get("auto_execute_low_risk") else "off"))}

def _project_check_task(text):
    import json
    import re
    t = str(text or "").strip()
    if not re.search(r"项目体检|project\s*check", t, re.I):
        return None
    m = re.search(r"(?:项目体检|project\s*check)[：:\s]*(.+)$", t, re.I)
    target = (m.group(1).strip() if m else "").strip().rstrip("。，,;；")
    proj = None
    try:
        if target:
            p = _safe_path(target)
            if p and p.is_dir():
                proj = p
            else:
                p = _root() / "projects" / target
                if p.is_dir():
                    proj = p
    except Exception:
        proj = None
    if proj is None:
        return {"ok": False, "backend": "local_project",
                "error": "project_not_found"}
    checks = []
    for rel in ("README.md", "docs/PRODUCT_SPEC.md", "docs/ARCHITECTURE.md",
                "docs/ACCEPTANCE.json", "docs/TASKS.json"):
        checks.append({"item": rel, "ok": (proj / rel).is_file()})
    checks.append({"item": "baseline_approved",
                   "ok": (proj / "docs" / "BASELINE_APPROVED.json").is_file()})
    try:
        tasks = json.loads((proj / "docs" / "TASKS.json").read_text(
            encoding="utf-8"))
        failed = sum(1 for x in (tasks.get("tasks") or [])
                     if x.get("status") == "failed")
    except Exception:
        failed = 0
    checks.append({"item": "no_failed_tasks", "ok": failed == 0,
                   "detail": failed})
    ok = all(x.get("ok") for x in checks)
    return {"ok": ok, "backend": "local_project", "detail": "project_check",
            "project": proj.name, "checks": checks,
            "answer": ("项目体检 " + proj.name + "：" +
                       ("PASS" if ok else "FAIL") + "\n" +
                       "\n".join("- %s %s" % (x["item"], x.get("ok"))
                                 for x in checks))}

def _daily_brief_time_task(text):
    import json
    import re
    t = str(text or "").strip()
    if not re.search(r"日报时间|daily\s*brief\s*time", t, re.I):
        return None
    m = re.search(r"\b([0-2]\d:[0-5]\d)\b", t)
    p = _root() / "dgtf_memory" / "autonomy_policy.json"
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        d = {}
    if m:
        d["daily_brief_at"] = m.group(1)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n",
                     encoding="utf-8")
        _autonomy_audit(None, "daily_brief_time", {"at": m.group(1)})
    return {"ok": True, "backend": "local_partner",
            "detail": "daily_brief_time",
            "at": d.get("daily_brief_at") or "00:00",
            "answer": "SA 日报时间：" + str(d.get("daily_brief_at") or "00:00")}

def _today_three_task(text):
    import json
    import re
    t = str(text or "").strip()
    if not re.search(r"今日三件事|今天做什么|today\s*(top\s*)?3", t, re.I):
        return None
    fp = _root() / "dgtf_memory" / "autonomy" / "proactive_proposals.json"
    try:
        d = json.loads(fp.read_text(encoding="utf-8"))
    except Exception:
        return {"ok": False, "backend": "local_partner",
                "error": "proposals_missing"}
    props = sorted(d.get("proposals") or [],
                   key=lambda x: -int(x.get("score") or 0))[:3]
    lines = ["今日三件事"]
    for i, x in enumerate(props, 1):
        lines.append("%d. [%s] %s：%s → %s" % (
            i, x.get("priority"), x.get("project"), x.get("reason"),
            x.get("action")))
    return {"ok": True, "backend": "local_partner",
            "detail": "today_three", "items": props,
            "answer": "\n".join(lines)[:3000]}

def _today_three_execute_task(text):
    import json
    import re
    import time
    t = str(text or "").strip()
    if not re.search(r"一键三件事|执行今日三件事|execute\s*today\s*3", t, re.I):
        return None
    fp = _root() / "dgtf_memory" / "autonomy" / "proactive_proposals.json"
    try:
        d = json.loads(fp.read_text(encoding="utf-8"))
    except Exception:
        return {"ok": False, "backend": "local_partner",
                "error": "proposals_missing"}
    allow = ("生态修复", "冷静期扫描", "生态体检", "项目体检")
    top = sorted(d.get("proposals") or [],
                 key=lambda x: -int(x.get("score") or 0))[:3]
    executed = []
    skipped = []
    for p in top:
        act = str(p.get("action") or "")
        cmd = next((x for x in allow if act.startswith(x)), "")
        if not cmd:
            skipped.append({"project": p.get("project"), "action": act})
            continue
        try:
            r = try_local_task(cmd)
            p["executed"] = bool(r and r.get("ok"))
            p["executed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            executed.append({"command": cmd, "ok": p["executed"]})
        except Exception as exc:
            executed.append({"command": cmd, "ok": False,
                             "error": str(exc)[:200]})
    fp.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    _autonomy_audit(None, "today_three_execute",
                    {"executed": executed, "skipped": skipped})
    return {"ok": True, "backend": "local_partner",
            "detail": "today_three_execute", "executed": executed,
            "skipped": skipped,
            "answer": ("今日三件事执行：%d 条执行，%d 条保留人工" % (
                len(executed), len(skipped)))}


def _daily_brief_push_task(text):
    import json
    import os as _os
    import re
    import time
    t = str(text or "").strip()
    if not re.search(r"日报推送|推送日报|push\s*daily\s*brief", t, re.I):
        return None
    d = _root() / "docs" / "reports"
    fp = d / ("sa_daily_" + time.strftime("%Y%m%d") + ".md")
    if not fp.is_file():
        r = _sa_daily_brief_task("SA 日报")
        if not (r and r.get("ok")):
            return {"ok": False, "backend": "local_partner",
                    "error": "daily_brief_failed"}
    body = fp.read_text(encoding="utf-8", errors="replace")
    rec = {"outbox_id": int(time.time() * 1000), "ticket_id": "sa-daily-" + time.strftime("%Y%m%d"),
           "kind": "brief", "channel": "file",
           "payload": {"status": "done", "final": body[:3000]},
           "delivered_at": time.time()}
    out = _root() / "dgtf_memory" / "agent_console" / "outbox_delivery.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    pushed = {"file": True, "webhook": False}
    hook = (_os.environ.get("DGTF_PUSH_WEBHOOK") or
            _os.environ.get("FEISHU_WEBHOOK_URL") or "").strip()
    if hook:
        try:
            import urllib.request
            payload = json.dumps({"msg_type": "text",
                                  "content": {"text": body[:3000]}}).encode()
            req = urllib.request.Request(hook, data=payload,
                                         headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=10).read()
            pushed["webhook"] = True
        except Exception as exc:
            pushed["webhook_error"] = "%s: %s" % (type(exc).__name__,
                                                   str(exc)[:160])
    _autonomy_audit(None, "daily_brief_push", pushed)
    return {"ok": True, "backend": "local_partner",
            "detail": "daily_brief_push", "pushed": pushed,
            "answer": ("日报推送：file=%s webhook=%s" % (
                pushed["file"], pushed["webhook"]))}


def _trend_repair_task(text):
    import re
    t = str(text or "").strip()
    if not re.search(r"趋势修复|异常修复|trend\s*repair", t, re.I):
        return None
    try:
        from dgtf_engine.sa import project_memory as _pm
        port = _pm.portfolio(_root())
    except Exception as exc:
        return {"ok": False, "backend": "local_portfolio",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
    alerts = port.get("alerts") or []
    actions = []
    if alerts:
        try:
            r = try_local_task("生态修复")
            actions.append({"command": "生态修复", "ok": bool(r and r.get("ok"))})
        except Exception as exc:
            actions.append({"command": "生态修复", "ok": False,
                            "error": str(exc)[:200]})
        for x in (port.get("attention") or [])[:3]:
            try:
                r = try_local_task("项目体检 projects/" + str(x.get("project")))
                actions.append({"command": "项目体检 " + str(x.get("project")),
                                "ok": bool(r and r.get("ok"))})
            except Exception:
                pass
    _autonomy_audit(None, "trend_repair",
                    {"alerts": alerts, "actions": actions})
    return {"ok": True, "backend": "local_portfolio",
            "detail": "trend_repair", "alerts": alerts,
            "actions": actions,
            "answer": ("趋势异常 %d 条；已执行 %d 个安全修复" % (
                len(alerts), len(actions)))}


def _template_delivery_task(text):
    import json
    import re
    import time
    t = str(text or "").strip()
    if not re.search(r"模板交付|template\s*delivery", t, re.I):
        return None
    m = re.search(r"(?:[：:]\s*|\s+)([A-Za-z0-9_-]+)", t)
    if not m:
        return {"ok": False, "backend": "local_templates",
                "error": "project_name_missing"}
    name = m.group(1)
    kind = ("combo" if ("fullstack" in t.lower() or "combo" in t.lower())
            else ("python" if "python" in t.lower() else "vite"))
    sr = _template_scaffold_task("模板新建 " + name + " " +
                                 ("fullstack" if kind == "combo" else kind))
    if not (sr and sr.get("ok")):
        return {"ok": False, "backend": "local_templates",
                "error": "scaffold_failed", "detail": sr}
    proj = _root() / "projects" / name
    (proj / "docs").mkdir(parents=True, exist_ok=True)
    if not (proj / "docs" / "PRODUCT_SPEC.md").is_file():
        (proj / "docs" / "PRODUCT_SPEC.md").write_text(
            "# " + name + "\n\n由模板自动交付。\n\n技术栈：React + API\n",
            encoding="utf-8")
    if not (proj / "docs" / "ARCHITECTURE.md").is_file():
        (proj / "docs" / "ARCHITECTURE.md").write_text(
            "# " + name + " 架构\n\n- 前端\n- API\n- 测试\n", encoding="utf-8")
    if not (proj / "docs" / "ACCEPTANCE.json").is_file():
        (proj / "docs" / "ACCEPTANCE.json").write_text(json.dumps({
            "schema": "dgtf.product.acceptance.v1", "product": name,
            "criteria": []}), encoding="utf-8")
    if not (proj / "docs" / "TASKS.json").is_file():
        (proj / "docs" / "TASKS.json").write_text(json.dumps({
            "baseline_status": "baseline_auto_approved",
            "tasks": [
                {"id": "T1", "title": "实现首页", "type": "implement",
                 "target": "src/App.tsx", "status": "pending"},
                {"id": "T2", "title": "实现 API", "type": "implement",
                 "target": "api/server.py", "status": "pending"},
                {"id": "T3", "title": "测试", "type": "test",
                 "target": "tests", "status": "pending"}]}, ensure_ascii=False,
            indent=1), encoding="utf-8")
    (proj / "docs" / "BASELINE_APPROVED.json").write_text(json.dumps({
        "schema": "dgtf.product.baseline_approved.v1", "product": name,
        "auto_approved": True, "approved_by": "template_delivery"},
        ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        dr = try_local_task("自主交付 projects/" + name)
    except Exception as exc:
        return {"ok": False, "backend": "local_templates",
                "error": "delivery_error", "detail": str(exc)[:300]}
    return {"ok": bool(dr and dr.get("ok")), "backend": "local_templates",
            "detail": "template_delivery", "scaffold": sr,
            "delivery": dr,
            "answer": ("模板交付 " + name + "：" +
                       ("PASS" if dr and dr.get("ok") else "FAIL"))}

def _agent_loop_task(text, session_id="", verify=False):
    import re
    t = str(text or "").strip()
    if not re.search(r"通用代理|工具循环|agent\s*loop", t, re.I):
        return None
    q = re.sub(r"^(?:通用代理|工具循环|agent\s*loop)[：:\s]*", "", t,
               flags=re.I).strip()
    if not q:
        return {"ok": False, "backend": "local_agent",
                "error": "question_missing"}
    try:
        from dgtf_engine.sa import agent_loop
        r = agent_loop.run(q, max_steps=5, session_id=session_id, verify=verify)
    except Exception as exc:
        return {"ok": False, "backend": "local_agent",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
    return {"ok": bool(r.get("ok")), "backend": "local_agent",
            "detail": "tool_loop", "steps": r.get("steps") or [],
            "step_count": r.get("step_count"),
            "answer_short": r.get("answer_short") or "",
            "answer": str(r.get("answer") or r.get("error") or "")[:8000]}

def _agent_sessions_task(text):
    import re
    t = str(text or "").strip()
    if not re.search(r"Agent\s*会话|会话记忆|agent\s*sessions", t, re.I):
        return None
    try:
        from dgtf_engine.sa import agent_loop
        rows = agent_loop.list_sessions(10)
    except Exception as exc:
        return {"ok": False, "backend": "local_agent",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
    lines = ["Agent 会话记忆 %d 条" % len(rows)]
    for x in rows:
        lines.append("- %s turns=%s q=%s" % (x.get("session"), x.get("turns"),
                                            str(x.get("last_q"))[:60]))
    return {"ok": True, "backend": "local_agent",
            "detail": "agent_sessions", "sessions": rows,
            "answer": "\n".join(lines)[:3000]}

def _long_task_task(text):
    import hashlib
    import re
    import time
    t = str(text or "").strip()
    if re.search(r"长任务状态|恢复长任务|long\s*task\s*status", t, re.I):
        m = re.search(r"([A-Za-z0-9_-]{4,32})", t)
        if not m:
            return {"ok": False, "backend": "local_agent",
                    "error": "task_id_missing"}
        tid = m.group(1)
        try:
            from dgtf_engine.sa import agent_loop
            if re.search(r"恢复", t):
                r = agent_loop.resume_task(tid, max_steps=8)
            else:
                r = agent_loop.task_status(tid)
        except Exception as exc:
            return {"ok": False, "backend": "local_agent",
                    "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
        _tk = r.get("task") or {}
        _txt = (r.get("answer") or _tk.get("answer") or
                r.get("status") or _tk.get("status") or r.get("error") or "")
        return {"ok": bool(r.get("ok")), "backend": "local_agent",
                "detail": "long_task_status", "task_id": tid,
                "task": r.get("task") or r,
                "answer": ("长任务 " + tid + "：" + str(_txt))[:1500]}
    if not re.search(r"长任务|long\s*task", t, re.I):
        return None
    q = re.sub(r"^(?:长任务|long\s*task)[：:\s]*", "", t, flags=re.I).strip()
    if not q:
        return {"ok": False, "backend": "local_agent",
                "error": "question_missing"}
    tid = hashlib.sha1((q + str(time.time())).encode()).hexdigest()[:12]
    try:
        from dgtf_engine.sa import agent_loop
        r = agent_loop.run(q, max_steps=8,
                           session_id="long-" + tid, task_id=tid)
    except Exception as exc:
        return {"ok": False, "backend": "local_agent",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
    return {"ok": bool(r.get("ok")), "backend": "local_agent",
            "detail": "long_task", "task_id": tid,
            "steps": r.get("steps") or [],
            "answer": ("长任务 " + tid + "\n" + str(r.get("answer") or
                       r.get("error") or ""))[:5000]}

def _routing_stats_task(text):
    import json
    import re
    import sqlite3
    import time
    t = str(text or "").strip()
    if not re.search(r"路由统计|routing\s*stats|自动路由成功率", t, re.I):
        return None
    db = _root() / "dgtf_memory" / "agent_console" / "sessions_unified.sqlite3"
    counts = {}
    status_counts = {}
    executor_status = {}
    total = 0
    try:
        con = sqlite3.connect(str(db))
        since = time.time() - 7 * 86400
        rows = con.execute(
            "select history from sessions where updated_at >= ?",
            (since,)).fetchall()
        for (h,) in rows:
            try:
                for e in json.loads(h or "[]"):
                    ex = str(e.get("executor") or "unknown")
                    stt = str(e.get("status") or "unknown")
                    counts[ex] = counts.get(ex, 0) + 1
                    status_counts[stt] = status_counts.get(stt, 0) + 1
                    executor_status.setdefault(ex, {})
                    executor_status[ex][stt] = executor_status[ex].get(stt, 0) + 1
                    total += 1
            except Exception:
                pass
        con.close()
    except Exception as exc:
        return {"ok": False, "backend": "local_stats",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
    pct = {k: round(100.0 * v / max(1, total), 1) for k, v in counts.items()}
    quality = {}
    for ex, sts in (executor_status or {}).items():
        tt = sum(int(v) for v in sts.values())
        done = int((sts or {}).get("done") or 0)
        err = int((sts or {}).get("error") or 0)
        quality[ex] = {"total": tt, "done": done, "error": err,
                       "success_pct": round(100.0 * done / max(1, done + err), 1)}
    return {"ok": True, "backend": "local_stats",
            "detail": "routing_stats", "window_days": 7,
            "total": total, "counts": counts, "pct": pct,
            "status_counts": status_counts,
            "executor_status": executor_status,
            "quality": quality,
            "answer": ("近 7 天路由统计：总计 %d\n" % total +
                       "\n".join("- %s: %d (%.1f%%)" % (k, v, pct[k])
                                 for k, v in sorted(counts.items(),
                                                    key=lambda x: -x[1])))}

def _agent_audit_task(text):
    import re
    t = str(text or "").strip()
    if not re.search(r"Agent\s*审计|agent\s*audit|工具审计", t, re.I):
        return None
    try:
        from dgtf_engine.sa import agent_loop
        rows = agent_loop.list_audit(50)
    except Exception as exc:
        return {"ok": False, "backend": "local_agent",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
    tools = [x for x in rows if x.get("event") == "tool"]
    return {"ok": True, "backend": "local_agent",
            "detail": "agent_audit", "count": len(rows),
            "tool_calls": len(tools), "rows": rows,
            "answer": ("Agent 审计 %d 条，工具调用 %d 条\n" % (
                len(rows), len(tools)) +
                "\n".join("- %s %s ok=%s" % (x.get("tool"), x.get("error"),
                                             x.get("ok"))
                          for x in tools[-10:]))}

def _tool_catalog_task(text):
    import re
    t = str(text or "").strip()
    if not re.search(r"工具清单|tool\s*catalog|工具注册表", t, re.I):
        return None
    try:
        from dgtf_engine.sa import agent_loop
        rows = agent_loop.tool_catalog()
    except Exception as exc:
        return {"ok": False, "backend": "local_agent",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
    by = {}
    for x in rows:
        by.setdefault(x.get("safety"), []).append(x.get("name"))
    return {"ok": True, "backend": "local_agent",
            "detail": "tool_catalog", "count": len(rows), "tools": rows,
            "by_safety": by,
            "answer": ("工具 %d 个\n" % len(rows) +
                       "\n".join("- %s: %s" % (k, ", ".join(v))
                                 for k, v in sorted(by.items())))}

def _engineering_task(text, session_id="", test_path="", max_steps=16):
    import re as _re
    from pathlib import Path as _P
    import shutil as _sh
    import time as _tm
    t = str(text or "").strip()
    m = _re.match(r"^(?:工程任务|工程修复|沙箱编程)[：:\s]*(.*)$", t, _re.S)
    if not m:
        return None
    prompt = m.group(1).strip()
    if not prompt:
        return {"ok": False, "backend": "local_agent",
                "error": "empty_engineering_prompt"}
    try:
        from dgtf_engine.sa import agent_loop
    except Exception as exc:
        return {"ok": False, "backend": "local_agent",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:300])}
    before_ok = None
    if test_path:
        try:
            before_ok = bool(agent_loop._exec_tool(
                "run_tests", {"path": test_path}).get("ok"))
        except Exception:
            before_ok = None
    _root = _P(__file__).resolve().parent.parent.parent
    _work = _root / "dgtf_memory" / "evals" / "work"
    _backup = (_root / "dgtf_memory" / "evals" / "work_backup" /
               _tm.strftime("%Y%m%d_%H%M%S"))
    try:
        if _work.is_dir():
            _sh.copytree(_work, _backup)
    except Exception:
        _backup = None
    q = prompt
    if test_path:
        q += ("\n目标测试文件：" + test_path +
              "。只以该测试为准，改动后运行它，必须通过。"
              "\n必须实际调用工具读取/修改/运行测试；不要只回复方案。")
    try:
        r = agent_loop.run(q, max_steps=int(max_steps or 16),
                           session_id=session_id, deadline_s=240)
    except Exception as exc:
        r = {"ok": False, "error": "%s: %s" % (type(exc).__name__,
                                               str(exc)[:300])}
    after_ok = None
    if test_path:
        try:
            after_ok = bool(agent_loop._exec_tool(
                "run_tests", {"path": test_path}).get("ok"))
        except Exception:
            after_ok = None
    if test_path and after_ok is not None:
        # target test is the source of truth: passing work must not be
        # rolled back just because the agent kept running to max_steps.
        ok = bool(after_ok)
    else:
        ok = bool(r.get("ok"))
    rolled = False
    if not ok and _backup and _backup.is_dir():
        try:
            _sh.rmtree(_work, ignore_errors=True)
            _sh.copytree(_backup, _work)
            rolled = True
        except Exception:
            pass
    # ★ 2026-12-16：每次工程任务都 shutil.copytree 整个 evals/work 到
    #   work_backup/<时间戳>，却从不清理：实测已累积 185 份、>60 万文件，
    #   拖垮一切递归扫描（app_system_check 卡死数分钟）。任务结束且结果已定
    #   （成功，或失败但已成功回滚）后，本次备份不再需要，立即删除；
    #   失败且回滚未成功时保留备份供人工恢复。
    if _backup and _backup.is_dir() and (ok or rolled):
        try:
            _sh.rmtree(_backup, ignore_errors=True)
            _backup = None
        except Exception:
            pass
    return {"ok": ok, "backend": "local_agent",
            "detail": "engineering_task",
            "before_ok": before_ok, "after_ok": after_ok,
            "test_path": test_path, "rolled_back": rolled,
            "backup": str(_backup) if _backup else "",
            "answer_short": r.get("answer_short") or "",
            "steps": [{"tool": x.get("tool"), "args": x.get("args")}
                      for x in (r.get("steps") or [])],
            "answer": str(r.get("answer") or r.get("error") or "")[:8000]}

def _multi_agent_task(text, session_id=""):
    import re
    t = str(text or "").strip()
    m = re.match(r"^(?:多智能体|multi[-\s]?agent)[：:\s]*(.*)$", t, re.S | re.I)
    if not m:
        return None
    q = m.group(1).strip()
    if not q:
        return {"ok": False, "backend": "local_agent",
                "error": "empty_multi_agent_prompt"}
    try:
        from dgtf_engine.sa import agent_loop
        r = agent_loop.multi_agent_run(q)
    except Exception as exc:
        return {"ok": False, "backend": "local_agent",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:300])}
    return {"ok": bool(r.get("ok")), "backend": "local_agent",
            "detail": "multi_agent", "subtask_count": r.get("subtask_count"),
            "subtasks": r.get("subtasks"),
            "answer": str(r.get("answer") or r.get("error") or "")[:8000]}

def _goal_run_task(text):
    import re
    t = str(text or "").strip()
    m = re.match(r"^(?:执行目标|目标执行)[：:\s]*([A-Za-z0-9_\-]*)", t)
    if not m:
        return None
    gid = m.group(1).strip()
    try:
        from dgtf_engine.sa import agent_goals
        r = agent_goals.run_goal_loop(gid, max_steps=5)
    except Exception as exc:
        return {"ok": False, "backend": "local_agent",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:300])}
    runs = r.get("runs") or []
    return {"ok": bool(r.get("ok")), "backend": "local_agent",
            "detail": "goal_run", "goal": r.get("goal"),
            "runs": runs,
            "answer": ("目标：%s\n状态：%s\n" % (
                (r.get("goal") or {}).get("title"),
                (r.get("goal") or {}).get("status")) +
                "\n".join("- %s %s" % (x.get("ok"),
                                        str(x.get("answer"))[:200])
                          for x in runs))[:6000]}
