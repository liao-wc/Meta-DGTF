# -*- coding: utf-8 -*-
"""V2.4.21 判据：过程读数不冒充结论 + 空答案不进待签署 + choice_solver 本地约束。

- A：_ledger_fallback_text 契约（无候选不拼过程读数；有真实候选保留）
- B：answer_at_stop.synthesize 真实入口（空答案失败留痕；不污染 answer_summary）
- C：human_signoff.make_request 真实入口（空答案不落盘；有答案仍可签）
- D：choice_solver 本地 json_schema required + 预算；云端不变
- E：引擎接线 + 变异体（恢复过程读数 / 去掉空答案守卫 / 去掉 choice required）
"""
from __future__ import annotations

import contextlib
import importlib.util
import json
import os
import sys
import tempfile
import types
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from dgtf_v2 import answer_at_stop as AAS       # noqa: E402
from dgtf_v2 import choice_solver as CS         # noqa: E402
from dgtf_v2 import external_pipeline as EP     # noqa: E402
from dgtf_v2 import human_signoff as HS         # noqa: E402
from dgtf_v2 import local_prompt_budget as BUD  # noqa: E402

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
def _fake_openai(rec, content='{"answer":"B","reason":"排除 A/C/D"}', usage=None):
    fake = types.ModuleType("openai")

    class _Completions:
        def create(self, **kw):
            rec.append(kw)
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
                usage=usage or SimpleNamespace(prompt_tokens=10, completion_tokens=5,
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


def _proc_pack():
    """复刻 20261226_051155：只有过程读数，没有真实候选论断。"""
    return {"question": "水的沸点是多少摄氏度",
            "answer_summary": {"answer": ""},
            "views": {"1": {"rendered": "━━━ 修行 · entry=0 ━━━\n"
                                        "> **本层速览**：跑了 0 圈 · 候选 0\n"
                                        "【锚点】{\n【候选】（无）\n【自省】本次内容为空白，无需回看"}}}


CAND = "创造与秩序的关系不是对立的，而是相互构成并在同一账本中共同显现，本层能说的是两者同源且不可分。"


def group_a():
    ck("A1 只有过程读数 → 无账本回退文本（不冒充结论）",
       AAS._ledger_fallback_text(_proc_pack()) == "")
    r = {"question": "秩序与创造", "views": {"1": {"rendered": CAND}}}
    got = AAS._ledger_fallback_text(r)
    ck("A2 有真实候选 → 仍允许账本回退", "创造与秩序的关系" in got, got[:80])
    r2 = {"question": "秩序与创造",
          "views": {"1": {"rendered": "━━━ 修行 · entry=0 ━━━\n" + CAND}}}
    got2 = AAS._ledger_fallback_text(r2)
    ck("A3 过程读数与候选混合 → 只出候选，不含过程读数",
       "创造与秩序的关系" in got2 and "修行" not in got2, got2[:120])


def group_b():
    old = AAS._call
    old_env = AAS._load_env
    AAS._load_env = lambda: None
    try:
        r = _proc_pack()
        AAS._call = lambda *x: ("", None)
        o = AAS.synthesize(r)
        ck("B1 模型空答案+无候选 → ok=False/empty_answer/no_ledger_candidate",
           o.get("ok") is False and o.get("reason") == "empty_answer"
           and o.get("fallback_reason") == "no_ledger_candidate", o)
        ck("B2 answer_summary 不被过程读数污染",
           not str(r["answer_summary"].get("answer") or "")
           and "ledger_fallback" != r.get("answer_source"), r)

        def _raise(*x):
            raise RuntimeError("boom")
        r2 = _proc_pack()
        AAS._call = _raise
        o2 = AAS.synthesize(r2)
        ck("B3 调用异常+无候选 → 不写假结论",
           o2.get("ok") is False and str(o2.get("reason") or "").startswith("error:")
           and not str(r2["answer_summary"].get("answer") or ""), o2)

        r3 = {"question": "水的沸点是多少摄氏度", "answer_summary": {"answer": ""}}
        AAS._call = lambda *x: ('{"answer":"100 摄氏度","tension":"无",'
                                '"residual_risk":"标准大气压","falsifier":"气压偏离"}', None)
        o3 = AAS.synthesize(r3)
        ck("B4 正常模型答案仍走 native_at_stop（回归守卫）",
           o3.get("ok") and o3.get("source") == "native_at_stop"
           and "100 摄氏度" in r3["answer_summary"]["answer"], o3)
    finally:
        AAS._call = old
        AAS._load_env = old_env


def group_c():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        r = HS.make_request({"id": "run_empty", "question": "水的沸点",
                             "answer_summary": {"answer": ""}},
                            pending_dir=p, persist=True)
        ck("C1 空答案 → skipped=no_answer_not_signable 且不落盘",
           r.get("skipped") == "no_answer_not_signable" and not list(p.glob("*.json")), r)
        r2 = HS.make_request({"id": "run_ok", "question": "水的沸点",
                              "answer_summary": {"answer": "100 摄氏度"}},
                             pending_dir=p, persist=True)
        ck("C2 有答案 → 正常生成待签署请求（回归守卫）",
           r2.get("answer_excerpt") == "100 摄氏度" and len(list(p.glob("*.json"))) == 1, r2)


def _choice_ok(mod, rec=None, huge=False):
    rec = rec if rec is not None else []
    rec.clear()
    old = EP._local_llm_target
    q = "\nA. 选项一\nB. 选项二\nC. 选项三\nD. 选项四\n"
    if huge:
        q = "水" * 8000 + q
    EP._local_llm_target = lambda: {"base": "http://127.0.0.1:8080/v1",
                                    "key": "k", "model": "qwen3.6-35b-a3b",
                                    "timeout": 90}
    try:
        with _fake_openai(rec):
            mod.solve(q)
    finally:
        EP._local_llm_target = old
    if not rec:
        return False
    sc = (rec[-1].get("response_format") or {}).get("json_schema", {}).get("schema", {})
    user = rec[-1]["messages"][-1]["content"]
    return (sc.get("required") == ["answer", "reason"]
            and sc.get("properties", {}).get("answer", {}).get("type") == "string"
            and (not huge or len(user) <= BUD.char_budget()))


def group_d():
    rec = []
    ck("D1 choice_solver 本地：required 字段 + 提示词预算", _choice_ok(CS, rec, huge=True))
    ck("D2 choice_solver 本地：正常长度请求形状不变", _choice_ok(CS, rec, huge=False))

    old = EP._local_llm_target
    EP._local_llm_target = lambda: None
    # ★ 测试隔离：云端分支必须有 key 才会走 OpenAI 分支；不能依赖本地 .env
    #   （CI 无 .env → solve 直接 no_api_key，rec[-1] 仍是 D2 的本地请求）。
    _cloud_env = {"DGTF_API_KEY": "test-key",
                  "DEEPSEEK_API_KEY": "test-key",
                  "DGTF_BASE_URL": "https://api.deepseek.com/v1",
                  "DEEPSEEK_BASE_URL": "https://api.deepseek.com/v1"}
    try:
        with mock.patch.dict(os.environ, _cloud_env), _fake_openai(rec):
            CS.solve("\nA. 一\nB. 二\nC. 三\nD. 四\n" + "水" * 8000)
    finally:
        EP._local_llm_target = old
    ck("D3 choice_solver 云端：无 json_schema、不裁剪",
       "response_format" not in rec[-1] and "水" * 8000 in rec[-1]["messages"][-1]["content"])


def group_e():
    eng_src = (HERE / "engine" / "Meta-DGTF-V2.4.21.py").read_text(encoding="utf-8")
    ck("E1 引擎接线：无答案不建签署请求 + 版本 2.4.21",
       '"skipped": "no_answer_not_signable"' in eng_src
       and '__version__ = "2.4.21"' in eng_src)

    aa_src = (HERE / "answer_at_stop.py").read_text(encoding="utf-8")
    hs_src = (HERE / "human_signoff.py").read_text(encoding="utf-8")
    cs_src = (HERE / "choice_solver.py").read_text(encoding="utf-8")
    rec = []

    # 变异体 1：恢复「过程读数拼成答案」分支
    mut_aa = aa_src.replace(
        '    except Exception:  # noqa: BLE001\n        pass\n    return ""',
        '    except Exception:  # noqa: BLE001\n        pass\n'
        '    texts = [x.strip()[:800] for v in (result.get("views") or {}).values() '
        'if isinstance(v, dict) for k in ("rendered",) '
        'for x in [v.get(k) or ""] if x.strip()]\n'
        '    return "\\n".join(texts[:3])', 1)
    ck("E2a 变异体源码确实被改写", mut_aa != aa_src)
    m1 = _load_mod("mut_aa_v2421", HERE / "answer_at_stop.py", mut_aa)
    ck("E2b 变异体：恢复过程读数回退 → 判红",
       m1._ledger_fallback_text(_proc_pack()) != "")

    # 变异体 2：去掉 make_request 空答案守卫
    old_guard = '    if not text.strip():\n        return {"skipped": "no_answer_not_signable", "run_id": p.get("id")}\n'
    mut_hs = hs_src.replace(old_guard, "", 1)
    ck("E3a 变异体源码确实被改写", mut_hs != hs_src)
    m2 = _load_mod("mut_hs_v2421", HERE / "human_signoff.py", mut_hs)
    with tempfile.TemporaryDirectory() as td:
        r = m2.make_request({"id": "run_empty", "question": "q",
                             "answer_summary": {"answer": ""}},
                            pending_dir=Path(td), persist=True)
    ck("E3b 变异体：去掉空答案守卫 → 判红", r.get("skipped") != "no_answer_not_signable")

    # 变异体 3：choice_solver 去掉 required
    mut_cs = cs_src.replace('"required": ["answer", "reason"]', '"required": []', 1)
    ck("E4a 变异体源码确实被改写", mut_cs != cs_src)
    m3 = _load_mod("mut_cs_v2421", HERE / "choice_solver.py", mut_cs)
    ck("E4b 变异体：choice_solver 去掉 required → 判红",
       _choice_ok(m3, rec, huge=False) is False)


def main():
    group_a()
    group_b()
    group_c()
    group_d()
    group_e()
    print("PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    sys.exit(main())
