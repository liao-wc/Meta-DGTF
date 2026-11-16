# -*- coding: utf-8 -*-
"""判据：Super Agent「查看执行过程」前端链路完整（不回退）。"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

JS = (ROOT / "dgtf_app" / "static" / "app.js").read_text(encoding="utf-8")


def test_others_group_rendered():
    """_saRenderDshStyleTimeline 必须渲染 others（dispatch 事件不丢）。"""
    marker = "sa-grp-step"
    assert marker in JS, "通用步骤组未渲染：dispatch_plan/attempt 会丢"


def test_current_run_timeline_used():
    """startUnifiedSaHome 的 _render 必须用本次 run.timeline 渲染过程。"""
    assert "sa-local-process" in JS, "回复卡片缺本地过程区"
    assert "Array.isArray(run.timeline)" in JS, "过程区未用本次 run.timeline"
    assert "sa-toggle-process" in JS, "缺查看执行过程按钮"


if __name__ == "__main__":
    test_others_group_rendered()
    test_current_run_timeline_used()
    print("SA process view: PASS")
