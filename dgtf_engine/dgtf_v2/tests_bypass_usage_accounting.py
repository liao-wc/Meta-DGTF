# -*- coding: utf-8 -*-
"""[V2.4.15] 旁路 LLM 调用（choice_solver / standalone_synthesis）记账判据。

这些模块用自己的 openai 客户端直连模型，绕过引擎 LLM 包装器；不记账就会
让 llm_calls / llm_tokens / api_usage / budget 静默低报。

覆盖：
  A. usage_ledger.account：dict/对象 usage、模型归因、缺失回落、全 0 不记；
  B. choice_solver.solve（stub OpenAI 客户端）：本地/云端均带回 usage+model，
     解析失败仍带回 usage；
  C. standalone_synthesis.synthesize：usage 带 model；
  D. 引擎接线：choice_solver 记账在 api_usage 重建之后；删掉记账行判红。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from dgtf_v2 import choice_solver as cs  # noqa: E402
from dgtf_v2 import standalone_synthesis as ss  # noqa: E402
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
    def __init__(self, content):
        self.content = content
        self.kw = None

    def create(self, **kw):
        self.kw = kw
        ch = SimpleNamespace(message=SimpleNamespace(content=self.content))
        return SimpleNamespace(choices=[ch], usage=_FakeUsage())


class _FakeChat:
    def __init__(self, content):
        self.completions = _FakeCompletions(content)


class _FakeOpenAI:
    made = []
    content = '{"answer":"B","reason":"stub","eliminated":{"A":"","B":"ok"}}'

    def __init__(self, *a, **k):
        self.kw = k
        self.chat = _FakeChat(type(self).content)
        type(self).made.append(self)


Q_CHOICE = "下列哪个是水的沸点（标准大气压）？\nA. 50 摄氏度\nB. 100 摄氏度\nC. 150 摄氏度\nD. 200 摄氏度"


def group_a():
    r = {}
    rec = ul.account(r, {"prompt_tokens": 10, "completion_tokens": 5,
                         "total_tokens": 15, "model": "qwen3.6-35b-a3b"},
                     "choice_solver")
    ck("A1 dict usage 累加 llm_calls/tokens/api_usage + 模型归因",
       rec and rec.get("model") == "qwen3.6-35b-a3b"
       and r.get("llm_calls") == 1 and r.get("llm_tokens") == 15
       and r.get("api_usage") == {"prompt_tokens": 10, "completion_tokens": 5}
       and (r.get("choice_solver_usage") or {}).get("source") == "choice_solver",
       (rec, r))
    r2 = {"llm_calls": 2, "llm_tokens": 100,
          "api_usage": {"prompt_tokens": 80, "completion_tokens": 20},
          "budget": {"used_tokens": 100}}
    rec2 = ul.account(r2, SimpleNamespace(prompt_tokens=7, completion_tokens=3,
                                          total_tokens=0),
                      "standalone_synthesis")
    ck("A2 对象 usage：累加 + 缺 model 回落 deepseek-chat + budget",
       rec2 and rec2.get("model") == "deepseek-chat"
       and rec2.get("total_tokens") == 10
       and r2.get("llm_calls") == 3 and r2.get("llm_tokens") == 110
       and r2["api_usage"].get("prompt_tokens") == 87
       and r2["api_usage"].get("completion_tokens") == 23
       and r2["budget"].get("used_tokens") == 110
       and (r2.get("standalone_synthesis_usage") or {}).get("source")
       == "standalone_synthesis", r2)
    r3 = {"llm_calls": 1}
    ck("A3 全 0 usage 不记账（返回 None，不虚增调用数）",
       ul.account(r3, {"prompt_tokens": 0, "completion_tokens": 0,
                       "total_tokens": 0}, "choice_solver") is None
       and r3 == {"llm_calls": 1})
    ck("A4 usage None / result 非 dict 不炸",
       ul.account({"x": 1}, None, "s") is None
       and ul.account(None, {"total_tokens": 5}, "s") is None)


def group_b():
    import openai as _oa
    orig = _oa.OpenAI
    _oa.OpenAI = _FakeOpenAI
    try:
        _FakeOpenAI.content = ('{"answer":"B","reason":"stub",'
                               '"eliminated":{"A":"","B":"ok"}}')
        _FakeOpenAI.made = []
        with _Env(DGTF_EXTERNAL_AI_LOCAL=None, DGTF_EXTERNAL_AI_BASE=None,
                  DGTF_EXTERNAL_AI_MODEL=None):
            r = cs.solve(Q_CHOICE)
        kw = _FakeOpenAI.made[-1].chat.completions.kw if _FakeOpenAI.made else {}
        u = r.get("usage") or {}
        ck("B1 本地 choice_solver 带回 usage(model=qwen3.6-35b-a3b)+json_schema",
           r.get("ok") is True and r.get("answer") == "B"
           and u.get("model") == "qwen3.6-35b-a3b"
           and u.get("total_tokens") == 40
           and kw.get("model") == "qwen3.6-35b-a3b"
           and (kw.get("response_format") or {}).get("type") == "json_schema"
           and (kw.get("extra_body") or {}).get("chat_template_kwargs", {}).get(
               "enable_thinking") is False, (r, kw.get("model")))

        _FakeOpenAI.made = []
        with _Env(DGTF_EXTERNAL_AI_LOCAL="0", DGTF_API_KEY="test-key",
                  DGTF_BASE_URL="https://api.deepseek.com/v1",
                  DEEPSEEK_API_KEY="test-key"):
            r2 = cs.solve(Q_CHOICE)
        kw2 = _FakeOpenAI.made[-1].chat.completions.kw if _FakeOpenAI.made else {}
        ck("B2 云端回退仍归因 deepseek-chat（且不传本地专用参数）",
           r2.get("ok") is True
           and (r2.get("usage") or {}).get("model") == "deepseek-chat"
           and kw2.get("model") == "deepseek-chat"
           and "response_format" not in kw2 and "extra_body" not in kw2,
           (r2.get("usage"), kw2.get("model")))

        _FakeOpenAI.content = "不是 JSON"
        r3 = cs.solve(Q_CHOICE)
        ck("B3 bad_answer 仍带回 usage（调用已付费）",
           r3.get("ok") is False and r3.get("reason") == "bad_answer"
           and (r3.get("usage") or {}).get("total_tokens") == 40, r3)

        _FakeOpenAI.content = '{"answer": bad}'
        r4 = cs.solve(Q_CHOICE)
        ck("B4 JSON 解析失败返回 bad_json 且 usage 不丢",
           r4.get("ok") is False and r4.get("reason") == "bad_json"
           and (r4.get("usage") or {}).get("total_tokens") == 40, r4)
    finally:
        _oa.OpenAI = orig


def group_c():
    import openai as _oa
    orig = _oa.OpenAI
    _FakeOpenAI.content = "答案是 100 摄氏度（标准大气压）。"
    _FakeOpenAI.made = []
    _oa.OpenAI = _FakeOpenAI
    try:
        cfg = {"api": {"key": "test-key", "base_url": "http://127.0.0.1:8080/v1",
                       "default_model": "qwen3.6-35b-a3b"}}
        with _Env(DGTF_API_KEY=None, OPENAI_API_KEY=None):
            r = ss.synthesize("水的沸点是多少摄氏度？", ["材料一"], config=cfg)
        kw = _FakeOpenAI.made[-1].chat.completions.kw if _FakeOpenAI.made else {}
        u = r.get("usage") or {}
        ck("C1 standalone_synthesis usage 带 model=本地 35B + 关思考",
           r.get("ok") is True and u.get("model") == "qwen3.6-35b-a3b"
           and u.get("total_tokens") == 40
           and kw.get("model") == "qwen3.6-35b-a3b"
           and (kw.get("extra_body") or {}).get("chat_template_kwargs", {}).get(
               "enable_thinking") is False, (r.get("usage"), kw.get("model")))
    finally:
        _oa.OpenAI = orig


def _wired(src):
    try:
        pos_api = src.index('packed["api_usage"] = {')
        pos_acct = src.index('_ul_acct(packed, _cs_u_raw, "choice_solver")')
    except ValueError:
        return False
    return (pos_acct > pos_api
            and '_cs_u_raw = packed.pop("_choice_solver_usage_pending", None)' in src
            and 'packed["_choice_solver_usage_pending"] = _cs.get("usage")' in src
            and '_ul_acct(result, _sa.get("usage"), "standalone_synthesis")' in src)


def group_d():
    engs = list((HERE / "engine").glob("Meta-DGTF-V*.py"))

    def _v(p):
        import re
        m = re.search(r"V(\d+)\.(\d+)\.(\d+)", p.name)
        return tuple(int(x) for x in m.groups()) if m else (0, 0, 0)

    src = max(engs, key=_v).read_text(encoding="utf-8")
    ck("D1 引擎接线：choice_solver 在 api_usage 重建之后记账 + standalone 调用后记账",
       _wired(src))
    mut = "\n".join(ln for ln in src.split("\n")
                    if '_ul_acct(packed, _cs_u_raw, "choice_solver")' not in ln)
    ck("D2 变异体（删 choice 记账行）判据判红", _wired(mut) is False)
    a_src = (HERE / "answer_at_stop.py").read_text(encoding="utf-8")
    ck("D3 answer_at_stop 委托 usage_ledger（单一记账实现）",
       'from dgtf_v2.usage_ledger import account as _ul_account' in a_src
       and '_ul_account(result, usage, "native_at_stop")' in a_src)


def main():
    group_a()
    group_b()
    group_c()
    group_d()
    print("PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    sys.exit(main())
