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

from dgtf_super_agent.src.backend_dispatch import needs_tools, plan, write_intent  # noqa: E402
from dgtf_super_agent.src.backend_impls import build_registry  # noqa: E402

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
    """无 prefer 时，最高质量后端（remote）排第一。"""
    p = plan("你好", {}, REG)
    assert p["chain"], "调度链为空"
    assert p["chain"][0] == "remote", "最高质后端未排第一：%s" % p["chain"][:3]


def test_chain_task_has_tool_backends():
    """任务型链必须包含能动手的后端（tools/hybrid）。"""
    p = plan("修改 dgtf_app/server.py 加注释", {}, REG)
    assert any(n in p["chain"] for n in ("workbuddy_tools", "remote", "mission", "dsh")), \
        "任务链缺工具后端：%s" % p["chain"]


def test_mission_returns_real_result_not_placeholder():
    """mission 的 run 不得把 "mission xxx done" 当答案返回。"""
    src = (ROOT / "dgtf_super_agent" / "src" / "backend_impls.py").read_text(encoding="utf-8")
    assert 'answer=str(r.get("note")' not in src, "mission 仍把状态串当答案（假成功）"
    assert 'r.get("answer")' in src, "mission 未取真实产出"


if __name__ == "__main__":
    for fn in (test_intent_pure_chat_not_tools, test_intent_local_access_is_tools,
               test_write_intent_distinguished, test_chain_quality_first,
               test_chain_task_has_tool_backends,
               test_mission_returns_real_result_not_placeholder):
        fn()
    print("SA dynamic dispatch: PASS")
