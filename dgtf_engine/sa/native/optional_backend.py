# -*- coding: utf-8 -*-
"""Native layer executor that can fall back to optional backends.

The DGTF native runtime stays the control plane.  This wrapper only changes
the execution plane for a layer: when the primary LLM/tool executor is
unavailable or has just failed, it can ask the optional backend chain
(DSH / WorkBuddy / web / remote / local) for the current layer answer and
convert it into a contract-valid LayerResult.

Selection is state-based, not unconditional:
- policy=off: never use optional backends
- policy=on/always: use them for eligible layers
- policy=auto (default): only after a primary failure, an explicit
  prefer_backend, native_backend_first, or no LLM credential at all.
"""
from __future__ import annotations

from dgtf_engine.sa.v2_port.contracts import (LAYER_CONTRACTS, LayerResult,
                                     LayerState, validate_result)
from .executor import ReferenceExecutor


class OptionalBackendLayerExecutor:
    def __init__(self, primary, registry=None, ctx=None, policy="auto"):
        self.primary = primary
        self.registry = registry
        self.ctx = dict(ctx or {})
        self.policy = str(policy or
                          self.ctx.get("native_backend_policy") or "auto").lower()
        self._backend_answer = ""
        self._backend_name = ""
        self._backend_meta = {}
        self.accounting = {}
        self._failed = False
        self._fallback0 = ReferenceExecutor()
        self._used = []

    def __getattr__(self, name):
        return getattr(self.primary, name)

    @property
    def used(self) -> list:
        return list(self._used)

    def _enabled(self) -> bool:
        if self.policy in ("off", "false", "0", "never"):
            return False
        return self.registry is not None

    def _no_primary_llm(self) -> bool:
        for obj in (self.primary, getattr(self.primary, "base", None)):
            if obj is None:
                continue
            if getattr(obj, "llm", None) is not None:
                return False
        return True

    def _should_use(self, entry: str, context: dict) -> bool:
        if not self._enabled() or str(entry) == "0":
            return False
        if self.policy in ("on", "true", "1", "always", "first"):
            return True
        if self._no_primary_llm():
            return True
        if self._failed:
            return True
        if context.get("native_backend_first"):
            return True
        if context.get("prefer_backend") or context.get("backend"):
            return True
        return False

    @staticmethod
    def _local_deterministic_answer(question: str) -> str:
        """简单算术的本地确定性兜底，避免可选后端空答案直接抛错。"""
        import ast
        import re
        s = str(question or "").strip().replace(" ", "")
        for a, b in (("加", "+"), ("减", "-"), ("乘", "*"),
                     ("除以", "/"), ("除", "/")):
            s = s.replace(a, b)
        s = s.replace("？", "").replace("?", "").replace("等于几", "")
        s = s.replace("等于多少", "").replace("=", "")
        s = re.sub(r"(?:只|请)(?:回答|输出|给出).*$", "", s).strip()
        s = re.sub(r"[一二两三四五六七八九十]",
                   lambda m: str("一二两三四五六七八九十".index(m.group(0)) + 1), s)
        # 自主任务文本里混有上下文；提取其中的算术子表达式。
        cands = re.findall(
            r"[0-9]+(?:\.[0-9]+)?(?:\s*[+\-*/]\s*\(?\s*[0-9]+(?:\.[0-9]+)?\s*\)?)+",
            s or "")
        ok = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Constant,
              ast.Add, ast.Sub, ast.Mult, ast.Div, ast.USub, ast.UAdd)
        for cand in cands:
            expr = cand.strip()
            try:
                node = ast.parse(expr, mode="eval")
            except SyntaxError:
                continue
            if any(not isinstance(n, ok) for n in ast.walk(node)):
                continue
            try:
                val = eval(compile(node, "<optional-local>", "eval"),
                           {"__builtins__": {}}, {})
            except Exception:
                continue
            if isinstance(val, (int, float)):
                return str(int(val)) if float(val).is_integer() else str(val)
        return ""

    def _answer(self, question: str) -> tuple:
        if self._backend_answer:
            return self._backend_answer, self._backend_name
        if self.registry is None:
            _local = self._local_deterministic_answer(question)
            return (_local, "local-deterministic") if _local else ("", "")
        try:
            from dgtf_engine.sa import backend_dispatch as bd
            ctx = dict(self.ctx)
            ctx.setdefault("root", ".")
            planned = bd.plan(question, ctx, self.registry)
            out = bd.dispatch(question, ctx, self.registry, planned=planned)
        except Exception:
            return "", ""
        # ★ [SA V0.16.15] 保留 dispatch 的 L6 接管标记/元数据，供 sa_core
        #   回传 arch；此前只取 answer/name，arch 会把这次 run 再记成
        #   backend|dgtf_native 伪样本与重复 backend Q。
        self._backend_meta = dict((out or {}).get("meta") or {})
        _acct = dict(self._backend_meta.get("l6_accounting") or {})
        if _acct:
            self.accounting = _acct
        if not (out or {}).get("ok"):
            _local = self._local_deterministic_answer(question)
            return (_local, "local-deterministic") if _local else ("", "")
        answer = str((out or {}).get("answer") or "").strip()
        name = str((out or {}).get("backend") or "")
        if not answer:
            _local = self._local_deterministic_answer(question)
            if _local:
                answer, name = _local, "local-deterministic"
        if answer:
            self._backend_answer = answer
            self._backend_name = name
        return answer, name

    def _artifacts(self, entry: str, answer: str) -> dict:
        if entry == "1":
            return {
                "answer_set": [{"label": "partial", "answer": answer,
                                "citations": [], "confidence": 0.6}],
                "abstentions": [],
                "coverage": 0.5,
                "citations": [],
                "debt_set": [],
            }
        if entry == "both":
            return {
                "synthesis": answer,
                "argument_graph": {"claims": [], "defeated": [],
                                   "undecided": []},
                "tension_set": [],
                "defeated_claims": [],
            }
        if entry == "all":
            return {
                "decision": answer,
                "actions": [{"action": "交付可选后端答案", "owner": "SA",
                             "deadline": "本轮", "acceptance": "答案非空",
                             "rollback": "无副作用/可重跑"}],
                "not_do": ["不伪造 native 四层来源"],
                "residual_risks": ["可选后端答案未经 native 四层完整验证"],
                "provenance": ["optional_backend"],
                "confidence": 0.6,
            }
        raise ValueError("optional backend cannot execute layer 0")

    def _result(self, entry: str, context: dict) -> LayerResult:
        answer, name = self._answer(str(context.get("question") or ""))
        if not answer:
            raise RuntimeError("optional_backend_empty")
        rounds = int((context.get("rounds") or {}).get(entry, 0)) + 1
        art = self._artifacts(entry, answer)
        state = LayerState(entry, rounds=rounds, status="done",
                           confidence=0.6, flags=["optional_backend"])
        result = LayerResult(entry, art, state, calls=1, tokens=0,
                             flags=["optional_backend"],
                             provenance=["backend:" + (name or "?")])
        validate_result(LAYER_CONTRACTS[entry], result)
        return result

    def execute(self, entry: str, context: dict) -> LayerResult:
        entry = str(entry)
        # No primary LLM: layer 0 must not ask a null LLM to run tools/JSON.
        if entry == "0" and self._no_primary_llm():
            return self._fallback0.execute(entry, context)
        if self._should_use(entry, context):
            try:
                result = self._result(entry, context)
                self._used.append({"layer": entry,
                                   "backend": self._backend_name})
                return result
            except Exception:
                pass
        try:
            return self.primary.execute(entry, context)
        except Exception:
            self._failed = True
            if entry == "0":
                return self._fallback0.execute(entry, context)
            try:
                result = self._result(entry, context)
                self._used.append({"layer": entry,
                                   "backend": self._backend_name})
                return result
            except Exception:
                raise
