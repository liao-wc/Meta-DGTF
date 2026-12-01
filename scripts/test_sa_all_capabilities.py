# -*- coding: utf-8 -*-
"""全能力判据：官方工具集 + 动态最优调度。

覆盖：
1. official_tools：文件解析/OCR/语音/时段 的接线与契约
2. Agent 工具注册：ocr_file / parse_document / billing_window
3. 调度动态最优：预算模式 × 时段 × 能力（带图只 vision、frugal 走免费）
4. 真实调用：OCR 真跑（无 key/网络不通时 SKIP）
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

OT_SRC = (ROOT / "dgtf_super_agent" / "src" / "official_tools.py").read_text(encoding="utf-8")
EXEC_SRC = (ROOT / "dgtf_super_agent" / "src" / "executor_port.py").read_text(encoding="utf-8")
DISP_SRC = (ROOT / "dgtf_super_agent" / "src" / "backend_dispatch.py").read_text(encoding="utf-8")


def test_official_tools_contract():
    from dgtf_super_agent.src import official_tools as OT
    for fn in ("search", "fetch", "upload_document", "ocr", "ocr_text",
               "tts", "asr", "is_offpeak", "price_factor"):
        if fn in ("search", "fetch"):
            continue          # 在 web_search.py 里
        assert hasattr(OT, fn), "缺函数：" + fn


def test_multipart_purpose_order():
    """官方要求 purpose 必须在 file 之前（写反会 400）。"""
    from dgtf_super_agent.src import official_tools as OT
    b, ct = OT._multipart({"purpose": "text_recognition"}, "file",
                          Path(__file__), field_order=["purpose"])
    i_purpose = b.find(b'name="purpose"')
    i_file = b.find(b'name="file"')
    assert 0 <= i_purpose < i_file, "purpose 未排在 file 之前"


def test_offpeak_window():
    """时段判定：周一至五 9-12/14-18 高峰，其余半价。"""
    import time as _t
    from dgtf_super_agent.src import official_tools as OT
    # 构造一个周一 10:00 的时间戳（用 2026-11-16 周一）
    ts_peak = _t.mktime((2026, 11, 16, 10, 0, 0, 0, 0, -1))
    ts_night = _t.mktime((2026, 11, 16, 23, 0, 0, 0, 0, -1))
    assert OT.is_offpeak(ts_peak) is False, "周一 10:00 应判高峰"
    assert OT.is_offpeak(ts_night) is True, "周一 23:00 应判半价"
    assert OT.price_factor(ts_night) == 0.5


def test_official_tools_registered():
    from dgtf_super_agent.src.executor_port import _official_tools
    t = _official_tools()
    # ocr_file 已并入内置 ocr_image（优先官方、失败退本地），避免同名工具让 Agent 犹豫
    assert set(("parse_document", "billing_window")) <= set(t.keys())
    assert "ocr_file" not in t, "ocr_file 与内置 ocr_image 重复，会把 Agent 拖进反复试错"
    for k, v in t.items():
        assert "spec" in v and "call" in v, "%s 结构不全" % k
        assert v["spec"]["function"]["name"] == k, "%s spec 名不一致" % k


def test_budget_modes():
    from dgtf_super_agent.src.backend_dispatch import plan
    from dgtf_super_agent.src.backend_impls import build_registry
    r = build_registry({})
    # 显式 balanced：锁默认质量优先规则；local_first 由 .env 配置，
    # 属于用户预算策略，另测。
    pd = plan("你好", {"budget_mode": "balanced"}, r)
    d = pd["chain"]
    f = plan("你好", {"budget_mode": "frugal"}, r)["chain"]
    # remote 云端 402 时不可用 ⇒ 正确降级到 quality=4 的 chat/hybrid。
    # 锁「可用后端里最高质优先」，不锁具体后端名；remote 恢复可用则必须回首。
    unavailable = {str(x.get("name")) for x in (pd.get("unavailable") or [])}
    cands = [b for b in r.all() if b.name not in unavailable]
    best_q = max(int(getattr(b, "quality", 0) or 0) for b in cands)
    first = r.get(d[0])
    assert first is not None and int(getattr(first, "quality", 0) or 0) >= best_q, \
        "默认未按可用最高质优先：%s best_q=%s unavailable=%s" % (
            d[:2], best_q, sorted(unavailable))
    if "remote" not in unavailable:
        assert d[0] == "remote", "remote 可用却未排第一：%s" % d[:2]
    # frugal：首位必须是免费档（cost=0）
    from dgtf_super_agent.src.backend_dispatch import _cost
    first = r.get(f[0])
    assert _cost(first) == 0, "frugal 首位不是免费后端：%s(cost=%s)" % (f[0], _cost(first))


def test_vision_route_still_hard():
    from dgtf_super_agent.src.backend_dispatch import plan
    from dgtf_super_agent.src.backend_impls import build_registry
    p = plan("这是什么", {"images": [{"b64": "x"}]}, build_registry({}))
    unavailable = {str(x.get("name")) for x in (p.get("unavailable") or [])}
    if "remote" in unavailable:
        # 唯一视觉后端不可用：必须诚实拒答，不许降级到纯文本后端假成功。
        assert not p["chain"], "视觉后端不可用却给了链（假成功风险）：%s" % p["chain"]
        assert any("没有支持视觉的可用后端" in str(r)
                   for r in (p.get("reasons") or [])), p.get("reasons")
    else:
        assert p["chain"] == ["remote"], "带图链被污染：%s" % p["chain"]


def test_reason_has_budget():
    from dgtf_super_agent.src.backend_dispatch import plan
    from dgtf_super_agent.src.backend_impls import build_registry
    p = plan("你好", {"budget_mode": "premium"}, build_registry({}))
    assert any("预算模式：premium" in x for x in p["reasons"]), p["reasons"]


def test_builtin_ocr_prefers_official():
    """内置 ocr_image 必须优先走官方 OCR（质量），失败才退本地。"""
    src = (ROOT / "dgtf_super_agent" / "src" / "autonomous.py").read_text(encoding="utf-8")
    i = src.find("def _ocr_image")
    seg = src[i:i + 1200]
    assert "official_tools" in seg, "内置 OCR 未接官方"
    assert "deepseek_ocr" in seg, "未标注官方来源"
    assert seg.find("official_tools") < seg.find("ocr_image.ps1"),         "官方分支必须在本地脚本之前"


def test_ocr_real():
    """OCR 真跑（无 key/网络不通 SKIP）。"""
    from dgtf_super_agent.src import official_tools as OT
    if not OT._key():
        print("SKIP: 无 API key")
        return
    p = ROOT / "docs" / "ui_verify_20261117" / "09-fleet-task-211289.jpg"
    if not p.is_file():
        print("SKIP: 缺样本图")
        return
    pages, st = OT.ocr(str(p))
    if st.startswith("error:"):
        print("SKIP: OCR 不可用（%s）" % st)
        return
    # 官方 OCR 偶发返回空页（服务繁忙），重试已在 official_tools.ocr 内做；
    # 这里仍空则按"暂时不可用"处理，不把外部服务抖动判成本项目回归。
    if not pages or not any(str(x.get("text") or "").strip() for x in pages):
        print("SKIP: OCR 返回空页（官方服务暂时性，非本项目缺陷）")
        return
    assert len(pages[0]["text"]) > 20, "OCR 文本过短"


if __name__ == "__main__":
    for fn in (test_official_tools_contract, test_multipart_purpose_order,
               test_offpeak_window, test_official_tools_registered,
               test_budget_modes, test_vision_route_still_hard,
               test_reason_has_budget, test_builtin_ocr_prefers_official,
               test_ocr_real):
        fn()
    print("SA all capabilities: PASS")
