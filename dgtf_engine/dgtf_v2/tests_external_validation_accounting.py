# -*- coding: utf-8 -*-
"""[V2.4.16] 外部验证旁路 LLM 调用记账判据。

external_pipeline 的 AI 双评（_ai_review/_one）与 guardian 模型兜底
（_guardian_model）都用独立 openai 客户端直连模型，绕过引擎 LLM 包装器；
V2.4.16 把每次真实调用的 usage 收进 usage_out，并在 validate_at_generation
里汇总经 usage_ledger.account 记回产物。

覆盖：
  A. usage_ledger.account 支持聚合 usage（calls=n 且 llm_calls +n）；
  B. 本地 _ai_review / _guardian_model：usage_out 收到实际调用（模型+token）；
  C. 云端双评：两路（deepseek-chat / qwen-plus）调用都被收进 usage_out；
  D. validate_at_generation 真实入口：汇总记账进 result（llm_calls/tokens/
     api_usage/budget + external_validation_usage 记录）；
  E. 早退路径不记账；无 usage 时不虚增。
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from dgtf_v2 import external_pipeline as ep  # noqa: E402
from dgtf_v2 import usage_ledger as ul  # noqa: E402

P, F = [], []


def ck(name, cond, info=""):
    (P if cond else F).append(name)
    print(("PASS " if cond else "FAIL ") + name
          + ((" :: " + str(info)) if info and not cond else ""))


class _Env:
    def __init__(self, **kw):
        self.kw = kw
        self.old = {}

    def __enter__(self):
        for k, v in self.kw.items():
            self.old[k] = os.environ.get(k)
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = str(v)
        return self

    def __exit__(self, *a):
        for k, v in self.old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


class _FakeUsage:
    def __init__(self, p=30, c=10, t=40):
        self.prompt_tokens = p
        self.completion_tokens = c
        self.total_tokens = t


class _FakeCompletions:
    def create(self, **kw):
        sys_txt = str(((kw.get("messages") or [{}])[0]).get("content") or "")
        if "总守护" in sys_txt:
            content = ('{"status":"pass","self_eval":{"label":"solved",'
                       '"reason":"stub-guardian"},"reason":"stub"}')
        else:
            content = '{"label":"solved","reason":"stub-review"}'
        ch = SimpleNamespace(message=SimpleNamespace(content=content))
        return SimpleNamespace(choices=[ch], usage=_FakeUsage())


class _FakeChat:
    def __init__(self):
        self.completions = _FakeCompletions()


class _FakeOpenAI:
    def __init__(self, *a, **k):
        self.kw = k
        self.chat = _FakeChat()


def group_a():
    r = {"llm_calls": 1, "llm_tokens": 10,
         "api_usage": {"prompt_tokens": 8, "completion_tokens": 2},
         "budget": {"used_tokens": 10}}
    rec = ul.account(r, {"prompt_tokens": 60, "completion_tokens": 20,
                         "total_tokens": 80, "calls": 2,
                         "model": "qwen3.6-35b-a3b"}, "external_validation")
    ck("A1 聚合 usage calls=2 → llm_calls +2 且记录 calls=2",
       rec and rec.get("calls") == 2
       and r.get("llm_calls") == 3 and r.get("llm_tokens") == 90
       and r["api_usage"].get("prompt_tokens") == 68
       and r["api_usage"].get("completion_tokens") == 22
       and r["budget"].get("used_tokens") == 90
       and (r.get("external_validation_usage") or {}).get("source")
       == "external_validation", (rec, r))
    r2 = {}
    rec2 = ul.account(r2, {"prompt_tokens": 1, "completion_tokens": 1,
                           "total_tokens": 2, "model": "m"}, "s")
    ck("A2 缺 calls 字段仍按 1 次记账（兼容 V2.4.15 语义）",
       rec2 and rec2.get("calls") == 1 and r2.get("llm_calls") == 1, rec2)
    ck("A3 _sum_usage 空集返回 None",
       ep._sum_usage([]) is None and ep._sum_usage(None) is None)


def group_bcd():
    import openai as _oa
    orig = _oa.OpenAI
    _oa.OpenAI = _FakeOpenAI
    try:
        with _Env(DGTF_EXTERNAL_AI_LOCAL=None, DGTF_EXTERNAL_AI_BASE=None,
                  DGTF_EXTERNAL_AI_MODEL=None):
            u = []
            dsh, qwen = ep._ai_review("1+1=?", "2", usage_out=u)
            ck("B1 本地 _ai_review：单次调用收进 usage_out（模型=qwen35B）",
               dsh.get("label") == "solved" and len(u) == 1
               and u[0].get("model") == "qwen3.6-35b-a3b"
               and u[0].get("total_tokens") == 40
               and qwen.get("fallback") == "local-single-model", u)
            u2 = []
            g = ep._guardian_model("1+1=?", "2", {"deterministic": {},
                                                   "ai": {}, "benchmark": {}},
                                   usage_out=u2)
            ck("B2 本地 _guardian_model：调用收进 usage_out",
               g.get("status") == "pass" and len(u2) == 1
               and u2[0].get("model") == "qwen3.6-35b-a3b"
               and u2[0].get("total_tokens") == 40, (g.get("status"), u2))

        with _Env(DGTF_EXTERNAL_AI_LOCAL="0", DGTF_API_KEY="k1",
                  DEEPSEEK_API_KEY=None, DGTF_EXTERNAL_AI_BASE=None,
                  DGTF_BASE_URL="https://api.deepseek.com/v1",
                  # ★ 不能同时把别名 Qwen_API_key 设为 None：Windows 环境变量
                  #   大小写不敏感，pop 别名会把刚设置的 QWEN_API_KEY 一起删掉，
                  #   导致本用例在 Windows 上只剩 deepseek 兜底（CI Linux 才绿）。
                  QWEN_API_KEY="qk", QWEN_BASE_URL=None):
            u = []
            dsh, qwen = ep._ai_review("1+1=?", "2", usage_out=u)
        models = sorted(x.get("model") for x in u)
        ck("C1 云端双评：两路调用都进 usage_out（deepseek-chat + qwen-plus）",
           dsh.get("label") == "solved" and qwen.get("label") == "solved"
           and models == ["deepseek-chat", "qwen-plus"]
           and sum(x.get("total_tokens") or 0 for x in u) == 80, models)

        agg = ep._sum_usage(u)
        ck("C2 _sum_usage 汇总 calls/模型列表/token",
           agg and agg.get("calls") == 2
           and agg.get("total_tokens") == 80
           and agg.get("model") == "deepseek-chat,qwen-plus", agg)

        res = {"id": "x1", "question": "1+1=?", "answer_summary": {"answer": "2"}}
        before = dict(res)
        out = ep.validate_at_generation(res)
        ck("D1 非真实 run id 早退：不记账（不污染测试产物）",
           out is res and "llm_calls" not in res and res == before, res)

    finally:
        _oa.OpenAI = orig


def _d2():
    import openai as _oa
    orig = _oa.OpenAI
    _oa.OpenAI = _FakeOpenAI
    tmp = tempfile.TemporaryDirectory()
    tdir = Path(tmp.name)
    saved_attrs = (ep.GUARDIAN, ep.GUARDIAN_LIB, ep.RULES_LIB,
                   ep.AI_LIB, ep.BENCH_LIB, ep._guardian_app)
    ep.GUARDIAN = tdir / "guardian.json"
    ep.GUARDIAN_LIB = tdir / "guardian_lib.json"
    ep.RULES_LIB = tdir / "rules.json"
    ep.AI_LIB = tdir / "ai.json"
    ep.BENCH_LIB = tdir / "bench.json"
    ep._guardian_app = lambda *a, **k: None
    try:
        with _Env(DGTF_EXTERNAL_AI_LOCAL=None, DGTF_EXTERNAL_AI_BASE=None,
                  DGTF_EXTERNAL_AI_MODEL=None, QWEN_API_KEY=None):
            res2 = {"id": "20261226_040000_demo", "question": "1+1=?",
                    "answer_summary": {"answer": "2"},
                    "llm_calls": 5, "llm_tokens": 100,
                    "api_usage": {"prompt_tokens": 80,
                                  "completion_tokens": 20},
                    "budget": {"used_tokens": 100}}
            ep.validate_at_generation(res2)
        rec = res2.get("external_validation_usage") or {}
        ck("D2 validate_at_generation 汇总记账：2 次本地调用进 calls/tokens/budget",
           res2.get("llm_calls") == 7 and res2.get("llm_tokens") == 180
           and res2["api_usage"].get("prompt_tokens") == 140
           and res2["api_usage"].get("completion_tokens") == 40
           and res2["budget"].get("used_tokens") == 180
           and rec.get("calls") == 2
           and rec.get("model") == "qwen3.6-35b-a3b"
           and rec.get("total_tokens") == 80
           and rec.get("source") == "external_validation",
           (rec, res2.get("llm_calls"), res2.get("api_usage")))
        ck("D3 外部验证结果照常产出（记账为纯增量）",
           bool((res2.get("external_validation") or {}).get("ai"))
           and (res2.get("external_guardian") or {}).get("status") == "pass")
    finally:
        (ep.GUARDIAN, ep.GUARDIAN_LIB, ep.RULES_LIB, ep.AI_LIB,
         ep.BENCH_LIB, ep._guardian_app) = saved_attrs
        tmp.cleanup()
        _oa.OpenAI = orig


def main():
    group_a()
    group_bcd()
    _d2()
    print("PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    sys.exit(main())
