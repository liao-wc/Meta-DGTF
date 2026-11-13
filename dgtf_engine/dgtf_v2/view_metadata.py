# -*- coding: utf-8 -*-
"""I5 元数据补全：确保每个已执行层 view 有 rounds_run/rounds_cap/stop_reason。

[层目标收口] 由 trace 反推出来的「已执行」层同样要有 goal_verdict / goal_now：
否则 views[L].rounds_run>0 却 goal_verdict=null、goal_now 缺失，真实产物回验
（tests_layer_goal E2 / tests_layer_goal_all G2）会判红——「跑了却没说法」
正是该判据要拦的形态（实测 213 包里修行层 211 个空白）。

★ 读数真值只能由引擎算：本模块不复制 layer_goal_readings，而是由调用方注入
  （readings=layer_goal_readings）。注入时按离线复算值落盘 goal_now 并从同一
  读数渲染 verdict（与引擎收尾刷新同源）；未注入时只写可指认的未测出原因，
  不冒充读数。
"""
from typing import Any, Callable, Optional

#: 与引擎 _LG_KEYS / _LG_LABELS 同语义（此处只做兜底渲染，不参与读数）。
_LG_LABELS = {"0": "修行·挖尽", "1": "研究·收敛",
              "both": "对撞·融合", "all": "元·结晶"}
_LG_KEYS = {"0": "excavate", "1": "settle", "both": "fuse", "all": "crystallize"}
#: 与引擎 _LG_HINT 同语义（只影响渲染文案）。
_LG_HINT = {"excavate": "（边际新增率·趋零即挖尽）"}

#: 重建层的统一说法：没自然跑完，原因可指认。
_RECON_WHY = "oracle跳转：本层未自然执行，无裁决读数"


def _render_verdict(layer: str, goal_now: Optional[dict],
                    why: str) -> str:
    label = _LG_LABELS.get(str(layer), str(layer))
    key = _LG_KEYS.get(str(layer), "target")
    val = None
    if isinstance(goal_now, dict):
        val = goal_now.get(key)
    if val is None:
        return "本层目标（%s）：%s=未测出（%s）" % (label, key, why)
    try:
        return "本层目标（%s）：%s=%.3f%s" % (
            label, key, float(val), _LG_HINT.get(key, ""))
    except (TypeError, ValueError):
        return "本层目标（%s）：%s=未测出（读数不可数值化）" % (label, key)


def _fresh_readings(readings: Optional[Callable], layer: str,
                    view: dict) -> dict:
    if not callable(readings):
        return {}
    try:
        got = readings({str(layer): view}) or {}
        row = got.get(str(layer)) or {}
        return dict(row) if isinstance(row, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def fill_missing_view_metadata(result: dict,
                               readings: Optional[Callable] = None) -> dict:
    views = result.get("views") or {}
    ls = result.get("layer_scheduler") or {}
    tr = [x for x in (ls.get("trace") or []) if isinstance(x, dict)]
    executed = [x for x in tr if x.get("action") == "executed"]
    for layer, view in list(views.items()):
        if not isinstance(view, dict):
            continue
        rounds = int(view.get("rounds_run") or 0)
        if rounds <= 0:
            rows = [x for x in executed if str(x.get("layer")) == str(layer)]
            rounds = max(1, len(rows))
            view["rounds_run"] = rounds
            view["rounds_cap"] = max(rounds, int(view.get("rounds_cap") or 0) or rounds)
            view["stop_reason"] = "oracle跳转：元数据由已执行 trace 补全（非自然停）"
            view["metadata_reconstructed"] = True
        fresh = _fresh_readings(readings, layer, view)
        if fresh and not view.get("goal_now"):
            view["goal_now"] = fresh
        if not str(view.get("goal_verdict") or "").strip():
            view["goal_verdict"] = _render_verdict(
                layer, view.get("goal_now") or fresh, _RECON_WHY)
    # I5 真正读的是 decision_trace.layers：进入层必须有 rounds/stop。
    dt = result.get("decision_trace")
    if isinstance(dt, dict):
        dlayers = dt.get("layers")
        if isinstance(dlayers, dict):
            for layer, row in list(dlayers.items()):
                if not isinstance(row, dict) or not row.get("entered"):
                    continue
                if not int(row.get("rounds") or 0):
                    rows = [x for x in executed if str(x.get("layer")) == str(layer)]
                    row["rounds"] = max(1, len(rows))
                if not str(row.get("stop") or "").strip():
                    row["stop"] = "oracle跳转：元数据由已执行 trace 补全（非自然停）"
                    row["metadata_reconstructed"] = True
    if views:
        result["views"] = views
    return result
