# -*- coding: utf-8 -*-
"""Topology coordinator: execute an orchestration DAG with bounded parallelism."""
from __future__ import annotations

import copy
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from dgtf_engine.sa.arch import contracts


def _ok_result(name: str, answer: str, lanes=None, attempts=None,
               stop: str = "ok", ok: bool = True, extra=None) -> dict:
    return {
        "schema": contracts.ENGINE_SCHEMA,
        "name": name,
        "ok": bool(ok),
        "answer": str(answer or ""),
        "backend": name,
        "stop_reason": str(stop or ("ok" if ok else "orchestration_failed")),
        "lanes": dict(lanes or {}),
        "attempts": list(attempts or []),
        "evidence": [],
        "tools": 0,
        "changed": [],
        "tokens": 0,
        "plan": {},
        "meta": dict(extra or {}),
        "output": str(answer or "")[:4000],
        "events": [],
        "ms": 0,
        "fallback_from": "",
    }


def run_plan(plan: dict, runner, ctx: dict = None, emit=None) -> dict:
    """Run nodes in dependency order; runner(node, ctx, emit)->engine_result."""
    c = dict(ctx or {})
    nodes = [dict(x) for x in (plan.get("nodes") or [])]
    by_id = {str(n.get("id")): n for n in nodes}
    deps = {str(n.get("id")): list(n.get("depends_on") or []) for n in nodes}
    max_parallel = max(1, min(8, int(plan.get("max_parallel") or 3)))
    max_nodes = max(1, int(plan.get("max_nodes") or 6))
    nodes = nodes[:max_nodes]
    t0 = time.time()
    done = {}
    failed = set()
    skipped = set()
    events = []
    ordered = []
    budget_tokens = max(0, int(c.get("max_tokens") or 0))
    spent_tokens = 0
    while len(done) + len(failed) + len(skipped) < len(nodes):
        ready = []
        for n in nodes:
            nid = str(n.get("id"))
            if nid in done or nid in failed or nid in skipped:
                continue
            ds = deps.get(nid, [])
            if any(d in failed or d in skipped for d in ds):
                skipped.add(nid)
                events.append({"type": "orchestration_skip",
                               "node": nid, "reason": "dependency_failed"})
                continue
            if any(d not in done for d in ds):
                continue
            ready.append(n)
        if not ready:
            break
        if budget_tokens and spent_tokens >= budget_tokens:
            for n in nodes:
                nid = str(n.get("id"))
                if nid not in done and nid not in failed:
                    skipped.add(nid)
                    events.append({"type": "orchestration_skip",
                                   "node": nid, "reason": "token_budget"})
            break
        batch = ready[:max_parallel]
        batch_pairs = []
        for n in batch:
            nn = dict(n)
            deps_out = [str((done.get(d) or {}).get("answer") or "")
                        for d in (n.get("depends_on") or [])
                        if (done.get(d) or {}).get("answer")]
            if deps_out:
                dep_text = "\n\n".join(x[:3000] for x in deps_out)
                nn["instruction"] = (str(nn.get("instruction") or "")
                                     + "\n\n前序节点结果：\n" + dep_text)
            batch_pairs.append((n, nn))
        with ThreadPoolExecutor(max_workers=len(batch_pairs)) as ex:
            futs = {ex.submit(runner, nn, c, emit): n
                    for n, nn in batch_pairs}
            for fut in as_completed(futs):
                n = futs[fut]
                nid = str(n.get("id"))
                try:
                    res = fut.result()
                except Exception as exc:  # noqa: BLE001
                    res = _ok_result("node_error", "", ok=False,
                                     stop="%s: %s" % (type(exc).__name__,
                                                      str(exc)[:160]))
                done[nid] = dict(res or {})
                ordered.append(nid)
                spent_tokens += int((res or {}).get("tokens") or 0)
                events.append({"type": "orchestration_node",
                               "node": nid,
                               "engine": n.get("engine"),
                               "ok": bool((res or {}).get("ok")),
                               "ms": int((res or {}).get("ms") or 0)})
                if not (res or {}).get("ok"):
                    failed.add(nid)
                if emit is not None:
                    try:
                        emit(events[-1])
                    except Exception:
                        pass
    # finalize: unresolved nodes whose dependencies failed are skipped
    for n in nodes:
        nid = str(n.get("id"))
        if nid in done or nid in failed or nid in skipped:
            continue
        if any(d in failed or d in skipped
               for d in deps.get(nid, [])):
            skipped.add(nid)
            events.append({"type": "orchestration_skip",
                           "node": nid, "reason": "dependency_failed"})
    # 失败降级：至少给出一个可审计的交付答案，而不是空结果。
    _fb = str(plan.get("fallback_engine") or "")
    _fb_ok = False
    if not failed and not skipped:
        _fb = ""
    if _fb and not any((done.get(nid) or {}).get("answer")
                       for nid in ordered):
        fb_node = {"id": "fallback", "engine": _fb,
                   "capability": "synthesis", "depends_on": [],
                   "side_effect": "none", "route": [],
                   "instruction": str((plan.get("profile") or {}).get("task")
                                      or "请基于已有信息给出最终答案")}
        try:
            fb_res = runner(fb_node, c, emit)
        except Exception as exc:  # noqa: BLE001
            fb_res = _ok_result("fallback_error", "", ok=False,
                                stop="%s: %s" % (type(exc).__name__,
                                                 str(exc)[:160]))
        done["fallback"] = dict(fb_res or {})
        ordered.append("fallback")
        events.append({"type": "orchestration_fallback",
                       "node": "fallback", "engine": _fb,
                       "ok": bool((fb_res or {}).get("ok"))})
        _fb_ok = bool((fb_res or {}).get("ok"))
        if not _fb_ok:
            failed.add("fallback")
    # merge in dependency/order
    answers = []
    lanes = {}
    attempts = []
    evidence = []
    for nid in ordered:
        res = done.get(nid) or {}
        if res.get("answer"):
            answers.append(str(res.get("answer")))
        lanes.update(dict(res.get("lanes") or {}))
        attempts.extend(list(res.get("attempts") or []))
        evidence.extend(list(res.get("evidence") or []))
    answer = answers[-1] if answers else ""
    ok = bool(answer.strip()) and (not failed or _fb_ok)
    return _ok_result("orchestration", answer, lanes=lanes,
                      attempts=attempts, ok=ok,
                      stop="ok" if ok else "orchestration_failed",
                      extra={"orchestration": {
                          "schema": plan.get("schema"),
                          "nodes": [{"id": nid,
                                     "engine": (done.get(nid) or {}).get("name"),
                                     "ok": (done.get(nid) or {}).get("ok"),
                                     "stop": (done.get(nid) or {}).get("stop_reason"),
                                     "ms": (done.get(nid) or {}).get("ms")}
                                    for nid in ordered],
                          "failed": sorted(failed), "skipped": sorted(skipped),
                          "parallel": max_parallel,
                          "elapsed_ms": int((time.time() - t0) * 1000),
                          "events": events[-40:]}})


def engine_runner(base_plan: dict, registry, ctx: dict, emit=None):
    """Build a runner that executes each node through engine.run_engine."""
    from dgtf_engine.sa.arch import engine as engine_mod

    def runner(node: dict, run_ctx: dict, _emit=None):
        node_plan = copy.deepcopy(base_plan)
        node_plan["engine"] = str(node.get("engine") or "backend_chain")
        node_plan["route"] = list(node.get("route") or [])
        node_plan["request"] = dict(node_plan.get("request") or {})
        node_plan["request"]["task"] = str(node.get("instruction") or
                                           node_plan["request"].get("task") or "")
        node_plan["dispatch_plan"] = {}
        c2 = dict(run_ctx or {})
        if str(node.get("side_effect") or "") == "read":
            c2["permission"] = "read-only"
        if node_plan["engine"] == "dgtf_native":
            # 编排节点是长链路：给 native 独立的更宽预算，避免半路
            # budget_insufficient 后整条自动链没有答案。
            c2["max_tokens"] = max(60000, int(c2.get("max_tokens") or 0))
            c2["max_calls"] = max(12, int(c2.get("max_calls") or 0))
            c2["max_wall_s"] = max(240.0, float(c2.get("max_wall_s") or 0))
            c2["max_cost_cny"] = max(1.0, float(c2.get("max_cost_cny") or 0))
        return engine_mod.run_engine(node_plan, registry, c2, emit=_emit)

    return runner
