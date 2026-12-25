# -*- coding: utf-8 -*-
"""V2.4.20 判据：本地 35B 提示词上下文预算 + json_schema 必填字段。

- A：预算换算（16384 ctx / 3 tokens 每中文字 / 留 2048 余量；env 覆盖与地板）
- B：fit 裁剪优先级（summary → ans → q；fmt 永不裁；预算硬上界）
- C：真实入口 stub（_one / _guardian_model / answer_at_stop._call）+ 云端不变
- D：变异体（去掉 fit / 去掉 required / 去掉 char_budget 截断）必须判红
"""
from __future__ import annotations

import contextlib
import importlib.util
import json
import sys
import types
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from dgtf_v2 import local_prompt_budget as BUD  # noqa: E402
from dgtf_v2 import external_pipeline as EP      # noqa: E402
from dgtf_v2 import answer_at_stop as AAS        # noqa: E402

P, F = [], []


def ck(name, cond, info=""):
    (P if cond else F).append(name)
    print(("PASS " if cond else "FAIL ") + name
          + ((" :: " + str(info)) if info and not cond else ""))


def _load_mod(name, path, src=None):
    src = src if src is not None else path.read_text(encoding="utf-8")
    mod = types.ModuleType(name)
    mod.__file__ = str(path)
    sys.modules[name] = mod
    exec(compile(src, str(path), "exec"), mod.__dict__)
    return mod


@contextlib.contextmanager
def _fake_openai(rec):
    """在 openai 客户端边界记录真实请求参数，不发起网络调用。"""
    fake = types.ModuleType("openai")

    class _Completions:
        def create(self, **kw):
            rec.append(kw)
            content = json.dumps({
                "answer": "100 摄氏度", "tension": "t", "residual_risk": "r",
                "falsifier": "f", "label": "solved", "reason": "ok",
                "status": "pass",
                "self_eval": {"label": "solved", "reason": "ok"}}, ensure_ascii=False)
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
                usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5,
                                      total_tokens=15))

    class _Client:
        def __init__(self, *a, **k):
            self.chat = SimpleNamespace(completions=_Completions())

    fake.OpenAI = _Client
    old = sys.modules.get("openai")
    sys.modules["openai"] = fake
    try:
        yield
    finally:
        if old is None:
            sys.modules.pop("openai", None)
        else:
            sys.modules["openai"] = old


def _user_text(rec):
    return rec[-1]["messages"][-1]["content"]


def _schema(rec):
    return rec[-1]["response_format"]["json_schema"]["schema"]


def _one_ok(mod, rec):
    rec.clear()
    with _fake_openai(rec):
        mod._one("qwen3.6-35b-a3b", "http://127.0.0.1:8080/v1", "k",
                 "水" * 2000, "答案" * 4000, local=True)
    if not rec:
        return False
    sc = _schema(rec)
    return (len(_user_text(rec)) <= BUD.char_budget()
            and "只输出一个 JSON 对象" in _user_text(rec)
            and sc.get("required") == ["label", "reason"]
            and sc.get("properties", {}).get("label", {}).get("type") == "string")


def _guard_ok(mod, rec):
    rec.clear()
    old = mod._local_llm_target
    mod._local_llm_target = lambda: {"base": "http://127.0.0.1:8080/v1",
                                     "key": "k", "model": "qwen3.6-35b-a3b",
                                     "timeout": 90}
    try:
        with _fake_openai(rec):
            mod._guardian_model("水" * 2000, "答案" * 4000,
                                {"deterministic": {"status": "fail",
                                                   "note": "摘要" * 2000},
                                 "ai": {"dsh": {"label": "unsolved"}},
                                 "benchmark": {"status": "not_matched"}})
    finally:
        mod._local_llm_target = old
    if not rec:
        return False
    sc = _schema(rec)
    return (len(_user_text(rec)) <= BUD.char_budget()
            and "只输出一个 JSON 对象" in _user_text(rec)
            and sc.get("required") == ["status", "self_eval", "reason"]
            and sc.get("properties", {}).get("self_eval", {}).get("required")
            == ["label", "reason"])


def _stop_ok(mod, rec):
    rec.clear()
    with _fake_openai(rec):
        mod._call("http://127.0.0.1:8080/v1", "k", "水" * 9000)
    if not rec:
        return False
    sc = _schema(rec)
    return (len(_user_text(rec)) <= BUD.char_budget()
            and sc.get("required") == ["answer", "tension",
                                       "residual_risk", "falsifier"]
            and rec[-1].get("extra_body", {}).get("chat_template_kwargs", {})
            .get("enable_thinking") is False)


def group_a():
    ck("A1 默认预算 = (16384-2048)//3 = 4778", BUD.char_budget() == 4778,
       BUD.char_budget())
    ck("A2 env 覆盖 ctx=8192 → 2048，非法值回落默认",
       BUD.char_budget(env={"DGTF_EXTERNAL_AI_CTX": "8192"}) == 2048
       and BUD.ctx_tokens(env={"DGTF_EXTERNAL_AI_CTX": "bad"}) == 16384
       and BUD.ctx_tokens(env={"DGTF_EXTERNAL_AI_CTX": "100"}) == 1024)
    ck("A3 预算随 ctx 单调增、随 reserve 单调减",
       BUD.char_budget(ctx=8192) < BUD.char_budget(ctx=16384)
       and BUD.char_budget(ctx=16384, reserve=4096)
       < BUD.char_budget(ctx=16384, reserve=2048))


def group_b():
    fmt = "\n\n只输出一个 JSON 对象，不要输出其它内容。"
    r = BUD.fit("问题", "答案", "摘要", fmt=fmt)
    ck("B1 短输入不裁剪、fmt 原样保留",
       not r["truncated"] and r["q"] == "问题" and r["ans"] == "答案"
       and r["summary"] == "摘要" and r["fmt"] == fmt
       and r["chars"] == len("问题答案摘要" + fmt))
    r = BUD.fit("问" * 300, "答" * 5000, "摘" * 4000, fmt=fmt,
                caps={"q": 1200, "ans": 2500, "summary": 4000},
                order=("summary", "ans", "q"))
    ck("B2 长输入按 summary→ans→q 裁剪且绝不超预算",
       r["truncated"] and r["chars"] <= r["budget"]
       and r["q"] == "问" * 300 and len(r["summary"]) < 4000
       and len(r["ans"]) <= 2500 and fmt in r["fmt"] and r["fmt"] == fmt,
       (r["chars"], r["budget"], len(r["q"]), len(r["ans"]), len(r["summary"])))
    r2 = BUD.fit("问" * 3000, "答" * 5000, fmt=fmt,
                 caps={"q": 1500, "ans": 5000},
                 order=("ans", "q"))
    ck("B3 order=(ans,q) 时先裁 ans、q 在预算内不动",
       r2["q"] == "问" * 1500 and len(r2["ans"]) < 5000
       and r2["chars"] <= r2["budget"], (r2["chars"], r2["budget"]))
    r3 = BUD.fit("问" * 900, "答" * 900, "摘" * 900, fmt=fmt,
                 caps={"q": 900, "ans": 900, "summary": 900},
                 order=("summary", "ans", "q"), ctx=1024)
    ck("B4 极端小预算硬截仍不超上界", r3["chars"] <= r3["budget"],
       (r3["chars"], r3["budget"]))
    ck("B5 大 ctx 下 caps 仍生效",
       BUD.fit("问" * 5000, "答" * 9000, "摘" * 9000,
               caps={"q": 1200, "ans": 2500, "summary": 4000},
               ctx=65536)["summary"] == "摘" * 4000)


def group_c():
    rec = []
    ck("C1 _one 本地真实入口：预算内 + required 约束", _one_ok(EP, rec))
    ck("C2 _guardian_model 本地真实入口：预算内 + 嵌套 required",
       _guard_ok(EP, rec))
    ck("C3 answer_at_stop._call 本地真实入口：预算内 + 契约 required",
       _stop_ok(AAS, rec))

    # 云端路径逐字不变（不做本地预算裁剪、不加 json_schema）
    with _fake_openai(rec):
        EP._one("deepseek-chat", "https://api.deepseek.com/v1", "k",
                "问" * 2000, "答" * 9000, local=False)
    _c = _user_text(rec)
    ck("C4a _one 云端仍 q[:1500]+ans[:5000]、无 json_schema",
       "答" * 5000 in _c and "答" * 5001 not in _c
       and "response_format" not in rec[-1])
    with _fake_openai(rec):
        AAS._call("https://api.deepseek.com/v1", "k", "水" * 9000)
    ck("C4b answer_at_stop 云端不裁剪、无 json_schema",
       "水" * 9000 == _user_text(rec)
       and "response_format" not in rec[-1])


def group_d():
    ep_src = (HERE / "external_pipeline.py").read_text(encoding="utf-8")
    aa_src = (HERE / "answer_at_stop.py").read_text(encoding="utf-8")
    rec = []

    m1_src = ep_src.replace(
        '_f = _fit_prompt(q, ans, fmt=_fmt,\n'
        '                             caps={"q": 1500, "ans": 5000},\n'
        '                             overhead=len("【问题】\\n\\n【答案】"),\n'
        '                             order=("ans", "q"))',
        '_f = {"q": q[:1500], "ans": ans[:5000], "fmt": _fmt, '
        '"chars": 99999, "budget": 0, "truncated": False}', 1)
    ck("D1a 变异体源码确实被改写", m1_src != ep_src)
    m1 = _load_mod("mut_ep1", HERE / "external_pipeline.py", m1_src)
    ck("D1b 变异体：_one 去掉 fit → 判红", _one_ok(m1, rec) is False)
    m2_src = ep_src.replace(
        '_f = _fit_prompt(q, ans, summary, fmt=_fmt,\n'
        '                         caps={"q": 1200, "ans": 2500, "summary": 4000},\n'
        '                         overhead=(len("【问题】\\n") + len("\\n\\n【答案摘要】\\n")\n'
        '                                   + len("\\n\\n【三项验证】\\n")),\n'
        '                         order=("summary", "ans", "q"))',
        '_f = {"q": q[:1200], "ans": ans[:2500], '
        '"summary": summary[:4000], "fmt": _fmt, '
        '"chars": 99999, "budget": 0, "truncated": False}', 1)
    ck("D2a 变异体源码确实被改写", m2_src != ep_src)
    m2 = _load_mod("mut_ep2", HERE / "external_pipeline.py", m2_src)
    ck("D2b 变异体：guardian 去掉 fit → 判红", _guard_ok(m2, rec) is False)
    m3 = _load_mod("mut_ep3", HERE / "external_pipeline.py",
                   ep_src.replace('"required": ["label", "reason"]',
                                  '"required": []', 1))
    ck("D3 变异体：_one schema 去掉 required → 判红",
       _one_ok(m3, rec) is False)
    m4 = _load_mod("mut_aa1", HERE / "answer_at_stop.py",
                   aa_src.replace('        user_text = str(user_text or "")[:_char_budget()]\n',
                                  '', 1))
    ck("D4 变异体：answer_at_stop 去掉预算截断 → 判红",
       _stop_ok(m4, rec) is False)
    m5 = _load_mod("mut_aa2", HERE / "answer_at_stop.py",
                   aa_src.replace('"required": ["answer", "tension",\n'
                                  '                                                                "residual_risk", "falsifier"]',
                                  '"required": []', 1))
    ck("D5 变异体：answer_at_stop schema 去掉 required → 判红",
       _stop_ok(m5, rec) is False)


def main():
    group_a()
    group_b()
    group_c()
    group_d()
    print("PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    sys.exit(main())
