# -*- coding: utf-8 -*-
"""V2.4.25 判据：主链观测按「每次真实请求」计数 + 实测 usage 峰值。

- A：record_actual 纯函数（初始化 / 累计 / 峰值 / 0 不记 / 保留既有字段）
- B：引擎 LLM.call 真实调用：重试 2 次 → calls=2；成功响应 → actual 峰值
- C：接线（observe 在重试循环内 create 之前；record_actual 在 usage 块内）
- D：变异体（observe 退回循环外 / 去掉 record_actual / 去掉峰值更新）判红
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from dgtf_v2 import local_prompt_budget as BUD  # noqa: E402

P, F = [], []


def ck(name, cond, info=""):
    (P if cond else F).append(name)
    print(("PASS " if cond else "FAIL ") + name
          + ((" :: " + str(info)) if info and not cond else ""))


def group_a():
    o = SimpleNamespace()
    st = BUD.record_actual(o, 4321, 99)
    ck("A1 首次调用初始化实测峰值",
       st.get("actual_calls") == 1 and st.get("max_actual_prompt_tokens") == 4321
       and st.get("max_actual_total_tokens") == 4420
       and o.prompt_budget_stats is st, st)
    st2 = BUD.record_actual(o, 1000, 10)
    ck("A2 小值不覆盖峰值，actual_calls 累计",
       st2.get("actual_calls") == 2 and st2.get("max_actual_prompt_tokens") == 4321
       and st2.get("max_actual_total_tokens") == 4420, st2)
    st3 = BUD.record_actual(o, 0, 0)
    ck("A3 全 0 usage 不记账", st3 == {} and o.prompt_budget_stats["actual_calls"] == 2, st3)
    o2 = SimpleNamespace(prompt_budget_stats={"ctx": 8192, "calls": 3,
                                              "over_calls": 1, "max_est_tokens": 9000})
    st4 = BUD.record_actual(o2, 7000, 20)
    ck("A4 保留既有 observe 字段不被覆盖",
       st4.get("ctx") == 8192 and st4.get("calls") == 3
       and st4.get("over_calls") == 1 and st4.get("max_est_tokens") == 9000
       and st4.get("actual_calls") == 1, st4)
    o3 = SimpleNamespace()
    st5 = BUD.record_actual(o3, 500)
    ck("A5 无既有统计时 ctx 走配置默认", st5.get("ctx") == BUD.ctx_tokens(), st5)
    ck("A6 非数字 usage 当作 0 不炸", BUD.record_actual(SimpleNamespace(), "bad") == {})


ENG_PATH = HERE / "engine" / "Meta-DGTF-V2.4.25.py"


def _load_engine(name, src=None):
    src = src if src is not None else ENG_PATH.read_text(encoding="utf-8")
    spec = importlib.util.spec_from_file_location(name, ENG_PATH)
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = str(ENG_PATH)
    sys.modules[name] = mod
    exec(compile(src, str(ENG_PATH), "exec"), mod.__dict__)
    return mod


ENG = _load_engine("dgtf_v2425_actual")


class _FakeRetryOA:
    """第一次请求抛可重试异常，之后返回带 usage 的响应。"""
    N = 0
    PROMPT_TOKENS = 4321
    COMPLETION_TOKENS = 99

    def __init__(self, *a, **k):
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        _FakeRetryOA.N += 1
        if _FakeRetryOA.N == 1:
            raise RuntimeError("simulated transient 502")
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content='{"ok": true}'))],
            usage=SimpleNamespace(prompt_tokens=self.PROMPT_TOKENS,
                                  completion_tokens=self.COMPLETION_TOKENS,
                                  total_tokens=self.PROMPT_TOKENS + self.COMPLETION_TOKENS),
            model="qwen3.6-35b-a3b")


def _mk_llm(eng, base):
    cfg = {"api": {"base_url": base, "key": "local-shim",
                   "default_model": "qwen3.6-35b-a3b",
                   "reasoner_model": "qwen3.6-35b-a3b", "timeout": 30,
                   "thinking": {"default": "disabled", "stages": {}}},
           "output": {}}
    return eng.LLM(cfg)


def _run_local(eng, fail_first=True):
    orig = eng.openai.OpenAI
    old_env = os.environ.get("DGTF_EXTERNAL_AI_CTX")
    _FakeRetryOA.N = 0 if fail_first else 1
    eng.openai.OpenAI = _FakeRetryOA
    try:
        os.environ["DGTF_EXTERNAL_AI_CTX"] = "8192"
        llm = _mk_llm(eng, "http://127.0.0.1:8080/v1")
        llm.max_retries = 3
        llm._retry_delay = lambda attempt: 0.0
        llm.call("sys", "水" * 3000, stage="s", cost_stage="s")
        return dict(getattr(llm, "prompt_budget_stats", {}) or {})
    finally:
        eng.openai.OpenAI = orig
        if old_env is None:
            os.environ.pop("DGTF_EXTERNAL_AI_CTX", None)
        else:
            os.environ["DGTF_EXTERNAL_AI_CTX"] = old_env


def group_b():
    st = _run_local(ENG, fail_first=True)
    ck("B1 重试 2 次真实请求 → calls=2 / over_calls=2",
       st.get("calls") == 2 and st.get("over_calls") == 2, st)
    ck("B2 成功响应记实测峰值",
       st.get("actual_calls") == 1
       and st.get("max_actual_prompt_tokens") == 4321
       and st.get("max_actual_total_tokens") == 4420, st)
    st2 = _run_local(ENG, fail_first=False)
    ck("B3 单次成功 → calls=1 / actual_calls=1",
       st2.get("calls") == 1 and st2.get("actual_calls") == 1, st2)
    orig = ENG.openai.OpenAI
    ENG.openai.OpenAI = _FakeRetryOA
    try:
        llm = _mk_llm(ENG, "https://api.deepseek.com/v1")
        llm.max_retries = 1
        llm.call("sys", "短", stage="s", cost_stage="s")
        ck("B4 云端端点不记本地窗口统计",
           not isinstance(getattr(llm, "prompt_budget_stats", None), dict))
    finally:
        ENG.openai.OpenAI = orig


def group_c():
    src = ENG_PATH.read_text(encoding="utf-8")
    i_loop = src.find("for attempt in range(1, _tries + 1):")
    i_obs = src.find("from dgtf_v2.local_prompt_budget import observe as _pb_observe")
    i_create = src.find("resp = self.client.chat.completions.create(**kwargs)")
    ck("C1 observe 在重试循环内、create 之前",
       0 <= i_loop < i_obs < i_create, (i_loop, i_obs, i_create))
    i_act = src.find("from dgtf_v2.local_prompt_budget import record_actual as _pb_actual")
    ck("C2 record_actual 在成功响应 usage 块内（create 之后）", i_act > i_create)
    ck("C3 版本 2.4.25 且 _pack_result 仍输出 llm_prompt_budget",
       '__version__ = "2.4.25"' in src and '_pack["llm_prompt_budget"] = dict(' in src)


def group_d():
    src = ENG_PATH.read_text(encoding="utf-8")
    obs_block = (
        '                if _pb_obs_txt is not None:\n'
        '                    try:\n'
        '                        from dgtf_v2.local_prompt_budget import observe as _pb_observe\n'
        '                        _pb_obs = _pb_observe(\n'
        '                            self, _pb_obs_txt, int(kwargs.get("max_tokens") or 0))\n'
        '                        if _pb_obs.get("over") and _pb_obs.get("over_calls") == 1:\n'
        '                            logger.warning(\n'
        '                                "本地提示词超上下文估算：est=%s ctx=%s（检查 --ctx 与 api.local_ctx_tokens）",\n'
        '                                _pb_obs.get("est_tokens"), _pb_obs.get("ctx"))\n'
        '                    except Exception:  # noqa: BLE001\n'
        '                        pass\n')
    ck("D1a 变异体源码含 observe 循环块", src.count(obs_block) == 1)
    m1_src = src.replace(obs_block, "", 1)
    m1 = _load_engine("dgtf_v2425_m1", m1_src)
    st1 = _run_local(m1, fail_first=True)
    ck("D1b 变异体：去掉循环内 observe → calls=0 判红", st1.get("calls") != 2, st1)

    act_block = (
        '                        if getattr(self, "_local_endpoint", False):\n'
        '                            try:\n'
        '                                from dgtf_v2.local_prompt_budget import record_actual as _pb_actual\n'
        '                                _pb_actual(self,\n'
        '                                           int(getattr(usage, "prompt_tokens", 0) or 0),\n'
        '                                           int(getattr(usage, "completion_tokens", 0) or 0))\n'
        '                            except Exception:  # noqa: BLE001\n'
        '                                pass\n')
    ck("D2a 变异体源码含 record_actual 块", src.count(act_block) == 1)
    m2_src = src.replace(act_block, "", 1)
    m2 = _load_engine("dgtf_v2425_m2", m2_src)
    st2 = _run_local(m2, fail_first=False)
    ck("D2b 变异体：去掉 record_actual → 无实测峰值判红",
       st2.get("actual_calls") != 1, st2)

    bud_src = (HERE / "local_prompt_budget.py").read_text(encoding="utf-8")
    mut_block = ('    st["max_actual_prompt_tokens"] = max(\n'
                 '        int(st.get("max_actual_prompt_tokens") or 0), pt)\n')
    ck("D3a 变异体源码含峰值更新锚点", bud_src.count(mut_block) == 1)
    mod = importlib.util.module_from_spec(importlib.util.spec_from_file_location(
        "dgtf_bud_m3", HERE / "local_prompt_budget.py"))
    sys.modules["dgtf_bud_m3"] = mod
    exec(compile(bud_src.replace(mut_block, "", 1), str(HERE / "local_prompt_budget.py"),
                 "exec"), mod.__dict__)
    o = SimpleNamespace()
    st3 = mod.record_actual(o, 4321, 99)
    ck("D3b 变异体：不更新 prompt 峰值 → 判红",
       st3.get("max_actual_prompt_tokens") != 4321, st3)


def main():
    group_a()
    group_b()
    group_c()
    group_d()
    print("PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    sys.exit(main())
