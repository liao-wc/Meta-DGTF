# -*- coding: utf-8 -*-
"""[V2.4.17] 旁路 LLM 调用纳入 llm_by_stage 与 ops/eval 成本拆分判据。

背景：V2.4.15/16 把旁路调用记进了 llm_calls/llm_tokens/api_usage/budget，
但没进 llm_by_stage 与 llm_ops_*/llm_eval_* ——
  sum(llm_by_stage.calls) != llm_calls，且 ops_calls + eval_calls != llm_calls。
本版由 usage_ledger.account 统一补 stage 行（合并/按 tokens 降序）并按桶
（external_validation=eval 自测量判定；answer 生产类旁路=ops）累加拆分。

覆盖：
  A. account 纯函数：eval/ops 落桶、stage 行合并排序、旧产物不伪造拆分；
  B. 引擎 cost_bucket 与 usage_ledger.bucket 对全部旁路 stage 一致；
  C. validate_at_generation 真实入口：记账后对账不变量成立；
     变异体（只加 llm_calls 不补 stage/split）判红。
"""
from __future__ import annotations

import importlib.util
import os
import re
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


def _seed():
    return {
        "llm_calls": 5, "llm_tokens": 100,
        "llm_ops_calls": 4, "llm_ops_tokens": 80,
        "llm_eval_calls": 1, "llm_eval_tokens": 20,
        "llm_by_stage": [
            {"stage": "pool_expand", "calls": 4, "tokens": 80, "ms": 50},
            {"stage": "self_check", "calls": 1, "tokens": 20, "ms": 5}],
        "api_usage": {"prompt_tokens": 80, "completion_tokens": 20},
        "budget": {"used_tokens": 100},
    }


def _consistent(r):
    """对账不变量：by_stage 合计 == llm_calls/tokens，ops+eval == llm_calls/tokens。"""
    try:
        bs = r.get("llm_by_stage") or []
        sc = sum(int(x.get("calls") or 0) for x in bs)
        st = sum(int(x.get("tokens") or 0) for x in bs)
        calls = int(r.get("llm_calls") or 0)
        tokens = int(r.get("llm_tokens") or 0)
        return (sc == calls and st == tokens
                and int(r.get("llm_ops_calls") or 0)
                + int(r.get("llm_eval_calls") or 0) == calls
                and int(r.get("llm_ops_tokens") or 0)
                + int(r.get("llm_eval_tokens") or 0) == tokens)
    except Exception:  # noqa: BLE001
        return False


def group_a():
    r = _seed()
    ck("A1 基线自检：种子产物本身就满足对账不变量", _consistent(r))
    rec = ul.account(r, {"prompt_tokens": 60, "completion_tokens": 20,
                         "total_tokens": 80, "calls": 2,
                         "model": "qwen3.6-35b-a3b"}, "external_validation")
    ck("A2 external_validation 记 eval 桶：eval 增、ops 不动",
       bool(rec) and r["llm_calls"] == 7 and r["llm_tokens"] == 180
       and r["llm_eval_calls"] == 3 and r["llm_eval_tokens"] == 100
       and r["llm_ops_calls"] == 4 and r["llm_ops_tokens"] == 80, r)
    ext = [x for x in r["llm_by_stage"] if x.get("stage") == "external_validation"]
    ck("A3 llm_by_stage 追加 stage 行并按 tokens 降序（tie 按 stage 名）",
       len(ext) == 1 and ext[0].get("calls") == 2
       and ext[0].get("tokens") == 80 and ext[0].get("ms") == 0
       and [x.get("stage") for x in r["llm_by_stage"]]
       == ["external_validation", "pool_expand", "self_check"],
       r["llm_by_stage"])
    ck("A4 对账不变量：by_stage 合计 == llm_calls/tokens 且 ops+eval 对齐",
       _consistent(r), r["llm_by_stage"])

    r2 = _seed()
    ul.account(r2, {"prompt_tokens": 12, "completion_tokens": 3,
                    "total_tokens": 15, "model": "qwen3.6-35b-a3b"},
               "native_at_stop")
    ck("A5 native_at_stop 记 ops 桶（答案生产不算自测量）",
       r2["llm_ops_calls"] == 5 and r2["llm_ops_tokens"] == 95
       and r2["llm_eval_calls"] == 1 and r2["llm_eval_tokens"] == 20
       and r2["llm_calls"] == 6 and r2["llm_tokens"] == 115
       and _consistent(r2), r2)

    r3 = _seed()
    ul.account(r3, {"prompt_tokens": 60, "completion_tokens": 20,
                    "total_tokens": 80, "calls": 2, "model": "m"},
               "external_validation")
    ul.account(r3, {"prompt_tokens": 7, "completion_tokens": 3,
                    "total_tokens": 10, "calls": 1, "model": "m"},
               "external_validation")
    rows = [x for x in r3["llm_by_stage"]
            if x.get("stage") == "external_validation"]
    ck("A6 同 stage 二次记账合并（不重复行）",
       len(rows) == 1 and rows[0].get("calls") == 3
       and rows[0].get("tokens") == 90 and _consistent(r3), rows)

    r4 = {}
    ul.account(r4, {"prompt_tokens": 10, "completion_tokens": 5,
                    "total_tokens": 15, "model": "m"}, "choice_solver")
    ck("A7 无 ops/eval 拆分的旧产物：不伪造拆分，只补 stage 行",
       r4.get("llm_calls") == 1 and "llm_ops_calls" not in r4
       and "llm_eval_calls" not in r4
       and [x.get("stage") for x in (r4.get("llm_by_stage") or [])]
       == ["choice_solver"], r4)

    ck("A8 bucket 表：external_validation=eval，其余旁路/未知=ops",
       ul.bucket("external_validation") == "eval"
       and all(ul.bucket(x) == "ops" for x in (
           "native_at_stop", "choice_solver", "standalone_synthesis",
           "unknown_stage", "")))


def group_b():
    engs = list((HERE / "engine").glob("Meta-DGTF-V*.py"))

    def _v(p):
        m = re.search(r"V(\d+)\.(\d+)\.(\d+)", p.name)
        return tuple(int(x) for x in m.groups()) if m else (0, 0, 0)

    eng = max(engs, key=_v)
    spec = importlib.util.spec_from_file_location("dgtf_v2417_bucket", eng)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["dgtf_v2417_bucket"] = mod
    spec.loader.exec_module(mod)
    got = {st: mod.cost_bucket(st) for st in ul.BYPASS_BUCKETS}
    ck("B1 引擎 cost_bucket 与 usage_ledger.bucket 对全部旁路 stage 一致",
       all(got[st] == ul.bucket(st) for st in ul.BYPASS_BUCKETS)
       and ul.BYPASS_BUCKETS.get("external_validation") == "eval", got)
    ck("B2 引擎 _LLM_EVAL_STAGES 含 external_validation",
       "external_validation" in set(getattr(mod, "_LLM_EVAL_STAGES", ())))


class _FakeCompletions:
    def create(self, **kw):
        sys_txt = str(((kw.get("messages") or [{}])[0]).get("content") or "")
        if "总守护" in sys_txt:
            content = ('{"status":"pass","self_eval":{"label":"solved",'
                       '"reason":"stub"},"reason":"stub"}')
        else:
            content = '{"label":"solved","reason":"stub"}'
        ch = SimpleNamespace(message=SimpleNamespace(content=content))
        return SimpleNamespace(
            choices=[ch],
            usage=SimpleNamespace(prompt_tokens=30, completion_tokens=10,
                                  total_tokens=40))


class _FakeOpenAI:
    def __init__(self, *a, **k):
        self.chat = SimpleNamespace(completions=_FakeCompletions())


def group_c():
    import openai as _oa
    orig = _oa.OpenAI
    _oa.OpenAI = _FakeOpenAI
    tmp = tempfile.TemporaryDirectory()
    tdir = Path(tmp.name)
    saved = (ep.GUARDIAN, ep.GUARDIAN_LIB, ep.RULES_LIB,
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
            res = _seed()
            res["id"] = "20261226_050000_demo"
            res["question"] = "1+1=?"
            res["answer_summary"] = {"answer": "2"}
            ep.validate_at_generation(res)
        ext = [x for x in res["llm_by_stage"]
               if x.get("stage") == "external_validation"]
        ck("C1 validate_at_generation 真实入口：记账后对账不变量成立",
           res["llm_calls"] == 7 and res["llm_tokens"] == 180
           and res["llm_eval_calls"] == 3 and res["llm_eval_tokens"] == 100
           and res["llm_ops_calls"] == 4 and res["llm_ops_tokens"] == 80
           and len(ext) == 1 and ext[0].get("calls") == 2
           and ext[0].get("tokens") == 80 and _consistent(res),
           (res.get("llm_eval_calls"), res.get("llm_by_stage")))
        bad = _seed()
        bad["llm_calls"] += 2
        bad["llm_tokens"] += 80
        ck("C2 变异体：只加 llm_calls/tokens 不补 stage/split → 不变量判红",
           _consistent(bad) is False, bad)
    finally:
        (ep.GUARDIAN, ep.GUARDIAN_LIB, ep.RULES_LIB, ep.AI_LIB,
         ep.BENCH_LIB, ep._guardian_app) = saved
        tmp.cleanup()
        _oa.OpenAI = orig


def main():
    group_a()
    group_b()
    group_c()
    print("PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    sys.exit(main())
