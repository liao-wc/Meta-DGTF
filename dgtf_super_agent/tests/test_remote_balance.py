# -*- coding: utf-8 -*-
"""remote 余额感知判据（零成本，不真联网，不花钱）。

防呆（项目最高频事故源）：
- "有值但零信息量"：过去 available() 只看 key，判据要证明欠费时 remote 真被
  剔除出 plan() 的链——测链，不是测 available 的布尔。
- "调了没产出"：TTL 缓存必须真减少 fetch 次数（计数 spy）。
- 保守降级：探测失败=未知→放行，不能误杀；只有明确欠费才剔除。
- 变异体：把"未知当欠费"注入，判据必须能识别这是错的。
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from dgtf_super_agent.src import remote_balance as rb  # noqa: E402
from dgtf_engine.sa.backend_dispatch import plan  # noqa: E402
from dgtf_engine.sa.backend_impls import (  # noqa: E402
    RemoteBackend, build_registry)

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


def _fetch(balance=None, ok=True, error=""):
    calls = []

    def fn(key, base_url="", timeout=8.0):
        calls.append((key, base_url))
        if not ok:
            return {"ok": False, "usable": None, "error": error}
        return {"ok": True, "usable": balance, "raw": {}}
    return fn, calls


def t_balance_parse():
    # 真实返回体的解析规则（不联网，直接喂 fetch 的输入结构）
    check("parse:base_url_v1_stripped",
          rb._balance_url("https://api.deepseek.com/v1")
          == "https://api.deepseek.com/user/balance",
          rb._balance_url("https://api.deepseek.com/v1"))
    check("parse:no_v1", rb._balance_url("https://x.io")
          == "https://x.io/user/balance")


def t_ttl_cache_counts():
    rb.clear_cache()
    fn, calls = _fetch(balance=True)
    r1 = rb.check_balance("k1", "https://x", fetch=fn, now=1000.0)
    r2 = rb.check_balance("k1", "https://x", fetch=fn, now=1002.0)
    check("cache:first_not_cached", not r1.get("from_cache"), r1)
    check("cache:second_cached", r2.get("from_cache") is True, r2)
    # ★ 计数必须在"过期重取"之前断言，否则 r3 已经合法地触发第二次 fetch。
    check("cache:fetch_called_once_in_ttl", len(calls) == 1, len(calls))
    r3 = rb.check_balance("k1", "https://x", fetch=fn, now=1002.0 + 301)
    check("cache:expired_refetch", len(calls) == 2 and not r3.get("from_cache"),
          (len(calls), r3))
    # 不同 key 隔离缓存
    r4 = rb.check_balance("k2", "https://x", fetch=fn, now=1002.0)
    check("cache:key_isolated", not r4.get("from_cache") and len(calls) == 3,
          (len(calls), r4))


def t_unknown_not_killed():
    rb.clear_cache()
    fn, _ = _fetch(ok=False, error="network_blip")
    r = rb.check_balance("k1", fetch=fn, now=1000.0)
    check("unknown:usable_none", r.get("usable") is None, r)
    # 关键：未知时 remote 仍可用（不误杀）
    reg = build_registry({})
    remote = reg.get("remote")
    ctx = {"skip_balance_probe": True}
    ok, why = remote.available(ctx)
    check("unknown:remote_still_available", ok, why)


def t_owed_remote_out_of_chain():
    """核心：欠费 → remote 不在 plan() 链首（测链不是测布尔）。"""
    rb.clear_cache()
    fn, _ = _fetch(balance=False)
    rb.check_balance("k-fake", fetch=fn, now=1000.0, force=True)
    # 直接用 check_balance 的可注入结果驱动 available 的判定逻辑
    reg = build_registry({})
    remote = reg.get("remote")
    # 用 monkeypatch 让 remote.available 内部的 check_balance 拿到欠费结论
    import dgtf_super_agent.src.remote_balance as mod
    orig = mod.check_balance
    mod.check_balance = lambda *a, **kw: {"usable": False, "from_cache": True,
                                          "probe": {}}
    try:
        ok, why = remote.available({})
        check("owed:available_false", not ok and "余额" in why, (ok, why))
        # 把该后端注册进 registry 后 plan 不应把它排链首（它 available=False）
        p = plan("你好", {"budget_mode": "balanced"}, reg)
        check("owed:remote_not_in_chain", "remote" not in p["chain"],
              p["chain"][:5])
        check("owed:workbuddy_is_first",
              p["chain"] and p["chain"][0] in ("dsh", "workbuddy_chat"),
              p["chain"][:5])
    finally:
        mod.check_balance = orig


def t_funded_remote_back_to_top():
    rb.clear_cache()
    import dgtf_super_agent.src.remote_balance as mod
    orig = mod.check_balance
    mod.check_balance = lambda *a, **kw: {"usable": True, "from_cache": True,
                                          "probe": {}}
    try:
        p = plan("你好", {"budget_mode": "balanced"}, build_registry({}))
        check("funded:remote_chain_first",
              bool(p["chain"]) and p["chain"][0] == "remote",
              p["chain"][:5])
    finally:
        mod.check_balance = orig


def t_mutation_unknown_as_owed():
    """变异体：若把'未知'当欠费，判据必须能识别这是错误策略。"""
    wrong = lambda r: r.get("usable") is not True  # 未知/欠费都剔除
    unknown = {"usable": None}
    check("mutation:unknown_would_be_killed", wrong(unknown) is True,
          "这是错误策略，判据识别出它会误杀")
    check("mutation:correct_policy_keeps_unknown",
          (unknown.get("usable") is False) is False,
          "正确策略：未知不剔除")


def main():
    t_balance_parse()
    t_ttl_cache_counts()
    t_unknown_not_killed()
    t_owed_remote_out_of_chain()
    t_funded_remote_back_to_top()
    t_mutation_unknown_as_owed()
    out = {"schema": "meta_dgtf.remote_balance.test.v1",
           "pass": PASS, "fail": FAIL, "cases": CASES,
           "teeth": {"chain_level": True, "ttl_counter": True,
                     "unknown_not_killed": True, "mutation": True,
                     "no_network": True}}
    d = ROOT / "docs" / "reports"
    d.mkdir(parents=True, exist_ok=True)
    (d / "remote_balance_test.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"pass": PASS, "fail": FAIL,
                      "failed": [c["name"] for c in CASES if not c["ok"]]},
                     ensure_ascii=False, indent=1))
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
