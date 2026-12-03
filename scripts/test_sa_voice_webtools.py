# -*- coding: utf-8 -*-
"""本轮 6 项改动判据（用户 2026-11-17 11:12 要求）。

1. DeepSeek 网页版两开关可同时开、点击是 toggle、开是高亮 → 默认不点
2. web_tools（服务端联网工具）已接入
3. DSH 提速（轮询 0.4s / limit 120 / mode=now / 耗时分解）
4. DSH 走完整会话工具链（/api/dsh/direct → _dsh_current_prompt）
5. TTS/ASR 用官方 /v1/tools/tts|asr
6. 语音按钮在回形针旁
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DSWEB = (ROOT / "dgtf_super_agent" / "src" / "deepseek_web_backend.py").read_text(encoding="utf-8")
IMPLS = (ROOT / "dgtf_super_agent" / "src" / "backend_impls.py").read_text(encoding="utf-8")
LLM = (ROOT / "dgtf_super_agent" / "src" / "llm.py").read_text(encoding="utf-8")
DSH = (ROOT / "dgtf_super_agent" / "src" / "dsh_client.py").read_text(encoding="utf-8")
OT = (ROOT / "dgtf_super_agent" / "src" / "official_tools.py").read_text(encoding="utf-8")
SERVER = (ROOT / "dgtf_app" / "server.py").read_text(encoding="utf-8")
HTML = (ROOT / "dgtf_app" / "static" / "index.html").read_text(encoding="utf-8")
JS = (ROOT / "dgtf_app" / "static" / "app.js").read_text(encoding="utf-8")


def test_dsweb_default_no_click():
    """两开关默认都开、点击 toggle ⇒ 默认绝不点，只在记录为关时点一次。"""
    assert 'if _flags.get("deep_think") is False:' in DSWEB, "未按记录决定是否点"
    # 不得再有「互斥二选一」（那是错判）
    assert "deepseek_web_mode" not in DSWEB or "互斥" not in DSWEB, "仍残留互斥二选一"
    assert "默认**绝不点**" in DSWEB or "默认绝不点" in DSWEB.replace("*", ""), "缺默认不点的说明"


def test_dsweb_verified_by_marker():
    """用回复里的「已思考」判定真实状态。"""
    assert '"已思考" in _raw' in DSWEB
    assert "_flags_save(_flags0)" in DSWEB


def test_web_tools_wired():
    """web_tools 服务端工具：声明 + 不设 tool_choice + 提取来源。"""
    assert "deepseek_web_search" in IMPLS, "未声明联网工具"
    assert "deepseek_read_url" in IMPLS, "未声明读链接工具"
    assert "server_tool_calls" in IMPLS, "未提取工具轨迹"
    assert '"url_citation"' in IMPLS, "未提取引用"
    # llm 层：服务端工具不能设 tool_choice
    assert "deepseek_" in LLM and "tool_choice" in LLM
    assert "server_tool_calls=message.get" in LLM, "未返回 server_tool_calls"


def test_dsh_faster():
    """DSH 提速：轮询更密、payload 更小、立即插话、有耗时分解。"""
    assert "def submit(task, timeout=240, poll=0.4)" in DSH, "轮询未提速到 0.4s"
    assert "limit=120" in DSH, "payload 未缩小"
    assert '"mode": "now"' in DSH, "未用立即插话"
    assert "elapsed_ms" in DSH, "缺耗时分解"


def test_dsh_full_toolchain():
    """DSH 走完整会话（不是简化模式）：后端路由到 _dsh_current_prompt。"""
    assert 'if p == "/api/dsh/direct"' in SERVER
    i = SERVER.find('if p == "/api/dsh/direct"')
    seg = SERVER[i:i + 700]
    assert "_dsh_current_prompt" in seg, "未走完整 DSH 会话"


def test_tts_asr_official_endpoints():
    """语音必须用官方 /v1/tools/tts 与 /v1/tools/asr。"""
    assert "/v1/tools/tts" in OT, "TTS 未用官方端点"
    assert "/v1/tools/asr" in OT, "ASR 未用官方端点"
    assert "voice_id" in OT, "TTS 缺 voice_id"
    # 只查代码行（注释里说明"不是旧端点"是允许的）
    for _line in OT.splitlines():
        _s = _line.strip()
        if _s.startswith("#") or "（不是" in _s or _s.startswith("·"):
            continue
        assert "audio/speech" not in _s and "audio/transcriptions" not in _s, \
            "仍残留旧端点：" + _s[:80]


def test_voice_buttons_beside_paperclip():
    """语音按钮必须在输入框、紧邻回形针。"""
    assert 'id="sa-tts-btn"' in HTML and 'id="sa-asr-btn"' in HTML, "缺语音按钮"
    i_clip = HTML.find('id="attach-btn"')
    i_tts = HTML.find('id="sa-tts-btn"')
    i_asr = HTML.find('id="sa-asr-btn"')
    assert 0 < i_clip < i_tts < i_asr, "按钮顺序不是 回形针→朗读→录音"
    assert "saSpeakLast" in JS and "saToggleRecord" in JS, "缺语音交互逻辑"
    assert "saEncodeWav" in JS, "缺 WAV 编码（官方 ASR 只收 WAV/Ogg）"


def test_voice_api_routes():
    assert '"/api/sa/tts"' in SERVER and '"/api/sa/asr"' in SERVER


def test_tts_asr_roundtrip_real():
    """真跑 TTS→ASR 闭环（无 key/网络不通 SKIP）。"""
    from dgtf_engine.sa import official_tools as _ot
    if not _ot._key():
        print("SKIP: 无 API key")
        return
    raw, st = _ot.tts("语音闭环测试", voice="stella")
    if not raw:
        print("SKIP: TTS 不可用（%s）" % st)
        return
    import tempfile
    import os
    fd, p = tempfile.mkstemp(suffix=".wav")
    with os.fdopen(fd, "wb") as f:
        f.write(raw)
    try:
        txt, st2 = _ot.asr(p)
    finally:
        try:
            os.unlink(p)
        except Exception:
            pass
    if st2 != "ok":
        print("SKIP: ASR 不可用（%s）" % st2)
        return
    assert "语音" in txt or "测试" in txt, "ASR 未正确识别：%r" % txt


if __name__ == "__main__":
    for fn in (test_dsweb_default_no_click, test_dsweb_verified_by_marker,
               test_web_tools_wired, test_dsh_faster, test_dsh_full_toolchain,
               test_tts_asr_official_endpoints, test_voice_buttons_beside_paperclip,
               test_voice_api_routes, test_tts_asr_roundtrip_real):
        fn()
    print("SA voice+webtools+dsweb+ds: PASS")
