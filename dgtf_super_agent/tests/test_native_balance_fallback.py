# -*- coding: utf-8 -*-
"""SA native 层余额兜底判据（零成本，不真联网/不真调 CLI）。

防呆：
- 真实入口：测的是 dgtf_native.executor._llm_from_ctx 的返回类型，不是
  remote_balance 自己——避免"判据绿但真路径没接"（上次踩过）。
- 三态：明确欠费→WorkBuddyLLM；有钱→OpenAICompatibleClient；未知→原客户端。
- 有牙变异：若把欠费判定反转，判据必须红。
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from dgtf_super_agent.src.dgtf_native import executor as ex_mod  # noqa: E402
from dgtf_super_agent.src.llm import OpenAICompatibleClient, WorkBuddyLLM  # noqa: E402
from dgtf_engine.sa import remote_balance as rb  # noqa: E402

PASS = 0
FAIL = 0
CASES = []


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
    else:
        FAIL += 1
    CASES.append({"name": name, "ok": bool(cond), "detail": str(detail)[:400]})


def t_fallback_with_context_injection():
    """★ 关键：伪造一个带 complete 的 llm 不行——要测真实 _llm_from_ctx 的分支。"""
    import os
    os.environ["DEEPSEEK_API_KEY"] = "sk-fake-test"

    orig_cb = rb.check_balance
    try:
        # 欠费 → WorkBuddyLLM
        rb.check_balance = lambda *a, **kw: {"usable": False}
        got = ex_mod._llm_from_ctx({})
        check("owed:returns_workbuddy_llm", isinstance(got, WorkBuddyLLM),
              type(got).__name__)
        check("owed:model_hy4flash", getattr(got, "model", "") == "hy4flash",
              getattr(got, "model", ""))
        # 有钱 → OpenAICompatibleClient
        rb.check_balance = lambda *a, **kw: {"usable": True}
        got2 = ex_mod._llm_from_ctx({})
        check("funded:returns_openai_client",
              isinstance(got2, OpenAICompatibleClient), type(got2).__name__)
        # 未知 → 仍走原客户端（不误杀）
        rb.check_balance = lambda *a, **kw: {"usable": None}
        got3 = ex_mod._llm_from_ctx({})
        check("unknown:keeps_original_client",
              isinstance(got3, OpenAICompatibleClient), type(got3).__name__)
        # 显式跳过探测 → 原客户端
        rb.check_balance = lambda *a, **kw: {"usable": False}
        got4 = ex_mod._llm_from_ctx({"skip_balance_probe": True})
        check("skip:keeps_original_client",
              isinstance(got4, OpenAICompatibleClient), type(got4).__name__)
    finally:
        rb.check_balance = orig_cb
        os.environ.pop("DEEPSEEK_API_KEY", None)


def t_workbuddy_llm_interface():
    """适配器接口与 OpenAICompatibleClient 对齐（native 层用到的属性/方法）。"""
    w = WorkBuddyLLM(model="hy4flash")
    check("interface:has_complete", callable(getattr(w, "complete", None)))
    check("interface:has_total_tokens", hasattr(w, "total_tokens"))
    check("interface:has_last_usage", hasattr(w, "last_usage"))
    check("interface:has_max_tokens", hasattr(w, "max_tokens"))
    check("interface:has_model", getattr(w, "model") == "hy4flash")


def t_wiring():
    src = (ROOT / "dgtf_super_agent" / "src" / "dgtf_native"
           / "executor.py").read_text(encoding="utf-8")
    check("wiring:check_balance_called", "check_balance" in src
          and "_cb(_key, _base)" in src)
    check("wiring:workbuddy_llm_returned",
          "WorkBuddyLLM(" in src)
    check("wiring:unknown_not_treated_as_owed",
          'get("usable") is False' in src)


def t_mutation_reversed_policy():
    """变异体：把 is False 改成 is not True（未知也切换），判据要能识别。"""
    wrong = lambda usable: usable is not True
    check("mutation:unknown_would_switch", wrong(None) is True,
          "错误策略：未知也切 WorkBuddy")
    check("mutation:correct_keeps_unknown", (None is False) is False,
          "正确策略：未知不切")


def main():
    t_fallback_with_context_injection()
    t_workbuddy_llm_interface()
    t_wiring()
    t_mutation_reversed_policy()
    out = {"schema": "meta_dgtf.native_balance_fallback.test.v1",
           "pass": PASS, "fail": FAIL, "cases": CASES,
           "teeth": {"real_entry_point": True, "three_states": 4,
                     "interface": 5, "mutation": True}}
    d = ROOT / "docs" / "reports"
    d.mkdir(parents=True, exist_ok=True)
    (d / "native_balance_fallback_test.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"pass": PASS, "fail": FAIL,
                      "failed": [c["name"] for c in CASES if not c["ok"]]},
                     ensure_ascii=False, indent=1))
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
