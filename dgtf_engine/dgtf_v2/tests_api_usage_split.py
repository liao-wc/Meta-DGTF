# -*- coding: utf-8 -*-
"""V2.4.18: api_usage token split reconciliation tests."""
from __future__ import annotations

import importlib.util
import re
import sys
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


def _load_engine():
    def ver(p):
        m = re.search(r"V(\d+)\.(\d+)\.(\d+)", p.name)
        return tuple(int(x) for x in m.groups()) if m else (0, 0, 0)
    eng = max((HERE / "engine").glob("Meta-DGTF-V*.py"), key=ver)
    spec = importlib.util.spec_from_file_location("eng_v2418", eng)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["eng_v2418"] = mod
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
    llm.usage_prompt_tokens = 0
    llm.usage_completion_tokens = 0
    llm.usage_cache_hit_tokens = 0
    llm.usage_cache_miss_tokens = 0
    llm.usage_has_cache_fields = False
    return llm


def group_a():
    llm = _mk_llm()
    llm.record_local_call("self_check", calls=1, tokens=100, ms=5,
                          prompt_tokens=80, completion_tokens=20)
    ck("A1 split credits api_usage",
       llm.total_tokens == 100 and llm.usage_prompt_tokens == 80
       and llm.usage_completion_tokens == 20)
    llm.record_local_call("dual_judge", calls=2, tokens=60, ms=10,
                          prompt_tokens=50, completion_tokens=10)
    split = llm.usage_prompt_tokens + llm.usage_completion_tokens
    ck("A2 accumulate and split sum == llm_tokens",
       llm.total_tokens == 160 and llm.usage_prompt_tokens == 130
       and llm.usage_completion_tokens == 30 and split == llm.total_tokens)
    llm.record_local_call("legacy_stage", calls=1, tokens=40)
    ck("A3 legacy without split does not fabricate",
       llm.total_tokens == 200 and llm.usage_prompt_tokens == 130
       and llm.usage_completion_tokens == 30)
    before = llm.total_tokens
    try:
        llm.record_local_call("bad", calls=1, tokens=10,
                              prompt_tokens="bad", completion_tokens=5)
        ok = True
    except Exception:
        ok = False
    ck("A4 bad split does not crash", ok and llm.total_tokens == before + 10)


class _FakeCompletions:
    def __init__(self):
        self.calls = 0

    def create(self, **kw):
        self.calls += 1
        msg = SimpleNamespace(content='{"a": 1}')
        ch = SimpleNamespace(message=msg)
        u = SimpleNamespace(total_tokens=40, prompt_tokens=30,
                            completion_tokens=10,
                            prompt_cache_hit_tokens=7,
                            prompt_cache_miss_tokens=23)
        return SimpleNamespace(choices=[ch], usage=u)


def group_b():
    llm = _mk_llm()
    fc = _FakeCompletions()
    llm.client = SimpleNamespace(chat=SimpleNamespace(completions=fc))
    llm.default_model = "qwen3.6-35b-a3b"
    out0 = llm._repair_json('xx {"a": 1} yy')
    ck("B1 zero-API local fix credits nothing",
       out0 == '{"a": 1}' and fc.calls == 0
       and llm.total_tokens == 0 and llm.usage_prompt_tokens == 0)
    out2 = llm._repair_json("{a: 1}")
    split = llm.usage_prompt_tokens + llm.usage_completion_tokens
    ck("B2 json_repair call credits split and cache fields",
       out2 == '{"a": 1}' and fc.calls == 1
       and llm.total_tokens == 40 and llm.usage_prompt_tokens == 30
       and llm.usage_completion_tokens == 10
       and llm.usage_cache_hit_tokens == 7
       and llm.usage_cache_miss_tokens == 23
       and llm.usage_has_cache_fields is True
       and split == llm.total_tokens
       and llm.stage_tokens.get("json_repair") == 40, out2)


def _wired(src):
    checks = [
        src.count("self._account_api_usage(") == 3,
        "self.usage_prompt_tokens += int(" not in src,
        'completion_tokens=int(payload.get("gen_tokens") or 0))' in src,
        "prompt_tokens=_dtp, completion_tokens=_dct)" in src,
    ]
    return all(checks)


def group_c():
    ck("C1 engine wiring: single impl + both local call sites pass split",
       _wired(SRC))
    mut1 = SRC.replace("prompt_tokens=_dtp, completion_tokens=_dct)", ")")
    ck("C2 mutation: drop dual_judge split kwarg turns red",
       _wired(mut1) is False)
    mut2 = SRC.replace('completion_tokens=int(payload.get("gen_tokens") or 0))', ")")
    ck("C3 mutation: drop self_check split kwarg turns red",
       _wired(mut2) is False)


def main():
    group_a()
    group_b()
    group_c()
    print("PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    sys.exit(main())
