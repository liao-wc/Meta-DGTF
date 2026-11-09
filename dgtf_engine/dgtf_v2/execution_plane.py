# -*- coding: utf-8 -*-
"""V2 执行平面（Phase 1）。

定位
----
V2ExecutionPlane 拥有 run 生命周期与层调度；真正的单层生成由一个
LayerExecutor 适配器提供。Phase 1 只要求：

    V2 owns run / order / rounds / stop
    V1 only provides execute(entry, rounds, ctx)

答案组装（AnswerComposer）是 Phase 2，本模块不伪装已经接管答案。
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, Optional, Protocol


# native standalone 路径的短 prompt/schema。没有它时 use_v1_prompts=False
# 会 NameError；V2 prompt port 仍是默认推荐路径，这里只修 native 回退。
_NATIVE_PROMPTS = {
    "0": (
        "你是 V2 修行层生成器。展开问题，给候选与悬置。只输出 JSON。",
        '{"rendered":"本层摘要","candidates":[{"desc":"候选","source":"阴|阳"}],'
        '"suspensions":[],"amps":[],"untouched":[]}',
    ),
    "1": (
        "你是 V2 研究层生成器。给答案候选、证据与未决。只输出 JSON。",
        '{"rendered":"本层摘要","candidates":[{"id":"Q1","answer":"答案",'
        '"label":"complete|partial|undecidable"}],"provenance":[],"suspensions":[]}',
    ),
    "both": (
        "你是 V2 对撞层生成器。保留双方与败方，给张力与裁决。只输出 JSON。",
        '{"rendered":"本层摘要","threads":[{"a":"甲","b":"乙"}],'
        '"synthesis":"综合","adjudications":[],"defeated":[]}',
    ),
    "all": (
        "你是 V2 元层生成器。给决策、动作、不做什么与残余风险。只输出 JSON。",
        '{"rendered":"本层摘要","closure":{"decision":"决策"},'
        '"actions":[],"not_do":[],"residual_risks":[],"provenance":[]}',
    ),
}


@dataclass(frozen=True)
class V2RunPlan:
    question: str
    order: list[str]
    rounds: dict[str, int] = field(default_factory=dict)
    stop: str = "four_layers_done"
    policy: str = "dialectic"

    def rounds_for(self, entry: str) -> int:
        try:
            return max(1, int((self.rounds or {}).get(entry, 1)))
        except (TypeError, ValueError):
            return 1


class LayerExecutor(Protocol):
    """单层执行器协议；V1LayerAdapter 是 Phase 1 的默认实现。"""

    def execute(self, entry: str, rounds: int, ctx: dict) -> Any:
        ...


class V1LayerAdapter:
    """把现有引擎的 _run_layer 暴露成 LayerExecutor。

    只做单层生成；不决定顺序、圈数、停止点。
    """

    def __init__(self, engine: Any):
        self.engine = engine

    def execute(self, entry: str, rounds: int, ctx: dict) -> Any:
        view = self.engine._run_layer(entry, rounds)
        # 下游层会读上游 _results；适配器只做单层执行，不决定顺序。
        try:
            if isinstance(getattr(self.engine, "_results", None), dict):
                self.engine._results[entry] = view
        except Exception:  # noqa: BLE001
            pass
        return view


@dataclass
class V2RunResult:
    schema: str
    question: str
    execution_plane: str
    policy: str
    order: list[str]
    rounds: dict[str, int]
    stop: str
    results: dict[str, Any]
    rounds_done: dict[str, int] = field(default_factory=dict)
    rounds_target: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "schema": self.schema,
            "question": self.question,
            "execution_plane": self.execution_plane,
            "policy": self.policy,
            "order": list(self.order),
            "rounds": dict(self.rounds),
            "rounds_done": dict(self.rounds_done),
            "rounds_target": dict(self.rounds_target),
            "stop": self.stop,
            "results": dict(self.results),
        }


class RoundScheduler:
    """圈级调度器：决定每圈 run / stop / extend。

    默认按 plan.rounds 固定执行；after_hook 可依据质量/预算/证据动态
    返回 {"action": "continue|stop|extend", "next_rounds": n}。
    """

    def __init__(self, min_rounds: int = 1, max_rounds: int = 12,
                 before_hook=None, after_hook=None):
        self.min_rounds = max(1, int(min_rounds or 1))
        self.max_rounds = max(self.min_rounds, int(max_rounds or 12))
        self.before_hook = before_hook
        self.after_hook = after_hook

    def before_round(self, entry: str, round_no: int, target: int,
                     aggregate: dict, results: dict) -> dict:
        rec = {"action": "run"}
        if self.before_hook is not None:
            try:
                _r = self.before_hook(entry, round_no, target, aggregate, results)
                if isinstance(_r, dict):
                    rec.update(_r)
            except Exception:  # noqa: BLE001
                pass
        return rec

    def after_round(self, entry: str, round_no: int, target: int,
                    round_data: dict, aggregate: dict, results: dict) -> dict:
        rec = {"action": "continue" if round_no < target else "stop",
               "next_rounds": target}
        if self.after_hook is not None:
            try:
                _r = self.after_hook(entry, round_no, target, round_data,
                                     aggregate, results)
                if isinstance(_r, dict):
                    rec.update(_r)
            except Exception:  # noqa: BLE001
                pass
        # 硬约束：不低于 min_rounds，不超过 max_rounds
        if round_no < self.min_rounds:
            rec["action"] = "continue"
        if round_no >= self.max_rounds:
            rec["action"] = "stop"
        _n = rec.get("next_rounds")
        if _n is not None:
            try:
                _n = max(self.min_rounds, min(self.max_rounds, int(_n)))
                rec["next_rounds"] = _n
                if rec.get("action") == "extend" and round_no < _n:
                    # 扩展由 next_rounds 表达；Plane 会后继续循环。
                    rec["action"] = "extend"
            except (TypeError, ValueError):
                rec.pop("next_rounds", None)
        return rec


class V2AnswerComposer:
    """Phase 2：由 V2 从四层结果组装最终答案。

    只组装已有层结果，不生成新事实；默认 unverified，不冒充 verified。
    输出 answer/known/unknown/tensions/residual/falsifier，并附 answer audit。
    """

    SCHEMA = "dgtf.v2_answer_composer.v1"

    @staticmethod
    def _s(x, n=2400):
        return str(x or "").strip()[:n]

    @classmethod
    def _first(cls, *vals):
        for v in vals:
            s = cls._s(v)
            if s:
                return s
        return ""

    @classmethod
    def _strings(cls, obj, out=None, depth=0):
        out = out if out is not None else []
        if depth > 5:
            return out
        if isinstance(obj, str):
            s = obj.strip()
            if 12 <= len(s) <= 1200:
                out.append(s)
        elif isinstance(obj, dict):
            for v in obj.values():
                cls._strings(v, out, depth + 1)
        elif isinstance(obj, (list, tuple)):
            for v in obj:
                cls._strings(v, out, depth + 1)
        return out

    @staticmethod
    def _dedup(xs):
        out = []
        seen = set()
        for x in (xs or []):
            s = str(x or "").strip()
            k = "".join(s.split())
            if not s or k in seen:
                continue
            seen.add(k)
            out.append(s)
        return out

    @classmethod
    def _same_text(cls, a, b) -> bool:
        return "".join(str(a or "").split()) == "".join(str(b or "").split())

    def compose(self, question: str, views: dict,
                policy: str = "dialectic") -> dict:
        views = views or {}
        all_v = views.get("all") if isinstance(views.get("all"), dict) else {}
        both_v = views.get("both") if isinstance(views.get("both"), dict) else {}
        one_v = views.get("1") if isinstance(views.get("1"), dict) else {}
        zero_v = views.get("0") if isinstance(views.get("0"), dict) else {}

        closure = (all_v.get("closure")
                   if isinstance(all_v.get("closure"), dict) else
                   (all_v.get("meta_closure")
                    if isinstance(all_v.get("meta_closure"), dict) else {}))
        graph = both_v.get("argument_graph") if isinstance(
            both_v.get("argument_graph"), dict) else {}

        direct = self._first(
            closure.get("decision"), closure.get("answer"),
            both_v.get("synthesis"), both_v.get("collision"), all_v.get("collision"),
            ((one_v.get("answer_set") or [{}])[0].get("answer")
             if isinstance((one_v.get("answer_set") or [{}])[0], dict) else ""),
        )
        if not direct:
            cands = zero_v.get("candidates") or one_v.get("candidates") or []
            bits = []
            for c in cands[:5]:
                if isinstance(c, dict):
                    t = self._s(c.get("desc") or c.get("claim") or c.get("text"), 500)
                else:
                    t = self._s(c, 500)
                if t:
                    bits.append(t)
            direct = "；".join(bits)[:1600]
        if not direct:
            direct = "当前四层没有给出可直接判定的答案；只能报告已确定的部分、未判定部分与残余风险。"

        integrated = self._first(both_v.get("synthesis"), both_v.get("collision"))
        if integrated and (self._same_text(integrated, direct)
                           or self._same_text(integrated, direct[:len(integrated)])):
            integrated = ""
        if integrated and direct.startswith(integrated):
            integrated = ""

        known = []
        if closure.get("decision") and not self._same_text(closure.get("decision"), direct):
            known.append(self._s(closure.get("decision"), 600))
        if graph.get("defeated"):
            known.append("被驳倒：" + "、".join(map(str, graph["defeated"][:5])))
        for a in (one_v.get("answer_set") or [])[:6]:
            if isinstance(a, dict) and a.get("answer"):
                t = self._s(a.get("answer"), 500)
                if not self._same_text(t, direct) and not any(self._same_text(t, k) for k in known):
                    known.append("%s：%s" % (a.get("id") or "子问题", t))
        known = self._dedup(known)[:8]

        unknown = []
        for a in (one_v.get("abstentions") or [])[:5]:
            if isinstance(a, dict):
                unknown.append(self._s(a.get("answer") or a.get("question"), 400))
        for d in (one_v.get("debt_set") or [])[:5]:
            if isinstance(d, dict):
                unknown.append(self._s(d.get("question") or d.get("id") or d, 300))
        for u in (graph.get("undecided") or [])[:5]:
            unknown.append(self._s(u, 300))
        for s in (zero_v.get("suspensions") or [])[:5]:
            if isinstance(s, dict):
                unknown.append(self._s(s.get("reason") or s.get("target"), 300))
        unknown = self._dedup([x for x in unknown if x])[:8]

        tensions = []
        for t in (both_v.get("tension_set") or [])[:6]:
            if isinstance(t, dict):
                a = self._s(t.get("claim_a") or t.get("a") or t.get("left"), 260)
                b = self._s(t.get("claim_b") or t.get("b") or t.get("right"), 260)
                if a and b:
                    tensions.append("%s ↔ %s" % (a, b))
                else:
                    tensions.append(self._s(t.get("name") or t.get("desc") or t, 300))
            else:
                tensions.append(self._s(t, 300))
        # all 层的残余张力也进入张力段，而不是只当风险
        for t in (all_v.get("tensions") or [])[:4]:
            tensions.append(self._s(t, 300) if not isinstance(t, dict) else
                            self._s(t.get("name") or t.get("desc") or t, 300))
        if not tensions:
            # 从对撞/沉淀文本中抽取真正的的张力记录，避免默认“暂无”。
            import re as _re
            for _key in ("_ing_text", "_he_text"):
                _blob = str(both_v.get(_key) or all_v.get(_key) or "")
                for _ln in _re.split(r"[\n。；]", _blob):
                    _ln = _ln.strip()
                    if len(_ln) < 12:
                        continue
                    if any(_m in _ln for _m in ("撞不动", "&", "张力", "不可通约", "矛盾", "冲突")):
                        if _ln.startswith(("#", "*", "-", "五、", "六、", "结论", "标出")):
                            continue
                        _ln = _re.sub(r"^[#*\-\s]+", "", _ln)
                        _ln = _re.sub(r"\*\*|__|\x60", "", _ln).strip()
                        if 12 <= len(_ln) <= 300:
                            tensions.append(_ln)
        tensions = self._dedup([x for x in tensions if x])[:6]

        residual = []
        for r in (all_v.get("residual_risks") or closure.get("residual_risks") or [])[:6]:
            residual.append(self._s(r, 500))
        if not residual:
            residual = ["尚无外部证据闭环，结论仍可能被新证据推翻"]
        residual = self._dedup(residual)[:6]

        falsifier = self._first(
            closure.get("what_would_change_my_mind"),
            all_v.get("what_would_change_my_mind"),
            "若出现与当前直接回答相矛盾的可观察证据，或关键未判定项被证实，本回答应被推翻。",
        )

        parts = ["直接回答：" + direct, ""]
        if integrated:
            parts += ["整合后的回答：", "- " + integrated, ""]
        else:
            parts += ["整合后的回答：", "- 与直接回答一致，不重复。", ""]
        parts += ["已确定："] + (["- " + x for x in known] or ["- 暂无新增确定"])
        parts += ["", "未判定/空白："] + (["- " + x for x in unknown] or ["- 暂无"])
        parts += ["", "保留张力："] + (["- " + x for x in tensions] or ["- 暂无"])
        parts += ["", "残余风险："] + ["- " + x for x in residual]
        parts += ["", "证伪条件：" + falsifier]
        answer = "\n".join(parts).strip()

        try:
            from dgtf_v2.visit_contract import audit_answer_text
            audit = audit_answer_text(policy, answer)
        except Exception:  # noqa: BLE001
            audit = {"schema": "dgtf.answer_contract_audit.v1",
                     "missing": [], "coverage": 0.0, "error": "audit_failed"}
        return {
            "schema": self.SCHEMA,
            "question": str(question or ""),
            "answer": answer,
            "direct_answer": direct,
            "known": known[:10],
            "unknown": unknown[:10],
            "tensions": tensions[:10],
            "residual_risks": residual[:10],
            "falsifier": falsifier,
            "answer_source": "v2_composer",
            "answer_status": "v2_composed_unverified",
            "answer_ready": False,
            "answer_quality": "unverified",
            "answer_audit": audit,
            "dedup": {"integrated_removed": not bool(integrated),
                      "known_n": len(known), "unknown_n": len(unknown),
                      "tension_n": len(tensions)},
            "note": "Phase 2: V2 assembles final answer from layer results; no new facts",
        }


def _parse_json_obj(raw):
    import json as _j
    import re as _re
    s = str(raw or "").strip()
    s = _re.sub(r"^```(?:json)?s*", "", s, flags=_re.I)
    s = _re.sub(r"s*```$", "", s)
    try:
        d = _j.loads(s)
        return d if isinstance(d, dict) else {}
    except Exception:  # noqa: BLE001
        m = _re.search(r"{.*}", s, _re.S)
        if not m:
            return {}
        try:
            d = _j.loads(m.group(0))
            return d if isinstance(d, dict) else {}
        except Exception:  # noqa: BLE001
            return {}


class V2NativeLayerExecutor:
    """Phase 3：V2 直接生成单层内容，不再走 engine._run_layer。"""

    def __init__(self, engine: Any):
        self.engine = engine
        self._mod = sys.modules.get(type(engine).__module__)
        self.View = getattr(self._mod, "View", None)
        self.Pool = getattr(self._mod, "Pool", None)

    def _view(self, entry: str, rounds: int):
        if self.View is None:
            return None
        return self.View(entry=entry, rounds_run=rounds, rounds_cap=rounds,
                         stop_reason="v2_native_done")

    def _pool(self, entry: str):
        if self.Pool is None:
            return None
        p = self.engine.pools.get(entry)
        if p is None:
            p = self.Pool()
            self.engine.pools[entry] = p
        return p

    def execute(self, entry: str, rounds: int, ctx: dict) -> Any:
        system, schema = _NATIVE_PROMPTS.get(
            entry, ("你是 V2 执行平面生成器。只输出 JSON。", '{"rendered":"摘要"}'))
        question = str(ctx.get("question") or "")
        user = ("【问题】\n%s\n\n【本层】%s\n【圈数】%d\n\n"
                "严格输出 JSON，结构：\n%s" % (question, entry, rounds, schema))
        raw = self.engine.llm.call(
            system, user, 0.3, 1600, json_mode=True,
            stage="v2_native_%s" % entry, cost_stage="v2_native_%s" % entry)
        data = _parse_json_obj(raw)
        view = self._view(entry, rounds)
        if view is None:
            return {"entry": entry, "rendered": str(raw or "")[:2000]}
        pool = self._pool(entry)
        if entry == "0":
            view.candidates = list(data.get("candidates") or [])
            view.amps = list(data.get("amps") or [])
            view.suspensions = list(data.get("suspensions") or [])
            if pool is not None:
                pool.amps.extend(view.amps)
                pool.suspensions.extend(view.suspensions)
        elif entry == "1":
            view.candidates = list(data.get("answer_set") or [])
            view.collision = json.dumps(data.get("answer_set") or [], ensure_ascii=False)
            view.provenance = list(data.get("citations") or [])
            if pool is not None:
                pool.sub_questions.extend(view.candidates)
        elif entry == "both":
            view.threads = list(data.get("tension_set") or [])
            view.collision = str(data.get("synthesis") or "")
            if pool is not None:
                pool.threads.extend(view.threads)
        else:
            view.collision = str((data.get("closure") or {}).get("decision") or "")
            for k in ("actions", "not_do", "residual_risks"):
                setattr(view, k, list((data.get("closure") or {}).get(k) or []))
            view.meta_closure = dict(data.get("closure") or {})
            view.settlement = {"standard_ok": True}
        view.rendered = str(data.get("rendered") or view.collision or "")[:2000]
        view.provenance = list(getattr(view, "provenance", []) or []) + [
            "v2_native:%s:%d" % (entry, rounds)]
        return view


class V2StandaloneLayerExecutor:
    """B 收口：不依赖 V1 引擎的 standalone 层执行器。"""

    def __init__(self, llm: Any, use_v1_prompts: bool = True,
                 guard_retry: bool = True, prompt_chain: bool = True,
                 layer_internal: bool = True):
        self.llm = llm
        self.use_v1_prompts = bool(use_v1_prompts)
        self.guard_retry = bool(guard_retry)
        self.prompt_chain = bool(prompt_chain)
        self.layer_internal = bool(layer_internal)
        self.pools: dict[str, dict] = {}
        try:
            from dgtf_v2.layer_logic import LayerLogic
            self._layer_logic = LayerLogic(llm, enabled=self.layer_internal)
        except Exception:  # noqa: BLE001
            self._layer_logic = None

    @staticmethod
    def _merge(entry: str, a: dict, b: dict) -> dict:
        out = dict(a or {})
        b = b or {}
        if entry == "0":
            for k in ("candidates", "amps", "suspensions"):
                out[k] = list(out.get(k) or []) + list(b.get(k) or [])
        elif entry == "1":
            out["answer_set"] = list(out.get("answer_set") or []) + list(
                b.get("answer_set") or [])
            out["citations"] = list(out.get("citations") or []) + list(
                b.get("citations") or [])
            out["coverage"] = max(float(out.get("coverage") or 0),
                                  float(b.get("coverage") or 0))
        elif entry == "both":
            out["tension_set"] = list(out.get("tension_set") or []) + list(
                b.get("tension_set") or [])
            if b.get("synthesis"):
                out["synthesis"] = str(b["synthesis"])
        else:
            if b.get("closure"):
                out["closure"] = dict(b["closure"])
        if b.get("rendered"):
            out["rendered"] = str(b["rendered"])
        _p = list(out.get("_perspectives") or []) + list(b.get("_perspectives") or [])
        if _p:
            out["_perspectives"] = list(dict.fromkeys(str(x) for x in _p))
        if b.get("_guard"):
            out["_guard"] = dict(b.get("_guard") or {})
        if b.get("_answer_audit"):
            out["_answer_audit"] = dict(b.get("_answer_audit") or {})
        if b.get("_domain_audit"):
            out["_domain_audit"] = dict(b.get("_domain_audit") or {})
        for _k in ("_judge", "_probes", "_ing_text", "_he_text", "_chain",
                   "_guard_retry", "_dual_judge", "_self_check", "_carry",
                   "_readings"):
            if b.get(_k):
                out[_k] = b.get(_k)
        return out

    def execute_round(self, entry: str, round_no: int, prior: dict,
                     ctx: dict) -> dict:
        """执行单圈：优先走 V1 六视角移植版；每圈两次视角生成后合并。"""
        question = str(ctx.get("question") or "")
        _ev = str(ctx.get("evidence_text") or "").strip()
        _fact = str(ctx.get("fact_hint") or "").strip()
        _total = int(ctx.get("round_total") or round_no or 1)
        if self.use_v1_prompts:
            _prompts = []
            try:
                from dgtf_v2.v2_prompt_port import build_round_prompts as _build_v2
                _prompts = _build_v2(
                    entry, round_no, _total, question, _ev, _fact, prior, ctx)
            except Exception:  # noqa: BLE001
                try:
                    from dgtf_v2.v1_prompt_port import build_round_prompts as _build_v1
                    _prompts = _build_v1(
                        entry, round_no, _total, question, _ev, _fact, prior, ctx)
                except Exception:  # noqa: BLE001
                    _prompts = []
            if _prompts:
                data = {}
                for _label, _system, _user in _prompts:
                    raw = self.llm.call(
                        _system, _user, 0.3, 1800, json_mode=True,
                        stage="v2_standalone_%s_%s" % (entry, _label),
                        cost_stage="v2_standalone_%s" % entry,
                        images=ctx.get("images"), tools=ctx.get("tools"))
                    data = self._merge(entry, data, _parse_json_obj(raw))
                    data.setdefault("_perspectives", [])
                    data["_perspectives"].append(_label)
                try:
                    from dgtf_v2.v2_prompt_port import (audit_answer, audit_domain,
                                                        detect_domain,
                                                        validate_layer_data)
                    data["_guard"] = validate_layer_data(entry, data)
                    _txt = str(data.get("rendered") or data.get("synthesis") or
                               str((data.get("closure") or {}).get("decision") or ""))
                    data["_answer_audit"] = audit_answer(_txt)
                    data["_domain_audit"] = {
                        "domain": detect_domain(ctx.get("question") or ""),
                        "audit": audit_domain(detect_domain(ctx.get("question") or ""), _txt)}
                    # Guard 自动修复/重试：只重试一次，不新增事实。
                    _issues = []
                    if not data.get("_guard", {}).get("ok", True):
                        _issues.append("缺少契约字段：%s" % (
                            data.get("_guard", {}).get("missing") or []))
                    if not data.get("_answer_audit", {}).get("ok", True):
                        _issues.append("反漂亮/重复检查未通过：%s" % (
                            data.get("_answer_audit") or {}))
                    if _issues and self.guard_retry:
                        from dgtf_v2.v2_prompt_port import (build_repair_prompt,
                                                            PHASES as _PH)
                        _sys, _usr = build_repair_prompt(
                            entry, data, _issues,
                            str(ctx.get("question") or ""),
                            _PH[entry].schema)
                        _raw2 = self.llm.call(
                            _sys, _usr, 0.2, 1800, json_mode=True,
                            stage="v2_standalone_%s_repair" % entry,
                            cost_stage="v2_standalone_%s" % entry,
                            images=ctx.get("images"), tools=ctx.get("tools"))
                        _rep = _parse_json_obj(_raw2)
                        if _rep:
                            data = self._merge(entry, data, _rep)
                            _txt2 = str(data.get("rendered") or data.get("synthesis") or
                                        str((data.get("closure") or {}).get("decision") or ""))
                            data["_guard"] = validate_layer_data(entry, data)
                            data["_answer_audit"] = audit_answer(_txt2)
                        data["_guard_retry"] = {"attempted": True,
                                                "issues": _issues,
                                                "ok": bool(data.get("_guard", {}).get("ok"))}
                except Exception:  # noqa: BLE001
                    pass
                if self._layer_logic is not None:
                    try:
                        data = self._layer_logic.run(
                            entry, data, ctx, int(round_no), int(_total))
                    except Exception:  # noqa: BLE001
                        pass
                if self.prompt_chain and int(round_no) >= int(_total):
                    self._run_prompt_chain(entry, data, ctx)
                return data
        # fallback：短 JSON 模板
        system, schema = _NATIVE_PROMPTS.get(
            entry, ("你是 V2 执行平面生成器。只输出 JSON。", '{"rendered":"摘要"}'))
        user = ("【问题】\n%s\n\n【本层】%s\n【第 %d 圈】\n\n"
                "%s%s"
                "严格输出 JSON，结构：\n%s\n"
                "上一圈摘要（若有）：%s" % (
                    question, entry, int(round_no),
                    ("【已核实事实】\n%s\n\n" % _fact) if _fact else "",
                    ("【外部证据】\n%s\n\n" % _ev[:5000]) if _ev else "",
                    schema, json.dumps(prior or {}, ensure_ascii=False)[:1200]))
        raw = self.llm.call(system, user, 0.3, 1600, json_mode=True,
                            stage="v2_standalone_%s" % entry,
                            cost_stage="v2_standalone_%s" % entry,
                            images=ctx.get("images"),
                            tools=ctx.get("tools"))
        return _parse_json_obj(raw)

    def _run_prompt_chain(self, entry: str, data: dict, ctx: dict) -> None:
        """Judge → Ing → He → Probe 的最终轮阶段链（只在末圈跑）。"""
        try:
            from dgtf_v2.v2_prompt_port import (build_he_prompt, build_ing_prompt,
                                                build_judge_prompt,
                                                build_probe_prompt)
            _trace = []
            _q = str(ctx.get("question") or "")
            _up = str(ctx.get("upstream_text") or "")
            if entry in ("0", "1"):
                _cands = list(data.get("candidates") or [])
                if not _cands:
                    _cands = list(data.get("answer_set") or [])
                _sys, _usr = build_judge_prompt(_cands, _q)
                _raw = self.llm.call(_sys, _usr, 0.2, 1400, json_mode=True,
                                     stage="v2_chain_judge_%s" % entry,
                                     cost_stage="v2_chain")
                _j = _parse_json_obj(_raw)
                data["_judge"] = _j
                _trace.append({"stage": "judge", "ok": bool(_j)})
            if entry in ("both", "all"):
                _sys, _usr = build_ing_prompt(
                    _up, list(data.get("candidates") or []), _q)
                _raw = self.llm.call(_sys, _usr, 0.4, 2200,
                                     stage="v2_chain_ing_%s" % entry,
                                     cost_stage="v2_chain")
                data["_ing_text"] = str(_raw or "")[:4000]
                _trace.append({"stage": "ing", "chars": len(data["_ing_text"])})
            if entry == "all":
                _collision = (str(data.get("synthesis") or "") or
                              str((data.get("closure") or {}).get("decision") or "") or
                              _up)
                _sys, _usr = build_he_prompt(_collision, _q)
                _raw = self.llm.call(_sys, _usr, 0.4, 2200,
                                     stage="v2_chain_he",
                                     cost_stage="v2_chain")
                data["_he_text"] = str(_raw or "")[:4000]
                _trace.append({"stage": "he", "chars": len(data["_he_text"])})
                _gaps = json.dumps({
                    "residual_risks": data.get("residual_risks") or [],
                    "suspensions": data.get("suspensions") or [],
                    "decision": (data.get("closure") or {}).get("decision") or "",
                }, ensure_ascii=False)
                _sys, _usr = build_probe_prompt(entry, _gaps, _q)
                _raw = self.llm.call(_sys, _usr, 0.3, 1600, json_mode=True,
                                     stage="v2_chain_probe",
                                     cost_stage="v2_chain")
                data["_probes"] = _parse_json_obj(_raw)
                _trace.append({"stage": "probe", "ok": bool(data["_probes"])})
            data["_chain"] = _trace
        except Exception as exc:  # noqa: BLE001
            data["_chain"] = [{"stage": "error", "error": "%s: %s" % (
                type(exc).__name__, exc)}]

    def merge_round(self, entry: str, aggregate: dict, round_data: dict) -> dict:
        return self._merge(entry, aggregate, round_data)

    def finalize(self, entry: str, data: dict, rounds_run: int,
                 ctx: dict) -> dict:
        data = data or {}
        view = {"entry": entry, "rounds_run": int(rounds_run),
                "rounds_cap": int(rounds_run),
                "rendered": str(data.get("rendered") or data.get("synthesis") or
                                str((data.get("closure") or {}).get("decision") or ""))[:2000],
                "provenance": ["v2_standalone:%s:%d" % (entry, int(rounds_run))]}
        if data.get("_perspectives"):
            view["_perspectives"] = list(data.get("_perspectives") or [])
        if data.get("_guard"):
            view["_guard"] = dict(data.get("_guard") or {})
        if data.get("_answer_audit"):
            view["_answer_audit"] = dict(data.get("_answer_audit") or {})
        if data.get("_domain_audit"):
            view["_domain_audit"] = dict(data.get("_domain_audit") or {})
        if data.get("_guard_retry"):
            view["_guard_retry"] = dict(data.get("_guard_retry") or {})
        for _k in ("_judge", "_probes"):
            if data.get(_k):
                view[_k] = data.get(_k)
        for _k in ("_ing_text", "_he_text"):
            if data.get(_k):
                view[_k] = str(data.get(_k))[:4000]
        if data.get("_chain"):
            view["_chain"] = list(data.get("_chain") or [])
        for _k in ("_dual_judge", "_self_check", "_readings"):
            if data.get(_k):
                view[_k] = data.get(_k)
        if data.get("_carry"):
            view["_carry"] = list(data.get("_carry") or [])
        if entry == "0":
            view.update(candidates=list(data.get("candidates") or []),
                        amps=list(data.get("amps") or []),
                        suspensions=list(data.get("suspensions") or []))
            view["manifest"] = str(data.get("rendered") or data.get("manifest") or
                                   "\n".join(str(c.get("desc") or c) for c in view["candidates"]
                                              if isinstance(c, dict)))
            self.pools["0"] = {"amps": view["amps"], "suspensions": view["suspensions"]}
        elif entry == "1":
            answers = list(data.get("answer_set") or [])
            view.update(candidates=answers,
                        collision=json.dumps(answers, ensure_ascii=False),
                        provenance=view["provenance"] + list(data.get("citations") or []))
            view["sub_questions"] = answers
            view["decidable_product"] = {"answer": str(
                (answers[0] or {}).get("answer") if answers and isinstance(answers[0], dict)
                else "")[:2000]}
            view["manifest"] = str(data.get("rendered") or "\n".join(
                str((a or {}).get("answer") or "") for a in answers
                if isinstance(a, dict)))[:2000]
            self.pools["1"] = {"sub_questions": answers}
        elif entry == "both":
            view.update(threads=list(data.get("tension_set") or []),
                        collision=str(data.get("synthesis") or ""))
            view["manifest"] = str(data.get("rendered") or view["collision"])
            self.pools["both"] = {"threads": view["threads"]}
        else:
            cl = dict(data.get("closure") or {})
            view.update(collision=str(cl.get("decision") or ""),
                        actions=list(cl.get("actions") or []),
                        not_do=list(cl.get("not_do") or []),
                        residual_risks=list(cl.get("residual_risks") or []),
                        meta_closure=cl)
            view["decision"] = str(cl.get("decision") or "")
            view["manifest"] = str(data.get("rendered") or view["decision"])
        return view

    def execute(self, entry: str, rounds: int, ctx: dict) -> dict:
        """兼容入口：无 Plane 圈调度时在 executor 内部固定循环。"""
        total = max(1, int(rounds or 1))
        resume = dict(ctx.get("resume_rounds") or {})
        start = max(0, int(resume.get(entry, 0) or 0))
        data = dict((ctx.get("resume_data") or {}).get(entry) or {})
        done = start
        for r in range(start + 1, total + 1):
            one = self.execute_round(entry, r, data, ctx)
            data = self.merge_round(entry, data, one)
            done = r
            cb = ctx.get("on_round")
            if cb is not None:
                try:
                    cb(entry, r, data)
                except Exception:  # noqa: BLE001
                    pass
        return self.finalize(entry, data, done, ctx)

class V2ExecutionPlane:
    """V2 执行平面：拥有层调度与圈级调度。

    真实执行器提供 execute_round/merge_round/finalize 时，Plane 自己拥有
    圈循环、圈级停止/加圈、圈后回调与圈边界检查点；旧执行器回退到
    execute(entry, rounds, ctx) 兼容路径。
    """

    SCHEMA = "dgtf.v2_execution_plane.v1"

    def __init__(self, executor: LayerExecutor,
                 layer_scheduler: Any = None,
                 stop_when: Optional[Any] = None,
                 on_layer: Optional[Any] = None,
                 round_scheduler: Any = None,
                 on_round: Optional[Any] = None,
                 on_layer_start: Optional[Any] = None,
                 on_round_start: Optional[Any] = None):
        self.executor = executor
        self.layer_scheduler = layer_scheduler
        self.stop_when = stop_when
        self.on_layer = on_layer
        self.round_scheduler = round_scheduler or RoundScheduler()
        self.on_round = on_round
        self.on_layer_start = on_layer_start
        self.on_round_start = on_round_start

    def _gate(self, entry: str, results: dict) -> bool:
        """层状态机放行判定；无调度器时一律执行。"""
        ls = self.layer_scheduler
        if ls is None or not hasattr(ls, "before_layer"):
            return True
        try:
            rec = ls.before_layer(entry, results) or {}
        except Exception:  # noqa: BLE001
            return True
        if rec.get("action") == "skip" and getattr(ls, "enforce", False):
            return False
        return True

    def _after(self, entry: str, results: dict) -> None:
        ls = self.layer_scheduler
        if ls is None or not hasattr(ls, "after_layer"):
            return
        try:
            ls.after_layer(entry, results.get(entry))
        except Exception:  # noqa: BLE001
            pass

    def _round_exec(self, entry, results, ctx, plan, initial_round_state,
                    round_done):
        """Plane 拥有的圈调度；返回 (view, data, done, target)。"""
        ex = self.executor
        rs = self.round_scheduler
        st = (initial_round_state or {}).get(entry) or {}
        data = dict(st.get("data") or {})
        done = max(0, int(st.get("rounds_done") or 0))
        target = plan.rounds_for(entry)
        if self.on_layer_start is not None:
            try:
                self.on_layer_start(entry, target)
            except Exception:  # noqa: BLE001
                pass
        while done < target:
            r = done + 1
            if self.on_round_start is not None:
                try:
                    self.on_round_start(entry, r, target)
                except Exception:  # noqa: BLE001
                    pass
            before = rs.before_round(entry, r, target, data, results)
            if str(before.get("action") or "").lower() == "stop":
                break
            _nr = before.get("next_rounds")
            if _nr is not None:
                try:
                    target = max(1, int(_nr))
                except (TypeError, ValueError):
                    pass
            ctx["round_total"] = int(target)
            try:
                _ups = []
                for _e, _v in (results or {}).items():
                    if isinstance(_v, dict):
                        _t = str(_v.get("rendered") or _v.get("collision") or
                                 _v.get("manifest") or "")[:600]
                        if _t:
                            _ups.append("[%s] %s" % (_e, _t))
                ctx["upstream_text"] = "\n".join(_ups)[:5000]
            except Exception:  # noqa: BLE001
                ctx["upstream_text"] = ""
            one = ex.execute_round(entry, r, data, ctx)
            data = ex.merge_round(entry, data, one)
            done = r
            if self.on_round is not None:
                try:
                    self.on_round(entry, r, data)
                except Exception:  # noqa: BLE001
                    pass
            after = rs.after_round(entry, r, target, one, data, results)
            _nr = after.get("next_rounds")
            if _nr is not None:
                try:
                    target = max(1, int(_nr))
                except (TypeError, ValueError):
                    pass
            act = str(after.get("action") or "").lower()
            if act == "stop":
                break
            if act == "extend" and done >= target:
                target = done + 1
        view = ex.finalize(entry, data, done, ctx)
        round_done[entry] = done
        return view, data, done, target

    def run(self, plan: V2RunPlan, ctx_extra=None,
            initial_results=None, initial_round_state=None) -> V2RunResult:
        if not plan.order:
            raise ValueError("V2RunPlan.order 不能为空")
        results: dict[str, Any] = dict(initial_results or {})
        order: list[str] = list(results.keys())
        round_done: dict[str, int] = {}
        round_target: dict[str, int] = {}
        for _e in results:
            round_done[_e] = plan.rounds_for(_e)
            round_target[_e] = plan.rounds_for(_e)
        ctx = {
            "question": plan.question,
            "policy": plan.policy,
            "execution_plane": "v2",
        }
        if isinstance(ctx_extra, dict):
            ctx.update(ctx_extra)
        has_rounds = (callable(getattr(self.executor, "execute_round", None))
                      and callable(getattr(self.executor, "merge_round", None))
                      and callable(getattr(self.executor, "finalize", None)))
        for entry in plan.order:
            if entry in results:
                continue
            if not self._gate(entry, results):
                continue
            target = plan.rounds_for(entry)
            if has_rounds:
                view, _data, done, target = self._round_exec(
                    entry, results, ctx, plan, initial_round_state, round_done)
                rounds = done
                if done <= 0:
                    continue
            else:
                rounds = target
                view = self.executor.execute(entry, rounds, ctx)
            results[entry] = view
            order.append(entry)
            round_done[entry] = int(rounds)
            round_target[entry] = int(target)
            self._after(entry, results)
            if self.on_layer is not None:
                try:
                    self.on_layer(entry, results, plan)
                except Exception:  # noqa: BLE001
                    pass
            if self.stop_when is not None and self.stop_when(results):
                break
        return V2RunResult(
            schema=self.SCHEMA,
            question=plan.question,
            execution_plane="v2",
            policy=plan.policy,
            order=order,
            rounds={e: plan.rounds_for(e) for e in order},
            stop=plan.stop,
            results=results,
            rounds_done=round_done,
            rounds_target=round_target,
        )
