# -*- coding: utf-8 -*-
"""V2.4.28 判据：本地思考档 max_tokens 按窗口夹紧（不再盲抬 32000）。

根因（V2.4.26 真跑日志 `est=34877 ctx=16384`）：
- 旧代码在 is_thinking 时一律 `max_tokens = max(max_tokens, 32000)`；
- 本地默认 ctx=16384，请求 32000 本身不自洽；
- observe 按 prompt_est + max_tokens 估算 ⇒ 每次思考调用都误报「超上下文」
  （959 字提示 + 32000 = 34877），超限 warning 与 over_calls 失去信号价值。
- 本版：本地端点思考档 max_tokens = min(32000, max(调用方值,
  ctx - 提示词估算 - 512))；云端保持旧行为。

- A：真实 LLM.call 入口（本地/云端 × 思考开/关 × json_mode × 大小提示 × ctx）
- B：接线与版本锚点
- C：4 个变异体判红（退回盲抬 / 不减提示词估算 / 去掉 32000 上限 / 夹紧误伤云端）
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

P, F = [], []


def ck(name, cond, info=""):
    (P if cond else F).append(name)
    print(("PASS " if cond else "FAIL ") + name
          + ((" :: " + str(info)) if info and not cond else ""))


ENG_PATH = HERE / "engine" / "Meta-DGTF-V2.4.28.py"


def _load_engine(name, src=None):
    src = src if src is not None else ENG_PATH.read_text(encoding="utf-8")
    spec = importlib.util.spec_from_file_location(name, ENG_PATH)
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = str(ENG_PATH)
    sys.modules[name] = mod
    exec(compile(src, str(ENG_PATH), "exec"), mod.__dict__)
    return mod


ENG = _load_engine("dgtf_v2428_tmt")


class _FakeOA:
    REC = []

    def __init__(self, *a, **k):
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        _FakeOA.REC.append(kw)
        return SimpleNamespace(
            choices=[SimpleNamespace(
                message=SimpleNamespace(content="好的" if not kw.get(
                    "response_format") else '{"ok": true}'),
                finish_reason="stop")],
            usage=SimpleNamespace(prompt_tokens=100, completion_tokens=10,
                                  total_tokens=110),
            model="qwen3.6-35b-a3b")


def _mk_llm(eng, base, default="enabled", stages=None):
    cfg = {"api": {"base_url": base, "key": "local-shim",
                   "default_model": "qwen3.6-35b-a3b",
                   "reasoner_model": "qwen3.6-35b-a3b", "timeout": 30,
                   "thinking": {"default": default,
                                "stages": stages or {}}},
           "output": {}}
    return eng.LLM(cfg)


def _call(eng, base, *, user="USR", sysmsg="SYS", json_mode=False,
          max_tokens=1000, default="enabled", stage="x", ctx="4096"):
    _FakeOA.REC.clear()
    orig = eng.openai.OpenAI
    old_env = os.environ.get("DGTF_EXTERNAL_AI_CTX")
    eng.openai.OpenAI = _FakeOA
    try:
        os.environ["DGTF_EXTERNAL_AI_CTX"] = str(ctx)
        llm = _mk_llm(eng, base, default=default)
        llm.call(sysmsg, user, 0.5, max_tokens, json_mode=json_mode,
                 stage=stage, cost_stage=stage)
        return dict(_FakeOA.REC[-1]), llm
    finally:
        eng.openai.OpenAI = orig
        if old_env is None:
            os.environ.pop("DGTF_EXTERNAL_AI_CTX", None)
        else:
            os.environ["DGTF_EXTERNAL_AI_CTX"] = old_env


def group_a():
    kw, llm = _call(ENG, "http://127.0.0.1:8080/v1")
    ck("A1 本地思考档：max_tokens = ctx - 提示词估算 - 512（不抬 32000）",
       kw.get("max_tokens") == 4096 - 18 - 512, kw.get("max_tokens"))
    st = dict(getattr(llm, "prompt_budget_stats", {}) or {})
    ck("A2 小提示思考调用不再误报超上下文（over_calls=0）",
       st.get("calls") == 1 and st.get("over_calls") == 0
       and st.get("max_est_tokens") == 18 + 4096 - 18 - 512, st)

    kw2, llm2 = _call(ENG, "http://127.0.0.1:8080/v1", user="水" * 1500)
    st2 = dict(getattr(llm2, "prompt_budget_stats", {}) or {})
    ck("A3 大提示：余量触底回退到调用方 max_tokens（不压到 512）",
       kw2.get("max_tokens") == 1000, kw2.get("max_tokens"))
    ck("A4 大提示如实标超限（over_calls=1，est=4509+1000）",
       st2.get("over_calls") == 1 and st2.get("max_est_tokens") == 5509, st2)

    kw3, _ = _call(ENG, "http://127.0.0.1:8080/v1", max_tokens=50000)
    ck("A5 调用方超 32000 仍被夹到 32000 上限",
       kw3.get("max_tokens") == 32000, kw3.get("max_tokens"))

    kw4, _ = _call(ENG, "https://api.deepseek.com/v1")
    ck("A6 云端思考档保持旧行为（max_tokens=32000）",
       kw4.get("max_tokens") == 32000, kw4.get("max_tokens"))

    kw5, _ = _call(ENG, "http://127.0.0.1:8080/v1", default="disabled")
    ck("A7 本地非思考调用 max_tokens 原样不动",
       kw5.get("max_tokens") == 1000, kw5.get("max_tokens"))

    kw6, _ = _call(ENG, "http://127.0.0.1:8080/v1", json_mode=True,
                   max_tokens=3000)
    ck("A8 本地 json_mode + 思考开档（V2.4.27 强制关思考）⇒ 不再抬 max_tokens",
       kw6.get("max_tokens") == 3000
       and (kw6.get("response_format") or {}).get("type") == "json_schema",
       kw6.get("max_tokens"))

    kw7, _ = _call(ENG, "http://127.0.0.1:8080/v1", ctx="8192")
    ck("A9 夹紧随 ctx 动态（8192 ⇒ 8192-18-512=7662）",
       kw7.get("max_tokens") == 8192 - 18 - 512, kw7.get("max_tokens"))


def group_b():
    src = ENG_PATH.read_text(encoding="utf-8")
    expr = "_room = max(512, int(_ctx_n) - _pb_est_t(_ptxt) - 512)"
    ck("B1 余量公式只此一处", src.count(expr) == 1)
    i_th = src.find("        if is_thinking:\n            # 推理部分")
    i_loc = src.find('if getattr(self, "_local_endpoint", False):\n'
                     '                # ★ [V2.4.28]')
    ck("B2 本地夹紧在 is_thinking 块内", i_th >= 0 and i_th < i_loc, (i_th, i_loc))
    ck("B3 版本号两处 = 2.4.28",
       "Meta-DGTF-道生三阶模型 · V2.4.28" in src
       and '__version__ = "2.4.28"' in src)
    i_else = src.find('            else:\n                kwargs["max_tokens"] = max(max_tokens, 32000)')
    ck("B4 云端 else 分支仍在", i_else > i_loc > 0)


def group_c():
    src = ENG_PATH.read_text(encoding="utf-8")

    loc_block = (
        '            if getattr(self, "_local_endpoint", False):\n'
        '                # ★ [V2.4.28] 本地端点不能盲抬 32000：本地默认 ctx 16384，\n'
        '                #   请求 32000 本身不自洽；observe 按 prompt_est + max_tokens\n'
        '                #   估算 ⇒ 每次思考调用都误报「超上下文」（V2.4.26 真跑日志\n'
        '                #   est=34877 ctx=16384 = 959 字提示 + 32000）。\n'
        '                #   改为 ≤ 窗口 - 提示词估算 - 512 余量，且不压到调用方给定值。\n'
        '                try:\n'
        '                    from dgtf_v2.local_prompt_budget import (\n'
        '                        ctx_tokens as _pb_ctx_t, estimate_tokens as _pb_est_t)\n'
        '                    _ctx_n = _pb_ctx_t()\n'
        '                    _ptxt = "".join(\n'
        '                        str(_m.get("content") or "")\n'
        '                        for _m in (kwargs.get("messages") or []))\n'
        '                    _room = max(512, int(_ctx_n) - _pb_est_t(_ptxt) - 512)\n'
        '                    kwargs["max_tokens"] = min(32000, max(max_tokens, _room))\n'
        '                except Exception:  # noqa: BLE001\n'
        '                    kwargs["max_tokens"] = max(max_tokens, 32000)\n'
        '            else:\n'
        '                kwargs["max_tokens"] = max(max_tokens, 32000)\n')
    ck("C1a 变异体源码含本地夹紧块", src.count(loc_block) == 1)
    m1 = _load_engine("dgtf_v2428_m1", src.replace(
        loc_block, '            kwargs["max_tokens"] = max(max_tokens, 32000)\n', 1))
    kw1, llm1 = _call(m1, "http://127.0.0.1:8080/v1")
    st1 = dict(getattr(llm1, "prompt_budget_stats", {}) or {})
    ck("C1b 变异体：退回盲抬 32000 ⇒ A1/A2 判红",
       kw1.get("max_tokens") != 4096 - 18 - 512 and st1.get("over_calls") == 1,
       (kw1.get("max_tokens"), st1.get("over_calls")))

    room = "                    _room = max(512, int(_ctx_n) - _pb_est_t(_ptxt) - 512)\n"
    ck("C2a 变异体源码含余量行", src.count(room) == 1)
    m2 = _load_engine("dgtf_v2428_m2", src.replace(
        room, "                    _room = max(512, int(_ctx_n) - 512)\n", 1))
    kw2, _ = _call(m2, "http://127.0.0.1:8080/v1")
    ck("C2b 变异体：不减提示词估算 ⇒ max_tokens 偏离判红",
       kw2.get("max_tokens") != 4096 - 18 - 512, kw2.get("max_tokens"))

    cap = '                    kwargs["max_tokens"] = min(32000, max(max_tokens, _room))\n'
    ck("C3a 变异体源码含上限行", src.count(cap) == 1)
    m3 = _load_engine("dgtf_v2428_m3", src.replace(
        cap, '                    kwargs["max_tokens"] = max(max_tokens, _room)\n', 1))
    kw3, _ = _call(m3, "http://127.0.0.1:8080/v1", max_tokens=50000)
    ck("C3b 变异体：去掉 32000 上限 ⇒ A5 判红",
       kw3.get("max_tokens") != 32000, kw3.get("max_tokens"))

    cond = '            if getattr(self, "_local_endpoint", False):\n                # ★ [V2.4.28]'
    ck("C4a 变异体源码含本地条件", src.count(cond) == 1)
    m4 = _load_engine("dgtf_v2428_m4", src.replace(
        cond, '            if True:\n                # ★ [V2.4.28]', 1))
    kw4, _ = _call(m4, "https://api.deepseek.com/v1")
    ck("C4b 变异体：夹紧误伤云端 ⇒ A6 判红",
       kw4.get("max_tokens") != 32000, kw4.get("max_tokens"))


def main():
    group_a()
    group_b()
    group_c()
    print("PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    sys.exit(main())
