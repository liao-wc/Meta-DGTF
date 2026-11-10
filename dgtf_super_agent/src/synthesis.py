# -*- coding: utf-8 -*-
"""团队结果汇总：总 Agent 对四子结果做裁决/收束。"""
from __future__ import annotations


class TeamSynthesizer:
    PRIORITY = ("all", "both", "1", "0")

    def synthesize(self, result: dict) -> dict:
        result = dict(result or {})
        phases = dict(result.get("phases") or result.get("phase_results") or {})
        sm = dict(result.get("state_machine") or {})
        total = dict(result.get("total") or {})
        if not phases:
            for s in (total.get("steps") or []):
                sid = str(s.get("step_id") or "")
                if sid:
                    phases[sid] = {"summary": s.get("summary") or "",
                                   "ok": bool(s.get("ok"))}
        executed = list(sm.get("executed") or [])
        order = list(result.get("chain_order") or executed)

        answer = ""
        answer_from = ""
        for p in self.PRIORITY:
            rep = phases.get(p) or {}
            txt = str(rep.get("summary") or rep.get("answer") or "").strip()
            if txt:
                answer, answer_from = txt, p
                break
        if not answer:
            answer = str(total.get("answer") or "")

        evidence = []
        unresolved = []
        for p, rep in phases.items():
            for ev in (rep.get("evidence") or []):
                evidence.append({"phase": p, "evidence": ev})
            for c in (rep.get("carry") or []):
                unresolved.append({"phase": p, "carry": c})
        skipped = [p for p in ("0", "1", "both", "all")
                   if p not in executed
                   and p not in (order or [])]
        return {
            "schema": "meta_dgtf_agent.team_synthesis.v1",
            "answer": answer,
            "answer_from": answer_from,
            "chain_order": order,
            "executed": executed,
            "skipped": skipped,
            "evidence": evidence[:40],
            "unresolved": unresolved[:40],
            "status": total.get("status"),
            "stop_reason": total.get("stop_reason") or sm.get("stop_reason"),
            "signals": dict(sm.get("state") or {}),
        }
