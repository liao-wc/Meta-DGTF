# -*- coding: utf-8 -*-
"""阶段接线判据：三个模块真的接进执行路径，且默认行为不变。

零 LLM / 零服务；`run_tests('auto')` 用桩替换，不真跑门禁。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "dgtf_engine" / "sa"))
sys.path.insert(0, str(ROOT / "dgtf_engine" / "sa" / "autonomy"))

import verifier as V  # noqa: E402
import context_budget as C  # noqa: E402
from dgtf_engine.sa.dynamic_orchestrator import (  # noqa: E402
    DynamicOrchestrator, complexity_signals)

FAILED = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (" | " + detail if detail else ""))
    if not cond:
        FAILED.append(name)


def main():
    # ---- 接线一：门禁推断 ----
    vr = V.Verifier(str(ROOT))
    ch = vr._changed_files()
    check("_changed_files 返回列表", isinstance(ch, list))
    # 回归：曾因 git status 首行 strip 导致路径首字符被吃掉
    bad = [p for p in ch if p and (p.startswith("gtf_") or p.startswith("ocs/")
                                   or p.startswith("cripts/"))]
    check("路径首字符完整（回归）", not bad, str(bad[:3]))

    routed = {"hit": False}
    real_inferred = vr.run_inferred_gates

    def stub_inferred(changed=None):
        routed["hit"] = True
        return {"ok": True, "code": 0, "output": "stub", "gates": ["stub"],
                "elapsed_s": 0}

    vr.run_inferred_gates = stub_inferred
    r = vr.run_tests("auto")
    check("run_tests('auto') 路由到推断", routed["hit"] is True)
    check("auto 返回结构完整", r.get("ok") is True and r.get("gates") == ["stub"])
    vr.run_inferred_gates = real_inferred

    # 原 kind 不被影响
    check("fast_gate kind 仍走原分支", vr.run_tests("fast_gate") is not None)
    unknown = vr.run_tests("no_such_kind")
    check("未知 kind 仍判红", unknown.get("ok") is False,
          str(unknown.get("error")))

    # 开关默认关闭：loop 里未设 env 时 tests 不会变 auto
    env_key = "DGTF_SA_AUTO_GATE"
    saved = os.environ.pop(env_key, None)
    try:
        on = str(os.getenv(env_key, "")).strip().lower() in ("1", "true", "on", "yes")
        check("开关默认关闭", on is False)
    finally:
        if saved is not None:
            os.environ[env_key] = saved

    # ---- 开关集中化（runtime_flags）：开/关双向，且与调用方一致 ----
    import runtime_flags as RF
    saved_env = {k: os.environ.get(k) for k in
                 ("DGTF_SA_AUTO_GATE", "DGTF_SA_COMPRESS_TURNS", "DGTF_SA_KEEP_TURNS")}
    try:
        for k in saved_env:
            os.environ.pop(k, None)
        check("RF 默认 auto_gate 关", RF.auto_gate_enabled() is False)
        check("RF 默认 compress 关", RF.compress_turns_enabled() is False)
        check("RF 默认 keep=4", RF.keep_recent_turns() == 4)
        for v in ("1", "true", "ON", "yes", "y"):
            os.environ["DGTF_SA_AUTO_GATE"] = v
            check("RF auto_gate 识别 " + v, RF.auto_gate_enabled() is True)
        for v in ("0", "false", "off", "no", "", "random"):
            os.environ["DGTF_SA_AUTO_GATE"] = v
            check("RF auto_gate 不误判 " + repr(v), RF.auto_gate_enabled() is False)
        os.environ["DGTF_SA_COMPRESS_TURNS"] = "1"
        check("RF compress 开启", RF.compress_turns_enabled() is True)
        os.environ["DGTF_SA_KEEP_TURNS"] = "1"
        check("RF keep 下限钳到 2", RF.keep_recent_turns() == 2,
              str(RF.keep_recent_turns()))
        os.environ["DGTF_SA_KEEP_TURNS"] = "abc"
        check("RF keep 非法值回落", RF.keep_recent_turns() == 4,
              str(RF.keep_recent_turns()))
        # autonomous 的薄封装必须与 RF 同源（不是另写一份解析）
        import autonomous as AU
        os.environ["DGTF_SA_COMPRESS_TURNS"] = "1"
        check("autonomous 封装与 RF 一致(开)", AU._sa_flag_compress_turns() is True)
        os.environ.pop("DGTF_SA_COMPRESS_TURNS", None)
        check("autonomous 封装与 RF 一致(关)", AU._sa_flag_compress_turns() is False)
    finally:
        for k, v in saved_env.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v

    # ---- 接线二：上下文轮次压缩 ----
    msgs = [{"role": "system", "content": "S"},
            {"role": "user", "content": "u1 " * 200},
            {"role": "assistant", "content": "a1 " * 200},
            {"role": "user", "content": "最近提问"},
            {"role": "assistant", "content": "最近回答"}]
    plain, pst = C.prune_messages(msgs)
    check("默认不压轮次", int(pst.get("turns_compressed") or 0) == 0)
    check("默认 stats 有该字段", "turns_compressed" in pst)

    comp, cst = C.prune_messages(msgs, compress_turns=True, keep_recent_turns=2)
    check("开开关后压轮次", int(cst.get("turns_compressed") or 0) == 2,
          str(cst.get("turns_compressed")))
    check("role 序列不变", [m["role"] for m in comp] == [m["role"] for m in msgs])
    check("system 未被压", comp[0]["content"] == "S")
    check("最近轮未压", comp[3]["content"] == "最近提问")
    check("字符确实省了", int(cst.get("turn_chars_saved") or 0) > 0)

    # 结构安全：tool_calls 与 tool_call_id 配对不被破坏
    pair = [{"role": "assistant", "content": "", "tool_calls": [{"id": "t1"}]},
            {"role": "tool", "content": "x" * 3000, "tool_call_id": "t1"},
            {"role": "user", "content": "y" * 2000}]
    o, _ = C.prune_messages(pair, compress_turns=True, keep_recent_turns=1)
    check("tool_calls 保留", o[0].get("tool_calls") == [{"id": "t1"}])
    check("tool_call_id 配对保留", o[1].get("tool_call_id") == "t1")

    # ---- 接线三：编排复杂度元数据 ----
    o1 = DynamicOrchestrator(llm=None, root=str(ROOT))
    p1 = o1.plan("修改 dgtf_app/server.py 和 dgtf_engine/sa/x.py", {}, "")
    check("plan 带 complexity", p1.get("complexity") in ("simple", "medium", "complex"),
          str(p1.get("complexity")))
    check("plan 带 planned_steps", int(p1.get("planned_steps") or 0) in (3, 7, 15),
          str(p1.get("planned_steps")))
    check("plan 带 parallel_points", "parallel_points" in p1)
    check("mode 未被复杂度改写", p1.get("mode") in ("answer", "fast_tool", "native", "stop"),
          str(p1.get("mode")))
    p2 = o1.plan("你好", {}, "answer")
    check("纯问答 complexity=simple", p2.get("complexity") == "simple",
          str(p2.get("complexity")))
    check("纯问答 mode 仍 answer", p2.get("mode") == "answer")

    sig = complexity_signals("改 a.py 与 b.py", "action")
    check("signals 提路径", sig[0] == ["a.py", "b.py"], str(sig[0]))
    check("signals action 需验证", sig[1] is True)

    print("\nTOTAL %d · FAIL %d" % (37, len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
