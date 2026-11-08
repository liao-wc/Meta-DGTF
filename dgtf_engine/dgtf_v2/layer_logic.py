# -*- coding: utf-8 -*-
"""V2 层内部逻辑移植：对偶判断 / 自省回流 / 层读数。

不依赖 V1 引擎；只把 V1 每层内部最关键的三个动作搬进 V2。
"""
from __future__ import annotations

import json
import re


DUAL_SYSTEM = """你是【对偶判断者】，按 V1 道生判断协议工作。
四个维度独立作答：从阴看、从阳看、属性、位置。
不要回看前一个答案迁就后一个；不一致是常态，不一致处是 & 的出生地。
both 只在真的看不出偏向时使用，不要为省事两端都填 both。
严格输出 JSON：
{"judgments":[{"idx":1,"yin":"0|1|both","yang":"0|1|both","attribute":"0|1|both","position":"0|1|both","why_position":"≤30字"}]}"""

SELF_CHECK_SYSTEM = """你是【层内自省者】，只检查本层本轮产物，不重写内容。
检查：是否复述/凑数/空话；是否回应本层锚点；是否该裁未裁；悬置与线头是否混装。
严格输出 JSON：
{"verdict":"ok|warn|bad","issues":["≤60字"],"carry":["下一圈必须回应的硬约束，≤80字"],"next_focus":"≤40字"}"""


def _candidates(data):
    for k in ("candidates", "answer_set"):
        v = data.get(k) if isinstance(data, dict) else None
        if isinstance(v, list) and v:
            return [x for x in v if isinstance(x, dict)]
    return []


class LayerLogic:
    def __init__(self, llm, enabled: bool = True,
                 judge_final_only: bool = True):
        self.llm = llm
        self.enabled = bool(enabled)
        self.judge_final_only = bool(judge_final_only)

    def run(self, entry: str, data: dict, ctx: dict,
            round_no: int, total: int) -> dict:
        if not self.enabled or not isinstance(data, dict):
            return data
        data = dict(data)
        self._readings(entry, data, round_no)
        self._self_check(entry, data, ctx, round_no, total)
        if (not self.judge_final_only) or int(round_no) >= int(total):
            self._dual_judge(entry, data, ctx)
        return data

    def _readings(self, entry, data, round_no):
        cands = _candidates(data)
        data["_readings"] = {
            "round": int(round_no),
            "candidates": len(cands),
            "amps": len(data.get("amps") or []),
            "suspensions": len(data.get("suspensions") or []),
            "tensions": len(data.get("tension_set") or []),
            "rendered_chars": len(str(data.get("rendered") or "")),
        }

    def _self_check(self, entry, data, ctx, round_no, total):
        try:
            system = SELF_CHECK_SYSTEM
            user = ("【层】%s\n【圈】%d/%d\n【问题】\n%s\n\n"
                    "【本圈 JSON】\n%s\n\n只输出 JSON。" % (
                        entry, int(round_no), int(total),
                        str(ctx.get("question") or "")[:2000],
                        json.dumps(data, ensure_ascii=False)[:9000]))
            raw = self.llm.call(system, user, 0.2, 900, json_mode=True,
                                stage="v2_layer_selfcheck_%s" % entry,
                                cost_stage="v2_layer_internal")
            obj = _parse(raw)
            data["_self_check"] = obj
            if isinstance(obj.get("carry"), list):
                data["_carry"] = [str(x)[:160] for x in obj["carry"][:4]]
        except Exception as exc:  # noqa: BLE001
            data["_self_check"] = {"verdict": "unknown",
                                   "error": "%s: %s" % (type(exc).__name__, exc)}

    def _dual_judge(self, entry, data, ctx):
        cands = _candidates(data)
        if not cands:
            data["_dual_judge"] = {"judgments": [], "note": "no_candidates"}
            return
        try:
            body = "\n".join("%d. %s" % (i + 1,
                str(c.get("desc") or c.get("answer") or c.get("question") or c)[:220])
                for i, c in enumerate(cands[:30]))
            user = ("【问题】\n%s\n\n【候选】\n%s\n\n只输出 JSON。" % (
                str(ctx.get("question") or "")[:2000], body))
            raw = self.llm.call(DUAL_SYSTEM, user, 0.2, 1800, json_mode=True,
                                stage="v2_layer_judge_%s" % entry,
                                cost_stage="v2_layer_internal")
            obj = _parse(raw)
            jmap = {}
            for j in (obj.get("judgments") or []):
                if isinstance(j, dict):
                    try:
                        jmap[int(j.get("idx"))] = j
                    except (TypeError, ValueError):
                        continue
            amps = []
            for i, c in enumerate(cands, 1):
                j = jmap.get(i) or {}
                c["yin"] = str(j.get("yin") or "0")
                c["yang"] = str(j.get("yang") or "1")
                c["attribute"] = str(j.get("attribute") or c.get("yin") or "0")
                c["position"] = str(j.get("position") or "0")
                c["why_position"] = str(j.get("why_position") or "")[:160]
                if c["position"] == "both" or c.get("yin") != c.get("yang"):
                    amps.append({"desc": c.get("desc") or c.get("answer") or "",
                                 "why": c.get("why_position") or ""})
            data["_dual_judge"] = {"judgments": list(jmap.values()),
                                   "hit": len(jmap), "n": len(cands)}
            data["amps"] = list(data.get("amps") or []) + amps
        except Exception as exc:  # noqa: BLE001
            data["_dual_judge"] = {"error": "%s: %s" % (type(exc).__name__, exc)}


def _parse(raw):
    s = str(raw or "").strip()
    try:
        d = json.loads(s)
        return d if isinstance(d, dict) else {}
    except Exception:  # noqa: BLE001
        m = re.search(r"\{.*\}", s, re.S)
        if not m:
            return {}
        try:
            d = json.loads(m.group(0))
            return d if isinstance(d, dict) else {}
        except Exception:  # noqa: BLE001
            return {}
