# -*- coding: utf-8 -*-
"""动态调度判据：意图分流正确 + 优先级合理 + 无假成功。

锁三件事：
1. 纯对话不误判为工具任务；只读/写/执行都判为工具任务。
2. 无 prefer 时 remote（最高质）排第一；任务型链包含 tools/hybrid。
3. mission 不再把状态串当答案（假成功）。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_engine.sa.backend_dispatch import (  # noqa: E402
    KIND_CHAT, KIND_HYBRID, KIND_TOOLS, needs_tools, plan, write_intent)
from dgtf_engine.sa.backend_impls import build_registry  # noqa: E402

REG = build_registry({})


def test_intent_pure_chat_not_tools():
    for t in ("你好", "解释一下什么是递归", "人生的意义是什么",
              "给我讲讲量子力学", "写一首诗"):
        assert not needs_tools(t), "纯对话被误判为工具任务：%s" % t


def test_intent_local_access_is_tools():
    for t in ("读取 dgtf_app/server.py 的版本号", "列出根目录文件", "分析项目架构",
              "查看 docs 目录", "搜索 _call 的定义", "统计代码行数"):
        assert needs_tools(t), "本地访问任务未判为工具：%s" % t


def test_write_intent_distinguished():
    assert write_intent("修改 backend_impls.py 的 _call")
    assert write_intent("运行测试")
    assert not write_intent("读取 dgtf_app/server.py 的版本号")


def test_chain_quality_first():
    """无 prefer 时，**可用的**最高质后端排第一。

    【为什么不再写死 remote】remote quality=5 最高，但云端余额不足（402）
    时它 available()=False，正确行为是让 quality=4 的 workbuddy_chat / dsh
    上位。写死 remote 会把「正确降级」误判成回归。这里锁的是排序规则本身：
      · 链首 quality == 所有可用后端里的 maximum
      · 本地兜底（mission/local）不得抢首
      · remote 一旦恢复可用，必须立刻回到链首（条件断言，仍有牙）
    """
    # 显式 balanced：本判据锁「最高质优先」规则；生产 local_first 是
    # 用户预算策略，不应让测试随 .env 漂移。
    p = plan("你好", {"budget_mode": "balanced"}, REG)
    assert p["chain"], "调度链为空"
    unavailable = {str(x.get("name")) for x in (p.get("unavailable") or [])}
    cands = [b for b in REG.all() if b.name not in unavailable]
    assert cands, "可用后端集合为空，判据无对象可测"
    # ★ 2026-12-12 收窄口径：只在**与链首同档**的可用后端里比 quality。
    #   原判据拿"全部可用后端"的最高 quality 比，而 plan() 是 **kind 分档优先**
    #   （纯对话先 CHAT/HYBRID，工具型 engine 归后档）。云端/DSH 全不可用时，
    #   CHAT 档只剩 deepseek_web(q=1)，而 TOOLS 档 engine(q=3) 更高 ⇒ 原判据
    #   必然红，但它红的是"设计如此"，不是回归。
    #   收窄后仍锁排序规则本身：**同档内最高质必须排第一**，低质抢首照样判红。
    _want_tools = needs_tools("你好", {"budget_mode": "balanced"})
    _primary = ((KIND_TOOLS, KIND_HYBRID) if _want_tools
                else (KIND_CHAT, KIND_HYBRID))
    first = REG.get(p["chain"][0])
    assert first is not None, "链首后端不在注册表：%s" % p["chain"][0]
    # ★ 用 plan 返回的 chain 作为候选序列，**不要用 REG.all() - unavailable 重建**：
    #   plan 内部会按意图剔除 mission/local（纯对话不派巡检后端），但这些剔除
    #   不写进 unavailable ⇒ 重建会多算 mission(q=2) 造成假红。
    _tier_chain = [REG.get(n) for n in p["chain"]]
    _tier_chain = [b for b in _tier_chain
                   if b is not None and getattr(b, "kind", "") in _primary]
    assert _tier_chain, "主档候选链为空（判据无对象可测）"
    best_q = max(int(getattr(b, "quality", 0) or 0) for b in _tier_chain)
    assert int(getattr(first, "quality", 0) or 0) >= best_q, \
        "同档最高质可用后端未排第一：chain=%s best_q=%s tier=%s" % (
            p["chain"][:3], best_q, [b.name for b in _tier_chain])
    # 链首本身必须属于主档（不许跨档抢首）
    assert getattr(first, "kind", "") in _primary, \
        "链首不在主档：%s kind=%s" % (first.name, getattr(first, "kind", ""))
    assert p["chain"][0] not in ("mission", "local"), \
        "本地兜底后端抢首：%s" % p["chain"][:3]
    # remote 可用时仍必须排第一（云端恢复后这一支自动生效）
    if "remote" not in unavailable:
        assert p["chain"][0] == "remote", \
            "remote 可用却未排第一：%s" % p["chain"][:3]


def test_chain_task_has_tool_backends():
    """任务型链必须包含能动手的后端（tools/hybrid）。"""
    p = plan("修改 dgtf_app/server.py 加注释", {}, REG)
    assert any(n in p["chain"] for n in ("workbuddy_tools", "remote", "mission", "dsh")), \
        "任务链缺工具后端：%s" % p["chain"]


def test_mission_returns_real_result_not_placeholder():
    """mission 的 run 不得把 "mission xxx done" 当答案返回。"""
    src = (ROOT / "dgtf_engine" / "sa" / "backend_impls.py").read_text(encoding="utf-8")
    assert 'answer=str(r.get("note")' not in src, "mission 仍把状态串当答案（假成功）"
    assert 'r.get("answer")' in src, "mission 未取真实产出"


if __name__ == "__main__":
    for fn in (test_intent_pure_chat_not_tools, test_intent_local_access_is_tools,
               test_write_intent_distinguished, test_chain_quality_first,
               test_chain_task_has_tool_backends,
               test_mission_returns_real_result_not_placeholder):
        fn()
    print("SA dynamic dispatch: PASS")
