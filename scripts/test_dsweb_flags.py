# -*- coding: utf-8 -*-
"""deepseek_web 思考/联网开关判据。

实测结论（2026-11-17）：
  · 两个开关是 **toggle**（盲点会把开着的关掉）→ 必须结果驱动，不能无条件点。
  · 两开关 **互斥**（开智能搜索会关掉深度思考）→ 必须二选一，不能同时点。
  · 「已思考（用时 N 秒）」是深度思考生效的硬标志（_extract 会剔除它，故用原始快照判定）。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
SRC = (ROOT / "dgtf_super_agent" / "src" / "deepseek_web_backend.py").read_text(encoding="utf-8")


def test_no_blind_click():
    """不得无条件点开关：必须先看状态记录。"""
    assert "_flags_load()" in SRC, "缺开关状态读取"
    assert "if _flags.get(_flag) is True:" in SRC, "已知开启时未跳过（会点成关）"
    assert "if _flags.get(_flag) is None:" in SRC, "未知状态未跳过（首轮应先用结果判定）"


def test_toggle_aware_mutex():
    """两开关互斥：必须二选一，不得同时点。"""
    assert "deepseek_web_mode" in SRC, "缺模式选择"
    assert '_mode == "search"' in SRC, "未按模式切换目标开关"
    # 只能点一个：pairs 是单元素元组
    assert '((("智能搜索", "smart_search"),) if _mode == "search"' in SRC, \
        "未实现互斥二选一"


def test_verified_by_result():
    """用回复里的「已思考」判定真实状态并写回。"""
    assert '"已思考" in _raw' in SRC, "未用回复标记判定深度思考"
    assert "_flags_save(_flags0)" in SRC, "判定结果未写回状态文件"


def test_dom_refresh_after_flag():
    """点开关后必须重取输入框 node（否则 stale 导致等空超时）。"""
    i_flag = SRC.find("flag_on")
    i_refresh = SRC.find("点开关会让页面重渲染")
    assert i_refresh > i_flag > -1, "点开关后未重新取输入框 node"
    assert 'time.sleep(1.4)' in SRC, "点开关后等待不足（重渲染动画）"


def test_state_file_isolation():
    """状态文件必须在 dgtf_memory 下，且用 __file__ 定位（不依赖 _root 定义顺序）。"""
    assert 'dgtf_memory' in SRC and 'deepseek_web_flags.json' in SRC
    assert 'parents[2]' in SRC, "状态文件路径未用 __file__ 定位"


def test_dispatch_still_has_dsh():
    """DSH 仍在降级链里（可用性由 dsh_client.available 决定）。"""
    from dgtf_super_agent.src.backend_dispatch import plan
    from dgtf_super_agent.src.backend_impls import build_registry
    p = plan("你好", {}, build_registry({}))
    assert "dsh" in p["chain"], "DSH 未在调度链中"


if __name__ == "__main__":
    for fn in (test_no_blind_click, test_toggle_aware_mutex, test_verified_by_result,
               test_dom_refresh_after_flag, test_state_file_isolation,
               test_dispatch_still_has_dsh):
        fn()
    print("deepseek_web flags: PASS")
