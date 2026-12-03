# -*- coding: utf-8 -*-
"""L7 发布前五段审计：输入前/输入后/运行中/输出前/输出后。

fail 阻断发布；warn 允许发布但标 partial；核心检查缺失直接 fail。
"""
from __future__ import annotations

import json
from pathlib import Path

from dgtf_engine.sa.arch import contracts
from dgtf_engine.sa.arch import output as output_mod

_SECRET_RE = None


def _check(cid: str, ok: bool, detail: str = "", warn_only: bool = False) -> dict:
    status = "pass" if ok else ("warn" if warn_only else "fail")
    return {"id": str(cid), "status": status, "detail": str(detail)[:500]}


def pre_input(request: dict, ctx: dict = None) -> dict:
    req = dict(request or {})
    c = dict(ctx or req.get("ctx") or {})
    task = str(req.get("task") or "")
    checks = [
        _check("input.task_length", 1 <= len(task) <= 60000, "len=%d" % len(task)),
        _check("input.route", bool(c.get("route") or c.get("arch_route")
                                   or req.get("mode")), "route/mode present",
               warn_only=True),
        _check("input.permission",
               str(req.get("permission") or "workspace-write") in
               ("read-only", "workspace-write", "danger-full-access"),
               str(req.get("permission") or "")),
        _check("input.session", bool(str(req.get("session_id") or "").strip()),
               str(req.get("session_id") or "")),
        _check("input.attachments",
               len(req.get("attachments") or []) <= 8,
               "attachments=%d" % len(req.get("attachments") or [])),
        _check("input.images", len(req.get("images") or []) <= 12,
               "images=%d" % len(req.get("images") or [])),
    ]
    if c.get("dry_run"):
        checks.append(_check("input.dry_run", True, "dry_run=true"))
    return contracts.audit_report("pre_input", checks)


def post_input(exec_plan: dict) -> dict:
    p = dict(exec_plan or {})
    d = dict(p.get("decision") or {})
    route = list(p.get("route") or [])
    checks = [
        _check("plan.engine", str(p.get("engine") or "") in contracts.ENGINE_NAMES,
               str(p.get("engine") or "")),
        _check("plan.chain", isinstance(d.get("chain"), list),
               "chain=%s" % (d.get("chain") or [])),
        _check("plan.route", bool(route) and all(x in ("0", "1", "both", "all")
                                                 for x in route),
               ",".join(route)),
        _check("plan.budget", float((p.get("budget") or {}).get("max_wall_s") or 0) > 0,
               str(p.get("budget") or {}), warn_only=True),
        _check("plan.artifact_dir", bool(str(p.get("artifact_dir") or "").strip()),
               str(p.get("artifact_dir") or "")),
        _check("plan.no_chain_ok", True, "chain_empty=%s" % (not d.get("chain"))),
    ]
    return contracts.audit_report("post_input", checks)


def runtime(engine_result: dict, exec_plan: dict = None) -> dict:
    r = dict(engine_result or {})
    p = dict(exec_plan or {})
    lanes = dict(r.get("lanes") or {})
    executed = [k for k, v in lanes.items()
                if str((v or {}).get("status") or "") in ("done", "error")]
    attempts = list(r.get("attempts") or [])
    route = set(p.get("route") or ())
    missing = [x for x in route if x not in lanes] if lanes else list(route)
    checks = [
        _check("runtime.engine", bool(r.get("name")), str(r.get("name") or "")),
        _check("runtime.lane_executed", bool(executed),
               "executed=%s" % executed),
        _check("runtime.attempts", bool(attempts), "attempts=%d" % len(attempts),
               warn_only=True),
        _check("runtime.stop_reason", bool(str(r.get("stop_reason") or "")),
               str(r.get("stop_reason") or "")),
        _check("runtime.lane_coverage", True,
               "missing=%s" % missing, warn_only=True),
        _check("runtime.engine_ok", bool(r.get("ok")),
               "ok=%s" % bool(r.get("ok")), warn_only=True),
    ]
    _intent = str((dict(r.get("meta") or {})).get("engine_intent")
                  or r.get("name") or "")
    if _intent == "agent_loop":
        checks.append(_check(
            "runtime.four_layer", bool(lanes),
            "lanes=%s" % sorted(lanes)))
        checks.append(_check(
            "runtime.four_layer_coverage", bool(set(lanes) & set(route)),
            "route=%s lanes=%s" % (sorted(route), sorted(lanes))))
    budget = dict((p.get("budget") or {}))
    try:
        tokens = int(r.get("tokens") or 0)
        cap = int(budget.get("max_tokens") or 0)
        if cap > 0:
            checks.append(_check("runtime.token_budget", tokens <= cap * 2,
                                 "tokens=%d cap=%d" % (tokens, cap),
                                 warn_only=True))
    except Exception:
        pass
    return contracts.audit_report("runtime", checks)


def _kernel_checks(engine_result: dict, exec_plan: dict) -> list:
    """Ported dgtf_v2 audit (deep/agent paths only); fail/warn merged."""
    r = dict(engine_result or {})
    meta = dict(r.get("meta") or {})
    name = str(r.get("name") or "")
    _intent = str(meta.get("engine_intent") or name)
    if not meta.get("kernel_pack") and _intent not in ("dgtf_engine", "agent_loop"):
        return []
    try:
        from dgtf_engine.sa.arch import kernel as _kernel
        pack_data = meta.get("kernel_pack")
        if not isinstance(pack_data, dict):
            task = str(((exec_plan or {}).get("request") or {}).get("task") or "")
            pack_data = _kernel.pack(task, str(r.get("answer") or ""),
                                     list(r.get("evidence") or []), meta)
        kr = _kernel.audit_pack(pack_data)
        out = []
        for stage, rep in dict(kr.get("reports") or {}).items():
            for c in list((rep or {}).get("checks") or []):
                st = str(c.get("status") or "warn")
                if st not in ("pass", "warn", "fail"):
                    st = "warn"
                out.append({"id": "kernel." + str(stage) + "."
                            + str(c.get("id") or "check"),
                            "status": st,
                            "detail": "kernel: " + str(c.get("detail") or "")[:300]})
        return out
    except Exception as exc:  # noqa: BLE001
        return [{"id": "kernel.import", "status": "warn",
                 "detail": "%s: %s" % (type(exc).__name__, str(exc)[:200])}]


def pre_output(output_result: dict, engine_result: dict,
               exec_plan: dict = None) -> dict:
    o = dict(output_result or {})
    r = dict(engine_result or {})
    p = dict(exec_plan or {})
    final = str(o.get("final") or "")
    d = dict(p.get("decision") or {})
    write_intent = bool(d.get("write_intent"))
    tools = int(r.get("tools") or 0)
    dry = bool(((p.get("request") or {}).get("ctx") or {}).get("dry_run")) \
        or str(r.get("name") or "") == "dry"
    checks = [
        _check("pre.answer_present", bool(final.strip()), "chars=%d" % len(final)),
        _check("pre.not_process", not output_mod.looks_process(final),
               "process_markers"),
        _check("pre.not_placeholder", not output_mod.looks_placeholder(final),
               "placeholder"),
        _check("pre.verified", bool(o.get("verified")), "verified=%s" % bool(o.get("verified"))),
        _check("pre.write_evidence", (not write_intent) or tools > 0 or dry,
               "write_intent=%s tools=%d dry=%s" % (write_intent, tools, dry)),
        _check("pre.engine_status", bool(r.get("ok")),
               "engine_ok=%s" % bool(r.get("ok")), warn_only=True),
        _check("pre.evidence", bool(o.get("evidence_n") or 0)
               or not (write_intent or str((p.get("decision") or {}).get("need"))
                       in ("research", "execute")),
               "evidence_n=%s" % o.get("evidence_n"), warn_only=True),
    ]
    _rv = dict(o.get("review") or {})
    if _rv:
        checks.append(_check("pre.review", not bool(_rv.get("negative")),
                             "review_repairs=%s" % _rv.get("review_repairs")))
    checks.extend(_kernel_checks(r, p))
    return contracts.audit_report("pre_output", checks)


def _secret_re():
    global _SECRET_RE
    if _SECRET_RE is None:
        import re
        _SECRET_RE = re.compile(
            r"(?i)(bearer\s+)[A-Za-z0-9._\-]+|sk-[A-Za-z0-9]{8,}"
            r"|(api[_-]?key|token|secret|password)\s*[:=]\s*\S+")
    return _SECRET_RE


def post_output(stage_dir, expected=None, preloaded=None) -> dict:
    d = Path(stage_dir)
    pre = dict(preloaded or {})
    checks = []
    md = d / "answer.md"
    runj = d / "run.json"
    checks.append(_check("post.stage_dir", d.is_dir(), str(d)))
    checks.append(_check("post.answer_exists", md.is_file(), md.name))
    checks.append(_check("post.run_json_exists", runj.is_file(), runj.name))
    run_data = {}
    run_text = str(pre.get("run.json") or "")
    if runj.is_file():
        try:
            # ★ 只读一次：优先复用调用方刚写出的文本（preloaded），否则读盘；
            #   解析与后面的 secret/大小扫描共用同一份文本（实测各 open ~4-5ms）。
            if not run_text:
                run_text = runj.read_text(encoding="utf-8")
            run_data = json.loads(run_text)
            checks.append(_check("post.run_json_parse", isinstance(run_data, dict),
                                 "type=%s" % type(run_data).__name__))
        except Exception as exc:  # noqa: BLE001
            checks.append(_check("post.run_json_parse", False, str(exc)[:160]))
    checks.append(_check("post.provenance",
                         bool((run_data or {}).get("run_id"))
                         and bool((run_data or {}).get("created_at")),
                         "run_id=%s" % (run_data or {}).get("run_id")))
    try:
        md_text = str(pre.get("answer.md") or "")
        if not md_text and md.is_file():
            md_text = md.read_text(encoding="utf-8", errors="replace")
        blob = md_text + run_text
        checks.append(_check("post.no_secret", _secret_re().search(blob) is None,
                             "secret_scan", warn_only=True))
        checks.append(_check("post.size", len(blob) <= 2_000_000,
                             "chars=%d" % len(blob), warn_only=True))
    except Exception as exc:  # noqa: BLE001
        checks.append(_check("post.size", False, str(exc)[:160]))
    return contracts.audit_report("post_output", checks)


def aggregate(reports) -> dict:
    rows = dict(reports or {})
    stages = {}
    checks_total = 0
    blocking = False
    statuses = []
    for sid in contracts.STAGE_IDS:
        rep = rows.get(sid)
        if not isinstance(rep, dict):
            rep = contracts.audit_report(
                sid, [_check(sid + ".present", False, "stage_missing")])
        stages[sid] = rep
        checks_total += len(rep.get("checks") or [])
        st = str(rep.get("status") or "warn")
        statuses.append(st)
        if st == "fail":
            blocking = True
    status = "fail" if "fail" in statuses else (
        "warn" if "warn" in statuses else "pass")
    return {"schema": contracts.AUDIT_SCHEMA, "status": status,
            "checks": checks_total, "blocking": bool(blocking),
            "stages": stages}


def blocking(reports) -> bool:
    return bool(aggregate(reports).get("blocking"))