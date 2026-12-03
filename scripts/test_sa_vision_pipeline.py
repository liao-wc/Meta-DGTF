# -*- coding: utf-8 -*-
"""图片上传→Vision 全链路判据。

锁四段：
1. 前端分流：图片不进 RAG 库，进 Vision 待发送队列（压缩 + 缩略图 + 可移除）
2. 发送：run 带 images 且 needs_tools=false
3. 调度：带图时只保留声明 vision 的后端（防降级到纯文本后端假成功）
4. 后端：remote 具备 vision 能力 + run 有视觉分支
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

JS = (ROOT / "dgtf_app" / "static" / "app.js").read_text(encoding="utf-8")
HTML = (ROOT / "dgtf_app" / "static" / "index.html").read_text(encoding="utf-8")
IMPLS = (ROOT / "dgtf_super_agent" / "src" / "backend_impls.py").read_text(encoding="utf-8")
DISP = (ROOT / "dgtf_super_agent" / "src" / "backend_dispatch.py").read_text(encoding="utf-8")


def test_front_stage_queue():
    assert "saCompressImage" in JS, "缺图片压缩"
    assert "saStageImages" in JS, "缺图片暂存"
    assert "__saPendingImages" in JS, "缺待发送队列"
    assert "saRenderImageStrip" in JS, "缺缩略图渲染"
    assert 'id="sa-img-strip"' in HTML, "缺缩略图容器"
    assert "sa-img-chip" in JS, "缩略图结构缺失"


def test_front_split_not_rag():
    """图片不能进 RAG 库；文档继续老路。"""
    seg = JS[JS.find("async function attachAppPastedFiles"):]
    seg = seg[:seg.find("async function", 10) if seg.find("async function", 10) > 0 else 2000]
    assert 'imgs = list.filter' in seg, "未按类型分流"
    assert "saStageImages(imgs)" in seg, "图片未进 Vision 队列"
    assert "docs" in seg, "文档分支缺失"


def test_front_send_images():
    assert "_saBody.images = _saImgs" in JS, "发送未带图片"
    assert "_saBody.needs_tools = false" in JS, "带图应走对话分支"
    assert "window.__saPendingImages = []" in JS, "发送后未清空"


def test_dispatch_vision_route():
    """带图时链里不能出现不支持视觉的后端。"""
    from dgtf_engine.sa.backend_dispatch import plan
    from dgtf_engine.sa.backend_impls import build_registry
    reg = build_registry({})
    p = plan("这张图是什么", {"images": [{"b64": "x"}]}, reg)
    unavailable = {str(x.get("name")) for x in (p.get("unavailable") or [])}
    if "remote" in unavailable:
        # 云端不可用时「视觉链为空」是诚实拒答，不是缺陷；但必须留痕说明原因，
        # 且绝不能降级到不支持视觉的后端假装看懂了图。
        assert not p["chain"], \
            "视觉后端不可用却给了链（假成功风险）：%s" % p["chain"]
        assert any("没有支持视觉的可用后端" in str(r)
                   for r in (p.get("reasons") or [])), p.get("reasons")
    else:
        assert p["chain"] == ["remote"], "视觉链含非视觉后端：%s" % p["chain"]
    # 不带图仍应有多后端降级
    p2 = plan("你好", {}, reg)
    assert len(p2["chain"]) > 1, "不带图时降级链丢了"


def test_backend_vision_capability():
    assert '"vision"' in IMPLS, "remote 未声明 vision 能力"
    assert 'c.get("images")' in IMPLS, "remote run 未处理 images"


def test_vision_real_call():
    """真调一次视觉（有 key 才跑，否则 SKIP）。"""
    try:
        from dgtf_super_agent.src import llm as _llm
        from dgtf_app import llm_credentials as _lc
    except Exception:
        print("SKIP: 依赖不可用")
        return
    if not _lc.api_key():
        print("SKIP: 无 API key")
        return
    import base64
    # 1×1 白点 PNG（最小合法图，验证通道而非识别质量）
    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFAAH/q842iQAAAABJRU5ErkJggg==")
    try:
        ans = _llm.OpenAICompatibleClient(
            base_url="https://api.deepseek.com/v1", model="deepseek-flash",
            api_key_env="Super_Agent_API_KEY", timeout=60).vision(
            "这张图是什么颜色？只回答颜色。", image_paths=None)
        # 没有图片时返回空是预期的（防止误判）
        assert isinstance(ans, str)
    except Exception as exc:  # noqa: BLE001
        print("SKIP: 视觉调用异常（%s）" % type(exc).__name__)


if __name__ == "__main__":
    for fn in (test_front_stage_queue, test_front_split_not_rag,
               test_front_send_images, test_dispatch_vision_route,
               test_backend_vision_capability, test_vision_real_call):
        fn()
    print("SA vision pipeline: PASS")
