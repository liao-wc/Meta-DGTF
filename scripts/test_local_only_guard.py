# -*- coding: utf-8 -*-
"""纯本地硬门测试：hybrid 下禁止云回退，SA 注册表只留本地后端。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "dgtf_app") not in sys.path:
    sys.path.insert(0, str(ROOT / "dgtf_app"))

FAILS = []


def check(cond, label):
    if not cond:
        FAILS.append(label)


def main() -> int:
    os.environ["DGTF_LOCAL_CHAIN"] = "hybrid"
    os.environ["DGTF_HYBRID_DEPLOY"] = "1"
    os.environ["DGTF_LOCAL_ONLY"] = "1"
    os.environ["DGTF_BASE_URL"] = "https://api.deepseek.com/v1"
    os.environ["DEEPSEEK_BASE_URL"] = "https://api.deepseek.com/v1"
    os.environ.pop("DGTF_ALLOW_CLOUD", None)

    from dgtf_app import local_only
    from dgtf_app import backend_router
    from dgtf_app import llm_credentials as lc
    from dgtf_super_agent.src import backend_impls

    check(local_only.enabled() is True, "local_only_enabled")
    check(local_only.guard_url("https://api.deepseek.com/v1").startswith("http://127.0.0.1"),
          "guard_cloud_to_local")
    check(local_only.guard_url("http://127.0.0.1:8081/v1") == "http://127.0.0.1:8081/v1",
          "guard_local_unchanged")

    pts = {"cloud": {"quality_mean": 0.99, "n": 99, "tokens_mean": 100},
           "hybrid": {"quality_mean": 0.1, "n": 99, "tokens_mean": 999}}
    br = backend_router.select_backend(tier="quality", local_ok=True,
                                       points=pts)
    check(br["backend"] != "cloud", "router_no_cloud")
    check("local-only" in br["reason"], "router_local_reason")
    br2 = backend_router.select_backend(tier="quality", local_ok=False,
                                        points=pts)
    check(br2["backend"] != "cloud", "router_no_cloud_when_local_down")

    base = lc.base_url()
    check(base.startswith(("http://127.0.0.1", "http://localhost")),
          "credentials_local_base")
    check("deepseek.com" not in base, "credentials_no_cloud")
    lc.apply_env()
    check(os.getenv("DGTF_BASE_URL", "").startswith("http://127.0.0.1"),
          "apply_env_local")

    reg = backend_impls.build_registry({})
    names = set(reg.names())
    check("local_hybrid" in names, "registry_local_hybrid")
    for bad in ("remote", "dsh", "workbuddy_chat", "workbuddy_tools",
                "workbuddy_web", "deepseek_web"):
        check(bad not in names, "registry_no_" + bad)

    lb = reg.get("local_hybrid")
    ok, why = lb.available({})
    check(ok, "local_hybrid_available")
    if ok:
        res = lb.run("只回答一个数字：1+1等于几？", {})
        check(bool(res.ok) and bool(res.answer), "local_hybrid_chat")
        print("local_hybrid answer:", str(res.answer)[:40], "note:", res.note)

    # 显式人工放行云：可逆
    os.environ["DGTF_ALLOW_CLOUD"] = "1"
    check(local_only.enabled() is False, "allow_cloud_reversible")
    check(local_only.guard_url("https://api.deepseek.com/v1") ==
          "https://api.deepseek.com/v1", "allow_cloud_url")
    os.environ.pop("DGTF_ALLOW_CLOUD", None)

    if FAILS:
        print("FAIL:", ",".join(FAILS))
        return 1
    print("LOCAL-ONLY GUARD PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
