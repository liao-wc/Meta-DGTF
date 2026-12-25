# -*- coding: utf-8 -*-
"""V2.4.19: llm_served models include bypass + local direct calls."""

from __future__ import annotations

import importlib.util
import os
import re
import sys
import tempfile
import threading
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
P, F = [], []


def ck(name, cond, info=""):
    (P if cond else F).append(name)
    print(("PASS " if cond else "FAIL ") + name
          + ((" :: " + str(info)) if info and not cond else ""))


from dgtf_v2 import external_pipeline as ep  # noqa: E402
from dgtf_v2 import usage_ledger as ul  # noqa: E402


def _load_engine():
    def ver(p):
        m = re.search(r"V(\d+)\.(\d+)\.(\d+)", p.name)
        return tuple(int(x) for x in m.groups()) if m else (0, 0, 0)
    eng = max((HERE / "engine").glob("Meta-DGTF-V*.py"), key=ver)
    spec = importlib.util.spec_from_file_location("eng_v2419", eng)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["eng_v2419"] = mod
    spec.loader.exec_module(mod)
    return eng, mod


ENGINE, ENG = _load_engine()
SRC = ENGINE.read_text(encoding="utf-8-sig")


def _mk_llm():
    llm = object.__new__(ENG.LLM)
    llm.total_calls = 0
    llm.total_tokens = 0
    llm.ops_calls = 0
    llm.ops_tokens = 0
    llm.eval_calls = 0
    llm.eval_tokens = 0
    llm.stage_calls = {}
    llm.stage_tokens = {}
    llm.stage_ms = {}
    llm._lock = threading.Lock()
    llm.SERVED_SEEN = set()
    return llm


def group_a():
    r = {"llm_served": {"models": ["deepseek-chat"],
                        "endpoint": "http://127.0.0.1:8080/v1",
                        "local": True}}
    ul.account(r, {"prompt_tokens": 60, "completion_tokens": 20,
                   "total_tokens": 80, "calls": 2,
                   "model": "deepseek-chat,qwen-plus"},
               "external_validation")
    sv = r.get("llm_served") or {}
    ck("A1 aggregate model list merged into llm_served.models (sorted)",
       sv.get("models") == ["deepseek-chat", "qwen-plus"]
       and sv.get("endpoint") == "http://127.0.0.1:8080/v1"
       and sv.get("local") is True, sv)
    ul.account(r, {"prompt_tokens": 1, "completion_tokens": 1,
                   "total_tokens": 2, "model": "qwen-plus"},
               "external_validation")
    ck("A2 idempotent: same model not duplicated",
       (r.get("llm_served") or {}).get("models") == ["deepseek-chat", "qwen-plus"])
    r2 = {"llm_served": {"models": ["deepseek-chat"], "endpoint": "x",
                         "local": False}}
    ul.account(r2, {"prompt_tokens": 10, "completion_tokens": 5,
                    "total_tokens": 15, "model": "qwen3.6-35b-a3b"},
               "native_at_stop")
    ck("A3 bypass local model appears in llm_served.models",
       (r2.get("llm_served") or {}).get("models")
       == ["deepseek-chat", "qwen3.6-35b-a3b"], r2.get("llm_served"))
    r3 = {}
    ul.account(r3, {"prompt_tokens": 10, "completion_tokens": 5,
                    "total_tokens": 15, "model": "m"}, "choice_solver")
    ck("A4 legacy result without llm_served: not fabricated",
       "llm_served" not in r3)


def group_b():
    llm = _mk_llm()
    llm.record_local_call("self_check", calls=1, tokens=100, ms=5,
                          prompt_tokens=80, completion_tokens=20,
                          model="qwen3.6-35b-a3b")
    ck("B1 record_local_call registers model in SERVED_SEEN",
       llm.SERVED_SEEN == {"qwen3.6-35b-a3b"}, llm.SERVED_SEEN)
    llm.record_local_call("legacy_stage", calls=1, tokens=10)
    ck("B2 call without model leaves SERVED_SEEN unchanged",
       llm.SERVED_SEEN == {"qwen3.6-35b-a3b"})
    llm2 = _mk_llm()
    del llm2.SERVED_SEEN
    llm2.record_local_call("dual_judge", calls=1, tokens=10,
                           model="qwen3.6-35b-a3b")
    ck("B3 missing SERVED_SEEN attribute is lazily created",
       getattr(llm2, "SERVED_SEEN", None) == {"qwen3.6-35b-a3b"})


class _FakeCompletions:
    def create(self, **kw):
        sys_txt = str(((kw.get("messages") or [{}])[0]).get("content") or "")
        if "总守护" in sys_txt:
            content = ('{"status":"pass","self_eval":{"label":"solved",'
                       '"reason":"stub"},"reason":"stub"}')
        else:
            content = '{"label":"solved","reason":"stub"}'
        ch = SimpleNamespace(message=SimpleNamespace(content=content))
        u = SimpleNamespace(prompt_tokens=30, completion_tokens=10,
                            total_tokens=40)
        return SimpleNamespace(choices=[ch], usage=u)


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
    ep.GUARDIAN = tdir / "g.json"
    ep.GUARDIAN_LIB = tdir / "gl.json"
    ep.RULES_LIB = tdir / "r.json"
    ep.AI_LIB = tdir / "a.json"
    ep.BENCH_LIB = tdir / "b.json"
    ep._guardian_app = lambda *a, **k: None
    try:
        env_keys = ("DGTF_EXTERNAL_AI_LOCAL", "DGTF_EXTERNAL_AI_BASE",
                    "DGTF_EXTERNAL_AI_MODEL", "QWEN_API_KEY")
        old_env = {k: os.environ.get(k) for k in env_keys}
        for k in env_keys:
            os.environ.pop(k, None)
        res = {"id": "20261226_060000_demo", "question": "1+1=?",
               "answer_summary": {"answer": "2"},
               "llm_served": {"models": ["deepseek-chat"],
                              "endpoint": "http://127.0.0.1:8080/v1",
                              "local": True}}
        ep.validate_at_generation(res)
        sv = res.get("llm_served") or {}
        ck("C1 validate_at_generation real entry merges local qwen into models",
           sv.get("models") == ["deepseek-chat", "qwen3.6-35b-a3b"]
           and sv.get("endpoint") == "http://127.0.0.1:8080/v1"
           and sv.get("local") is True, sv)
    finally:
        for k, v in old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        (ep.GUARDIAN, ep.GUARDIAN_LIB, ep.RULES_LIB, ep.AI_LIB,
         ep.BENCH_LIB, ep._guardian_app) = saved
        tmp.cleanup()
        _oa.OpenAI = orig


def _wired(src):
    return ('model=str(cfg.get("model") or ""))' in src
            and src.count('model=str(cfg.get("model") or ""))') == 2
            and "_seen.add(str(model))" in src
            and "model=None) -> None:" in src)


def group_d():
    ck("D1 wiring: model kwarg at both local call sites + SERVED_SEEN register",
       _wired(SRC))
    mut = SRC.replace('model=str(cfg.get("model") or ""))', ")")
    ck("D2 mutation: drop model kwarg turns red", _wired(mut) is False)


def main():
    group_a()
    group_b()
    group_c()
    group_d()
    print("PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    sys.exit(main())
