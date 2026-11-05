# -*- coding: utf-8 -*-
"""I5 元数据补全：确保每个已执行层 view 有 rounds_run/rounds_cap/stop_reason。"""
from typing import Any


def fill_missing_view_metadata(result: dict) -> dict:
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
    if views:
        result["views"] = views
    return result
