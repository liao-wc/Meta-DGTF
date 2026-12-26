# -*- coding: utf-8 -*-
"""V2.4.24 判据：主链本地提示词窗口观测（llm_prompt_budget）。

- A：estimate_tokens / observe 纯函数（累计、峰值、over 边界、ctx 覆盖）
- B：引擎 LLM.call 本地分支真实调用观测；云端不观测；_pack_result 字段接线
- C：变异体（去掉 observe 调用 / 去掉 _pack 字段 / 云端也观测）判红
"""
from __future__ import annotations

import importlib.util
import os
import sys
import types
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
    ck("A1 estimate_tokens = 3 × 字符数", BUD.estimate_tokens("水" * 100) == 300
       and BUD.estimate_tokens("") == 0 and BUD.estimate_tokens(None) == 0)
    o = SimpleNamespace()
    s = BUD.observe(o, "水" * 100, max_tokens=200, ctx=1000)
    ck("A2 observe 写 prompt_budget_stats 且未超窗口",
       o.prompt_budget_stats["calls"] == 1
       and o.prompt_budget_stats["over_calls"] == 0
       and o.prompt_budget_stats["max_est_tokens"] == 500
       and s["over"] is False and s["ctx"] == 1000, s)
    s2 = BUD.observe(o, "水" * 300, max_tokens=100, ctx=1000)
    ck("A3 边界 est==ctx 不算超", s2["over"] is False and s2["over_calls"] == 0, s2)
    s3 = BUD.observe(o, "水" * 301, max_tokens=100, ctx=1000)
    ck("A4 超窗口累计 over_calls 并保留峰值",
       s3["over"] is True and s3["over_calls"] == 1
       and s3["calls"] == 3 and s3["max_est_tokens"] == 1003, s3)
    o2 = SimpleNamespace()
    s4 = BUD.observe(o2, "x", max_tokens=0, ctx=90000)
    ck("A5 显式 ctx 覆盖（大窗口不超）", s4["ctx"] == 90000 and s4["over"] is False, s4)
    o3 = SimpleNamespace(prompt_budget_stats="bad")
    s5 = BUD.observe(o3, "x", max_tokens=0, ctx=100)
    ck("A6 损坏的既有统计会重置而非炸", isinstance(o3.prompt_budget_stats, dict)
       and s5["calls"] == 1, s5)
    ck("A7 不传 ctx 时走 ctx_tokens（当前配置 16384）",
       BUD.observe(SimpleNamespace(), "x")["ctx"] == BUD.ctx_tokens())


ENG_PATH = HERE / "engine" / "Meta-DGTF-V2.4.24.py"


def _load_engine(name, src=None):
    src = src if src is not None else ENG_PATH.read_text(encoding="utf-8")
    spec = importlib.util.spec_from_file_location(name, ENG_PATH)
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = str(ENG_PATH)
    sys.modules[name] = mod
    exec(compile(src, str(ENG_PATH), "exec"), mod.__dict__)
    return mod


ENG = _load_engine("dgtf_v2424_observe")


def _fake_resp(content='{"ok": true}'):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
        usage=SimpleNamespace(prompt_tokens=3, completion_tokens=2, total_tokens=5),
        model="qwen3.6-35b-a3b")


class _FakeOA:
    REC = []

    def __init__(self, *a, **k):
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        _FakeOA.REC.append(kw)
        return _fake_resp()


def _mk_llm(eng, base):
    cfg = {"api": {"base_url": base, "key": "local-shim",
                   "default_model": "qwen3.6-35b-a3b",
                   "reasoner_model": "qwen3.6-35b-a3b", "timeout": 30,
                   "thinking": {"default": "disabled", "stages": {}}},
           "output": {}}
    return eng.LLM(cfg)


def _local_obs_ok(eng):
    orig = eng.openai.OpenAI
    old_env = os.environ.get("DGTF_EXTERNAL_AI_CTX")
    eng.openai.OpenAI = _FakeOA
    try:
        os.environ["DGTF_EXTERNAL_AI_CTX"] = "8192"
        llm = _mk_llm(eng, "http://127.0.0.1:8080/v1")
        llm.call("sys", "水" * 3000, stage="s", cost_stage="s")
        st = getattr(llm, "prompt_budget_stats", {})
        return (st.get("calls") == 1 and st.get("over_calls") == 1
                and st.get("ctx") == 8192 and st.get("max_est_tokens", 0) > 8192), st
    finally:
        eng.openai.OpenAI = orig
        if old_env is None:
            os.environ.pop("DGTF_EXTERNAL_AI_CTX", None)
        else:
            os.environ["DGTF_EXTERNAL_AI_CTX"] = old_env


def _cloud_clean_ok(eng):
    orig = eng.openai.OpenAI
    eng.openai.OpenAI = _FakeOA
    try:
        llm = _mk_llm(eng, "https://api.deepseek.com/v1")
        llm.call("sys", "水" * 500, stage="s", cost_stage="s")
        return not isinstance(getattr(llm, "prompt_budget_stats", None), dict)
    finally:
        eng.openai.OpenAI = orig


def group_b():
    src = ENG_PATH.read_text(encoding="utf-8")
    i_obs = src.find("from dgtf_v2.local_prompt_budget import observe as _pb_observe")
    i_msg = src.find('"messages": [\n                {"role": "system"')
    i_kk = src.find("kwargs: Dict[str, Any] = {")
    ck("B1 observe 在 messages 组装之后调用",
       0 <= i_kk < i_msg < i_obs, (i_kk, i_msg, i_obs))
    ck("B2 _pack_result 输出 llm_prompt_budget",
       '_pack["llm_prompt_budget"] = dict(' in src
       and 'getattr(self.llm, "prompt_budget_stats", {})' in src)
    ck("B3 版本 2.4.24", '__version__ = "2.4.24"' in src)

    ok, st = _local_obs_ok(ENG)
    ck("B4 本地 LLM.call 记录 calls/over_calls（8192 窗口下超限）", ok, st)
    orig = ENG.openai.OpenAI
    old_env = os.environ.get("DGTF_EXTERNAL_AI_CTX")
    ENG.openai.OpenAI = _FakeOA
    try:
        os.environ["DGTF_EXTERNAL_AI_CTX"] = "8192"
        llm = _mk_llm(ENG, "http://127.0.0.1:8080/v1")
        llm.call("sys", "水" * 3000, stage="s", cost_stage="s")
        llm.call("sys", "短", stage="s2", cost_stage="s2")
        st2 = llm.prompt_budget_stats
        ck("B5 小提示不超窗口但 calls 累计",
           st2.get("calls") == 2 and st2.get("over_calls") == 1, st2)
    finally:
        ENG.openai.OpenAI = orig
        if old_env is None:
            os.environ.pop("DGTF_EXTERNAL_AI_CTX", None)
        else:
            os.environ["DGTF_EXTERNAL_AI_CTX"] = old_env
    ck("B6 云端端点不做本地窗口观测", _cloud_clean_ok(ENG))


def _pack_ok(src):
    return ('_pack["llm_prompt_budget"] = dict(' in src
            and 'getattr(self.llm, "prompt_budget_stats", {})' in src)


def group_c():
    src = ENG_PATH.read_text(encoding="utf-8")
    block = ('                _pb_txt = "".join(str(_m.get("content") or "")\n'
             '                                  for _m in kwargs.get("messages") or [])\n'
             '                _pb = _pb_observe(self, _pb_txt, int(kwargs.get("max_tokens") or 0))\n')
    ck("C1a 变异体源码含 observe 调用锚点", src.count(block) == 1)
    m1_src = src.replace(block, '                _pb = {"over": False}\n', 1)
    ck("C1b 变异体源码确实被改写", m1_src != src)
    m1 = _load_engine("dgtf_v2424_m1", m1_src)
    ok1, st1 = _local_obs_ok(m1)
    ck("C1c 变异体：去掉 observe 调用 → 判红", ok1 is False)

    pk = ('        _pack["llm_prompt_budget"] = dict(\n'
          '            getattr(self.llm, "prompt_budget_stats", {}) or {})\n')
    ck("C2a 变异体源码含 pack 字段锚点", src.count(pk) == 1)
    m2_src = src.replace(pk, "", 1)
    ck("C2b 变异体：去掉 _pack 字段 → 判红", _pack_ok(m2_src) is False)

    guard = '        if getattr(self, "_local_endpoint", False):\n'
    obs_anchor = '            try:\n                from dgtf_v2.local_prompt_budget import observe as _pb_observe'
    ck("C3a 变异体源码含本地守卫锚点",
       src.count(guard + "            try:\n                from dgtf_v2.local_prompt_budget import observe as _pb_observe") == 1)
    # 放宽缩进：把 observe 块整体挪到顶层（云端也观测）
    blk = (guard
           + '            try:\n'
           + '                from dgtf_v2.local_prompt_budget import observe as _pb_observe\n'
           + '                _pb_txt = "".join(str(_m.get("content") or "")\n'
           + '                                  for _m in kwargs.get("messages") or [])\n'
           + '                _pb = _pb_observe(self, _pb_txt, int(kwargs.get("max_tokens") or 0))\n'
           + '                if _pb.get("over"):\n'
           + '                    logger.warning(\n'
           + '                        "本地提示词超上下文估算：est=%s ctx=%s（检查 --ctx 与 api.local_ctx_tokens）",\n'
           + '                        _pb.get("est_tokens"), _pb.get("ctx"))\n'
           + '            except Exception:  # noqa: BLE001\n'
           + '                pass\n')
    ck("C3b 变异体源码含完整 observe 块", src.count(blk) == 1)
    flat = blk.replace(guard, "").replace("\n            ", "\n        ").replace(
        "            try:", "        try:", 1)
    m3_src = src.replace(blk, flat, 1)
    ck("C3c 变异体源码确实被改写", m3_src != src)
    m3 = _load_engine("dgtf_v2424_m3", m3_src)
    ck("C3d 变异体：云端也观测 → 判红", _cloud_clean_ok(m3) is False)


def main():
    group_a()
    group_b()
    group_c()
    print("PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    sys.exit(main())
