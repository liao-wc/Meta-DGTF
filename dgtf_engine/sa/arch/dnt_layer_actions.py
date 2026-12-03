# -*- coding: utf-8 -*-
"""Turn runtime layer gaps into concrete evidence-producing actions."""
from __future__ import annotations

LAYER_ACTIONS = {
    "4": {"need": "DNT trace", "hint": "在结果中保留 DNT plan/trace（state/support/phase）"},
    "5": {"need": "工具执行证据", "hint": "必须调用 shell/file_write/file_patch/write_run 之一并返回 returncode 或文件变更"},
    "6": {"need": "输出/答案", "hint": "必须产生 answer 或 output 字段"},
    "7": {"need": "审计证据行", "hint": "工具证据需包含 command/path/returncode/output_head"},
    "9": {"need": "verifier passed", "hint": "执行后必须通过 verifier，不得跳过验收"},
    "10": {"need": "失败归因/外部验证留痕", "hint": "失败时保留 layer_attribution 与 evidence"},
}


def hints(missing_layers) -> list:
    out = []
    for layer in (missing_layers or []):
        lid = str(layer)
        item = LAYER_ACTIONS.get(lid)
        if item:
            out.append("L%s %s：%s" % (lid, item["need"], item["hint"]))
    return out
