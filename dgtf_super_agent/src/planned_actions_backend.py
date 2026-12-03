# -*- coding: utf-8 -*-
"""规划后端：把自然语言任务变成**受控的**动作清单并执行。

链路：DeepSeek 网页版（已登录、零 API）当规划器 → 输出 JSON 动作 →
走与人工动作**完全相同**的白名单校验 → 确定性执行 → 全程留痕。

安全边界：模型只提"建议"，不拥有权限。`validate_action` 的 op 白名单、
路径白名单（tmp/ 与 dgtf_memory/）、大小上限、`..`/绝对路径拒绝，一个都不少；
模型说要写 `docs/x.md` 或跑 `del` 一律被拒，并让调度层降级。
"""
from __future__ import annotations

import json
from pathlib import Path

from dgtf_engine.sa.backend_dispatch import (BackendPort, BackendResult, KIND_HYBRID, COST_FREE)

ROOT = Path(__file__).resolve().parent.parent.parent
MAX_ACTIONS = 8

PLANNER_PROMPT = """只输出JSON数组不要别的：[{"op":"mkdir","path":"tmp/a"}]。op可用write_file/append_file/mkdir/edit_file/copy_file/delete_file/run_cmd；路径只能tmp/或dgtf_memory/。任务：{task}"""


def parse_actions(text) -> list:
    """从模型回复里抠出动作数组。容忍 ```json 包裹与前后说明文字。"""
    s = str(text or "").strip()
    s = s.replace("```json", "").replace("```JSON", "").replace("```", "")
    start, end = s.find("["), s.rfind("]")
    if start < 0 or end <= start:
        return []
    try:
        obj = json.loads(s[start:end + 1])
    except Exception:  # noqa: BLE001
        return []
    if not isinstance(obj, list):
        return []
    return [x for x in obj if isinstance(x, dict)][:MAX_ACTIONS]


class PlannedActionsBackend(BackendPort):
    name = "planned_actions"
    kind = KIND_HYBRID
    capabilities = ("plan", "tools", "chat")
    cost = COST_FREE

    def __init__(self, planner=None, wait_s: float = 45.0):
        self._planner = planner
        self.wait_s = float(wait_s or 45.0)

    def available(self, ctx):
        if (ctx or {}).get("allow_planning") is not True:
            return False, ("任务规划默认关闭：网页版在长会话下 DOM 快照会截断回复，"
                           "实测 40s 必败；需要新会话时传 allow_planning=true")
        if (ctx or {}).get("actions"):
            return False, "已有显式动作清单，走 actions 后端"
        return True, ""

    def _planner_for(self, ctx: dict):
        if self._planner is not None:
            return self._planner
        from dgtf_engine.sa.deepseek_web_backend import DeepSeekWebBackend
        return DeepSeekWebBackend(wait_s=float(
            (ctx or {}).get("web_wait_s") or self.wait_s))

    def run(self, task, ctx=None, emit=None):
        emit = emit or (lambda ev: None)
        from dgtf_engine.sa import executor_port as ep
        c = dict(ctx or {})
        root = str(c.get("root") or ROOT)
        prompt = PLANNER_PROMPT.replace("{task}", str(task or "")[:1500])
        try:
            planned = self._planner_for(c).run(prompt, c, emit=emit)
        except Exception as exc:  # noqa: BLE001
            return BackendResult(False, note="规划器异常：%s" % str(exc)[:200])
        if not planned.ok:
            return BackendResult(False, note="规划失败：" + str(planned.note)[:200])
        acts = parse_actions(planned.answer)
        emit({"type": "plan", "count": len(acts),
              "ops": [str(a.get("op") or "") for a in acts]})
        if not acts:
            return BackendResult(False, note="规划器没有产出可用动作",
                                 answer=str(planned.answer)[:400])
        notes, outputs = [], []
        for a in acts:
            ok, why = ep.validate_action(a)
            if not ok:
                emit({"type": "plan_reject", "action": a, "why": why})
                return BackendResult(False, note="规划动作被白名单拒绝：" + why)
            det = {}
            ok, note = ep.apply_action(
                root, a, detail=det,
                permission=str((ctx or {}).get("permission")
                               or "workspace-write"))
            emit({"type": "plan_action", "action": a, "ok": bool(ok), "note": note})
            notes.append(note)
            if det.get("output"):
                outputs.append(str(det["output"]))
            if not ok:
                return BackendResult(False, note="执行失败：" + note,
                                     output="\n".join(outputs))
        return BackendResult(True, answer="\n".join(notes), progress=True,
                             note="规划并完成 %d 条动作" % len(acts),
                             output="\n".join(outputs),
                             meta={"planned_actions": acts})
