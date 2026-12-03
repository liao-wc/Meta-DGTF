# -*- coding: utf-8 -*-
"""dgtf_oracle：把 oracle 显化成可应用机制。

oracle 的真实需求来自问题/子目标；本模块用子问题列表构造需求信号，
再给出路线选择。它不是隐藏标签，而是引擎自身可生成、可验证的策略。
"""
import json
import os
from pathlib import Path
from typing import Any

from dgtf_engine.sa.v2_port.big_spiral_runner import DEFAULT_CANDIDATES
from dgtf_engine.sa.v2_port.subgoal import infer_from_pack


class DGTFOracle:
    def __init__(self, state_path: str | None = None):
        self.calls = 0
        self.agreements = 0
        self.state_path = Path(state_path or os.environ.get(
            "DGTF_ORACLE_STATE") or "outputs/_oracle_calibration_state.json")
        self._cal = None

    def _calibrator(self):
        if self._cal is None:
            from dgtf_engine.sa.v2_port.oracle_calibration import SourceCalibrator
            cal = SourceCalibrator(("question", "decidability", "runtime"))
            try:
                if self.state_path.is_file():
                    cal.load_snapshot(json.loads(self.state_path.read_text(encoding="utf-8")))
            except Exception:  # noqa: BLE001
                pass
            self._cal = cal
        return self._cal

    def _source_hints(self, pack: dict) -> dict[str, str]:
        try:
            from dgtf_engine.sa.v2_port.oracle_sources import fuse_oracle_sources
            f = fuse_oracle_sources(pack)
            _map = {"problem_subgoals": "question", "decidability": "decidability",
                    "runtime_state": "runtime"}
            return {_map.get(str(x.get("source")), str(x.get("source"))): str(x.get("need"))
                    for x in (f.get("sources") or [])
                    if isinstance(x, dict) and x.get("source")}
        except Exception:  # noqa: BLE001
            return {}

    def infer(self, pack: dict) -> dict[str, Any]:
        return infer_from_pack(pack)

    def infer_fused(self, pack: dict) -> dict[str, Any]:
        try:
            from dgtf_engine.sa.v2_port.oracle_sources import fuse_oracle_sources
            base = fuse_oracle_sources(pack)
            cal = self._calibrator()
            hints = self._source_hints(pack)
            if hints and min(cal.total.get(s, 0) for s in hints) >= 3:
                need = cal.fuse(hints)
                votes = {}
                w = cal.weights()
                for src, n in hints.items():
                    votes[n] = votes.get(n, 0.0) + w.get(src, 1.0)
                total = sum(votes.values()) or 1.0
                base = dict(base)
                base.update({"need": need,
                             "confidence": round(votes.get(need, 0.0) / total, 3),
                             "online_weights": w})
            return base
        except Exception:  # noqa: BLE001
            return self.infer(pack)

    def _state_family(self, pack: dict) -> str:
        st = ((pack.get("layer_scheduler") or {}).get("state") or {})
        unknown = float(st.get("unknown_n") or 0)
        answers = float(st.get("answers1") or 0)
        threads = float(st.get("threads_both") or 0)
        if threads > 0:
            return "dialectic", "对撞线头尚未闭合"
        if answers > unknown * 1.5:
            return "ascend", "答案侧明显多于未知"
        if unknown > answers * 1.5:
            return "descend", "未知明显多于答案"
        return "dialectic", "答案/未知接近，先整合"

    def choose_fused(self, pack: dict, candidates: list[dict] | None = None) -> dict[str, Any]:
        """任务需求驱动 + 当前状态驱动；冲突时拿不准就 probe。"""
        self.calls += 1
        sg = self.infer_fused(pack)
        cands = list(candidates or DEFAULT_CANDIDATES)
        need = str(sg.get("need") or "integration")
        task_family = ("dialectic" if need in ("integration", "complete")
                       else ("descend" if need == "unknown" else "ascend"))
        state_family, state_why = self._state_family(pack)
        task_w, state_w = 0.6, 0.4
        if task_family == state_family:
            family, agreement = task_family, True
            action = "select"
        elif "dialectic" in (task_family, state_family):
            family, agreement = "dialectic", False
            action = "probe"
        else:
            family, agreement = task_family, False
            action = "probe"
        matching = [c for c in cands if str(c.get("route") or "").startswith(family)]
        pick = matching[0] if matching else cands[0]
        st = ((pack.get("layer_scheduler") or {}).get("state") or {})
        if family == "dialectic" and len(matching) > 1:
            want = ("dialectic_ascend"
                    if float(st.get("answers1") or 0) > float(st.get("unknown_n") or 0)
                    else "dialectic_descend")
            pick = next((c for c in matching if c.get("route") == want), pick)
        conf = (task_w if task_family == family else state_w) if agreement else 0.5
        return {"schema": "dgtf.oracle_choice.v1", "route": pick["route"],
                "family": family, "subgoal": sg,
                "confidence": round(conf, 3), "action": action,
                "agreement": agreement,
                "task_family": task_family, "state_family": state_family,
                "state_why": state_why, "weights": {"task": task_w, "state": state_w},
                "basis": "task-need + current-state; conflict→probe"}

    def observe_result(self, result: dict, label_need: str | None = None) -> dict[str, Any]:
        """收敛结果作为弱反馈：按最终成功 need 更新来源权重。"""
        sd = (result or {}).get("solve_decision") or {}
        if not (sd.get("converge_stop") or sd.get("solve_stop")):
            return {"updated": False, "reason": "not_converged"}
        op = (result or {}).get("oracle_panel") or {}
        target = label_need or ((op.get("subgoal") or {}).get("need"))
        if not target:
            return {"updated": False, "reason": "no_target"}
        hints = self._source_hints(result)
        cal = self._calibrator()
        for src, need in hints.items():
            cal.observe(src, need, target)
        try:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            self.state_path.write_text(json.dumps(cal.snapshot(), ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
        return {"updated": True, "target": target, "weights": cal.weights(), "n": dict(cal.total)}

    def choose(self, pack: dict, candidates: list[dict] | None = None) -> dict[str, Any]:
        self.calls += 1
        cands = list(candidates or DEFAULT_CANDIDATES)
        sg = self.infer(pack)
        family = str(sg.get("route_family") or "dialectic")
        matching = [c for c in cands if str(c.get("route") or "").startswith(family)]
        pick = matching[0] if matching else cands[0]
        # 同族内用状态选方向：答案多→ascend，未知多→descend。
        st = ((pack.get("layer_scheduler") or {}).get("state") or {})
        if family == "dialectic" and len(matching) > 1:
            ans = float(st.get("answers1") or 0)
            unk = float(st.get("unknown_n") or 0)
            want = "dialectic_ascend" if ans > unk else "dialectic_descend"
            pick = next((c for c in matching if c.get("route") == want), pick)
        votes = sg.get("vote_weights") or {}
        dominant = max(votes.values()) if votes else 1.0
        conf = round(dominant / max(1.0, sum(votes.values())), 3)
        return {"schema": "dgtf.oracle_choice.v1", "route": pick["route"],
                "family": family, "subgoal": sg, "confidence": conf,
                "basis": "problem/sub_questions → need → family → state direction"}

    def probe(self, pack: dict, refresh=None, fetcher=None) -> dict[str, Any]:
        """从已有池/检索/知识库取证；refresh 时主动抓取新证据。"""
        p = pack or {}
        hits = []
        pools = p.get("pools") or {}
        ret = p.get("retrieval") or {}
        base_answer = str(ret.get("answer") or "").strip()
        for layer, pool in pools.items():
            if not isinstance(pool, dict):
                continue
            for sq in (pool.get("sub_questions") or []):
                if not isinstance(sq, dict):
                    continue
                dec = str(sq.get("decidability") or "")
                if dec not in ("undecidable", "partial"):
                    continue
                ev = (sq.get("evidence") or sq.get("answers")
                      or pool.get("answers") or pool.get("evidence") or base_answer)
                if ev:
                    hits.append({"layer": str(layer),
                                 "question": str(sq.get("question") or "")[:120],
                                 "evidence": str(ev)[:200]})
        # ★ 新证据源：Agent Search/Fetch 写入的本地知识库
        try:
            kp = Path(os.environ.get("DGTF_KNOWLEDGE_PATH")
                      or "dgtf_memory/agent_knowledge.jsonl")
            if kp.is_file():
                lines = kp.read_text(encoding="utf-8").splitlines()[-200:]
                kws = []
                for _, pool in pools.items():
                    if isinstance(pool, dict):
                        for sq in (pool.get("sub_questions") or []):
                            if isinstance(sq, dict):
                                kws += [str(sq.get("question") or "")[i:i+2]
                                        for i in range(0, min(24, len(str(sq.get("question") or ""))), 2)]
                if not kws:
                    _q0 = str(p.get("question") or "")[:40]
                    kws = [_q0[i:i+2] for i in range(0, len(_q0), 2)]
                for ln in lines:
                    try:
                        it = json.loads(ln)
                    except Exception:  # noqa: BLE001
                        continue
                    txt = str(it.get("content") or it.get("claim") or "")
                    if txt and any(k and k in txt for k in kws[:20]):
                        hits.append({"layer": "knowledge", "question": str(it.get("query") or "")[:120],
                                     "evidence": txt[:200], "url": it.get("url") or ""})
        except Exception:  # noqa: BLE001
            pass
        if refresh is None:
            refresh = str(os.environ.get("DGTF_PROBE_REFRESH", "")).lower() in ("1", "on", "true", "yes")
        _refreshed = False
        _refresh_error = ""
        _refresh_out = None
        if refresh and not hits:
            qs = []
            for _, pool in pools.items():
                if isinstance(pool, dict):
                    for sq in (pool.get("sub_questions") or []):
                        if isinstance(sq, dict) and sq.get("question"):
                            qs.append(str(sq["question"])[:120])
            if not qs and p.get("question"):
                qs = [str(p.get("question"))[:120]]
            try:
                if fetcher is None:
                    from dgtf_engine.sa.v2_port.agent_bridge import (refresh_knowledge_http as _rk,
                                                      DEFAULT_KNOWLEDGE as _DK)
                    _kpath = os.environ.get("DGTF_KNOWLEDGE_PATH") or _DK
                    fetcher = lambda qs: _rk(qs, path=_kpath)
                _refresh_out = fetcher(qs[:4])
                _refreshed = True
                hits += self.probe(pack, refresh=False).get("hits") or []
            except Exception as _fe:  # noqa: BLE001
                _refresh_error = "%s: %s" % (type(_fe).__name__, _fe)
        return {"schema": "dgtf.oracle_probe.v1", "hits": hits,
                "n": len(hits), "source": "pools_retrieval_knowledge",
                "refreshed": _refreshed, "refresh_error": _refresh_error,
                "refresh_queries": (qs[:4] if refresh else []),
                "refresh_out_n": (len(_refresh_out.get("items") or [])
                                  if isinstance(_refresh_out, dict) else None)}

    def choose_fused_with_probe(self, pack: dict, candidates=None,
                                refresh=None, fetcher=None) -> dict[str, Any]:
        ch = self.choose_fused(pack, candidates)
        if ch.get("action") != "probe":
            return ch
        pr = self.probe(pack, refresh=refresh, fetcher=fetcher)
        if not pr.get("n"):
            ch = dict(ch); ch["probe"] = pr; return ch
        # 有证据 ⇒ 注入状态后重新判断
        p2 = dict(pack or {})
        st = dict(((p2.get("layer_scheduler") or {}).get("state") or {}))
        st["answers1"] = float(st.get("answers1") or 0) + pr["n"]
        st["unknown_n"] = max(0.0, float(st.get("unknown_n") or 0) - pr["n"])
        p2["layer_scheduler"] = dict(p2.get("layer_scheduler") or {})
        p2["layer_scheduler"]["state"] = st
        ch2 = self.choose_fused(p2, candidates)
        ch2 = dict(ch2); ch2["probe"] = pr; ch2["probe_applied"] = True
        return ch2

    def choose_jump(self, pack: dict) -> dict[str, Any]:
        """当前任务需求 + 当前状态决定任意层跳转与路径。"""
        sg = self.infer(pack)
        need = str(sg.get("need") or "integration")
        ls = pack.get("layer_scheduler") or {}
        g = ls.get("goal") or {}
        st = ls.get("state") or {}
        executed = [str(x) for x in (g.get("traversed") or [])]
        for tr in (ls.get("trace") or []):
            if isinstance(tr, dict) and tr.get("action") == "executed":
                executed.append(str(tr.get("layer")))
        visited = set(executed)
        current = str(g.get("current_layer") or (executed[-1] if executed else ""))
        unknown = float(st.get("unknown_n") or st.get("unknown") or 0)
        answers = float(st.get("answers1") or st.get("answers") or 0)
        threads = float(st.get("threads_both") or st.get("tension") or 0)
        residual = float(st.get("residual") or 0)
        pref = {"unknown": "0", "construct": "1",
                "integration": "both", "complete": "all"}.get(need, "both")
        scores = {}
        why_state = {}
        for layer in ("0", "1", "both", "all"):
            s = 0.5
            if layer == pref:
                s += 2.0
            if layer == "0":
                s += min(2.0, unknown)
                if unknown > answers:
                    s += 0.8
            elif layer == "1":
                s += min(2.0, answers)
                if answers > unknown:
                    s += 0.8
            elif layer == "both":
                s += min(2.0, threads)
                if threads > 0:
                    s += 0.8
            elif layer == "all":
                if residual > 0:
                    s += min(2.0, residual)
                if need == "complete":
                    s += 1.0
            if layer in visited:
                s -= 0.4
            if layer == current:
                s -= 0.6
            scores[layer] = round(s, 3)
            why_state[layer] = {"unknown": unknown, "answers": answers,
                               "threads": threads, "visited": layer in visited}
        target = max(scores, key=scores.get)
        # 任意路径：允许直接跳到任意层；记录 from→to
        path = [x for x in (current, target) if x]
        # ★ policy 也由任务+状态决定，不写死；允许任意三条 policy。
        pref_policy = {"unknown": "descend", "construct": "ascend",
                       "integration": "dialectic", "complete": "dialectic"}.get(need, "dialectic")
        target_policy = {"0": "descend", "1": "ascend",
                         "both": "dialectic", "all": "dialectic"}.get(target, "dialectic")
        cur_policy = str((g.get("policy") or (ls.get("route_contract") or {}).get("policy") or ""))
        policy_scores = {}
        policy_why = {}
        for pol in ("descend", "ascend", "dialectic"):
            ps = 0.5
            if pol == pref_policy:
                ps += 2.0
            if pol == target_policy:
                ps += 1.8
            if threads > 0 and pol == "dialectic":
                ps += 1.5
            if unknown > answers and pol == "descend":
                ps += min(1.5, unknown - answers)
            if answers > unknown and pol == "ascend":
                ps += min(1.5, answers - unknown)
            if residual > 0 and pol == "dialectic":
                ps += 1.0
            if cur_policy and pol == cur_policy:
                ps -= 0.3
            policy_scores[pol] = round(ps, 3)
            policy_why[pol] = {"pref": pref_policy, "target_policy": target_policy,
                               "current": cur_policy}
        policy = max(policy_scores, key=policy_scores.get)
        return {"schema": "dgtf.oracle_jump.v2", "need": need,
                "layer": target, "from": current, "path": path,
                "policy": policy, "policy_scores": policy_scores,
                "policy_why": policy_why, "scores": scores,
                "why": "dgtf_oracle：任务need=%s + 当前状态→%s/policy=%s" % (need, target, policy),
                "basis": sg, "state": why_state}

    def verify(self, expected_route: str, pack: dict) -> dict[str, Any]:
        got = self.choose(pack)["route"]
        ok = str(got) == str(expected_route)
        fam = "dialectic" if str(expected_route).startswith("dialectic") else str(expected_route)
        fam_ok = str(got).startswith(fam)
        if ok or fam_ok:
            self.agreements += 1
        return {"schema": "dgtf.oracle_verify.v1", "expected": expected_route,
                "got": got, "agree": ok, "family": fam,
                "family_agree": fam_ok, "calls": self.calls,
                "agreements": self.agreements}
