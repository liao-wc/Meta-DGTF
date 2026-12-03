# -*- coding: utf-8 -*-
"""满血版判据：多轮上下文 + 实时过程 + 联网能力。

三条独立能力各自有牙：
1. history：append/load/clear/上限/空值不污染
2. 过程：App emit 透传 + 执行器 search_fn/emit 接线（源码结构）
3. 联网：web_search 真跑（外网不通时 SKIP，不算假绿）
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_super_agent.src import history as H  # noqa: E402


def test_history_roundtrip():
    sid = "_judge_rt"
    H.clear(sid)
    assert H.history(session_id=sid) == [], "清空后仍读到历史"
    assert H.append("问一", "答一", session_id=sid)
    assert H.append("问二", "答二", session_id=sid)
    rows = H.history(session_id=sid)
    assert len(rows) == 4, "历史条数不对：%d" % len(rows)
    assert rows[0] == {"role": "user", "content": "问一"}
    assert rows[-1] == {"role": "assistant", "content": "答二"}
    H.clear(sid)


def test_history_rejects_empty():
    sid = "_judge_empty"
    H.clear(sid)
    assert not H.append("", "答", session_id=sid), "空任务不该入历史"
    assert not H.append("问", "  ", session_id=sid), "空答案不该入历史"
    assert H.history(session_id=sid) == []


def test_history_bounded():
    sid = "_judge_bound"
    H.clear(sid)
    for i in range(30):
        H.append("问%d" % i, "答%d" % i, session_id=sid)
    rows = H.history(session_id=sid, limit=12)
    assert len(rows) == 24, "上限失效：%d 条（应为 12 轮=24 条）" % len(rows)
    assert "问29" in rows[-2]["content"], "最新一轮丢失"
    H.clear(sid)


def test_history_bad_file_safe():
    """存储损坏必须降级为无历史，不能抛。"""
    import json
    p = H.STORE
    bak = None
    try:
        if p.exists():
            bak = p.read_bytes()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("{ 这不是合法 json", encoding="utf-8")
        assert H.history(session_id="x") == [], "损坏文件未降级"
        assert isinstance(H.turn_count("x"), int)
    finally:
        try:
            if bak is not None:
                p.write_bytes(bak)
        except Exception:
            pass


def test_app_emit_real_time():
    """App 的 async dispatch 必须把 emit 实时写入 run（源码接线）。"""
    src = (ROOT / "dgtf_app" / "server.py").read_text(encoding="utf-8")
    assert "def _d_emit(ev):" in src, "缺实时 emit 回调"
    assert '_dq["timeline"] = _bd.timeline(_d_events)' in src, "emit 未刷新 timeline"
    assert "sa-disp-" in src, "async 后台线程未创建"
    assert "async_timeout_s" in src, "缺超时可配"


def test_executor_forwards_emit_and_search():
    """执行器必须把 emit 外传，并注入 search_fn（否则过程只有 1 步、联网恒 disabled）。"""
    src = (ROOT / "dgtf_super_agent" / "src" / "executor_port.py").read_text(encoding="utf-8")
    assert "def run(self, state: dict, timeout_s: float = 90.0, emit=None)" in src, \
        "RemoteExecutor.run 未接收 emit"
    assert "search_fn=_search" in src, "未注入 search_fn"
    impl = (ROOT / "dgtf_super_agent" / "src" / "backend_impls.py").read_text(encoding="utf-8")
    assert "emit=emit)" in impl or "emit=emit" in impl, "RemoteBackend 未透传 emit"
    assert 'c.get("history")' in impl, "对话未接多轮历史"


def test_timeline_renders_executor_events():
    """执行器事件必须有可读中文映射，不能只显示裸类型名。"""
    from dgtf_engine.sa.backend_dispatch import timeline
    evs = [{"type": "start", "task": "读文件"},
           {"type": "phase", "phase": "0", "status": "start", "title": "探究"},
           {"type": "tool_call", "tool": "read_file", "args": {"path": "a.py"}},
           {"type": "tool_result", "tool": "read_file", "ok": True, "result": "ok"},
           {"type": "text", "text": "先看文件"},
           {"type": "error", "error": "超时"}]
    tl = timeline(evs)
    texts = [x["text"] for x in tl]
    assert any("开始执行" in t for t in texts), texts
    assert any("阶段 0 start" in t for t in texts), texts
    assert any("工具 read_file：a.py" in t for t in texts), texts
    assert any("结果 read_file ✓" in t for t in texts), texts
    assert any("思考：先看文件" in t for t in texts), texts
    assert any("错误：超时" in t for t in texts), texts


def test_web_search_module():
    """联网搜索真跑（DeepSeek 官方 Search）；无 key/外网不通时 SKIP。"""
    from dgtf_super_agent.src import web_search as ws
    rows, st = ws.search("Python 编程语言", max_results=3)
    if st.startswith("error:"):
        print("SKIP: 官方搜索不可用（%s）" % st)
        return
    assert st in ("ok", "no_result"), "异常状态：%s" % st
    if st == "ok":
        assert rows and rows[0].get("title"), "搜索结果缺标题"
        assert rows[0].get("url", "").startswith("http"), "搜索结果缺 URL"


def test_web_fetch_module():
    """官方 Fetch 真跑：返回 Markdown 正文。无 key/网络不通时 SKIP。"""
    from dgtf_super_agent.src import web_search as ws
    rows, st = ws.search("example.com", max_results=1)
    if st.startswith("error:") or not rows:
        print("SKIP: 无可用 URL（%s）" % st)
        return
    txt, fs = ws.fetch(rows[0]["url"])
    if fs.startswith("error:"):
        print("SKIP: Fetch 不可用（%s）" % fs)
        return
    assert fs == "ok" and len(txt) > 100, "Fetch 正文过短：%d" % len(txt)


def test_only_official_api_no_html_scraping():
    """联网/爬取必须走官方 API，不得残留 HTML 抓取实现。"""
    src = (ROOT / "dgtf_super_agent" / "src" / "web_search.py").read_text(encoding="utf-8")
    assert "/v1/tools/search" in src, "未用官方 Search API"
    assert "/v1/tools/fetch" in src, "未用官方 Fetch API"
    assert "b_algo" not in src and "cn.bing.com" not in src, "仍残留 Bing HTML 抓取"
    # 任务内爬取也必须优先官方
    au = (ROOT / "dgtf_super_agent" / "src" / "autonomous.py").read_text(encoding="utf-8")
    assert "_ws.fetch(url)" in au, "autonomous._fetch 未接官方 Fetch"
    assert 'via": "deepseek_fetch' in au or '"via": "deepseek_fetch"' in au, \
        "任务爬取未标明走官方"


if __name__ == "__main__":
    for fn in (test_history_roundtrip, test_history_rejects_empty,
               test_history_bounded, test_history_bad_file_safe,
               test_app_emit_real_time, test_executor_forwards_emit_and_search,
               test_timeline_renders_executor_events, test_web_search_module,
               test_web_fetch_module, test_only_official_api_no_html_scraping):
        fn()
    print("SA full-power: PASS")
