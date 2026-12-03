# -*- coding: utf-8 -*-
"""三车道 hybrid 测试：本地 + 外部工具 + 云 API 均可参与，local-only 为显式模式。"""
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


def _clear():
    for k in ("DGTF_LOCAL_ONLY", "DGTF_ALLOW_CLOUD", "DGTF_DISABLE_CLOUD",
              "DGTF_DISABLE_EXTERNAL", "DGTF_LLM_LANE"):
        os.environ.pop(k, None)
    os.environ["DGTF_LOCAL_CHAIN"] = "hybrid"
    os.environ["DGTF_HYBRID_DEPLOY"] = "1"
    os.environ["DGTF_HYBRID_MODE_FILE"] = str(ROOT / "dgtf_memory" / "hybrid_chain_mode.json")


def main() -> int:
    _clear()
    from dgtf_app import local_only as lo
    from dgtf_app import llm_credentials as lc
    from dgtf_engine.sa import backend_impls

    # A. 默认三车道
    check(lo.local_only() is False, "default_not_local_only")
    check(lo.cloud_enabled() is True, "default_cloud")
    check(lo.external_enabled() is True, "default_external")
    check(lo.llm_lane() == "local", "default_llm_lane")
    reg = backend_impls.build_registry({})
    names = set(reg.names())
    for n in ("local_hybrid", "remote", "dsh", "workbuddy_chat",
              "workbuddy_tools", "workbuddy_web", "deepseek_web", "engine"):
        check(n in names, "registry_" + n)
    if "local_hybrid" in names:
        ok, why = reg.get("local_hybrid").available({})
        check(ok, "local_hybrid_available")

    # B. 云 API 显式车道
    os.environ["DGTF_LLM_LANE"] = "cloud"
    base = lc.base_url()
    check("127.0.0.1" not in base and "deepseek" in base, "cloud_lane_base")
    check("deepseek" in lc.model(), "cloud_lane_model")
    os.environ.pop("DGTF_LLM_LANE", None)

    # C. 禁用云：本地 + 外部仍可用
    os.environ["DGTF_DISABLE_CLOUD"] = "1"
    check(lo.cloud_enabled() is False, "disable_cloud")
    names = set(backend_impls.build_registry({}).names())
    check("remote" not in names and "deepseek_web" not in names, "no_cloud_registry")
    check("local_hybrid" in names and "dsh" in names, "external_still_registered")
    os.environ.pop("DGTF_DISABLE_CLOUD", None)

    # D. 禁用外部：本地 + 云仍可用
    os.environ["DGTF_DISABLE_EXTERNAL"] = "1"
    check(lo.external_enabled() is False, "disable_external")
    names = set(backend_impls.build_registry({}).names())
    check("dsh" not in names and "workbuddy_chat" not in names, "no_external_registry")
    check("local_hybrid" in names and "remote" in names, "cloud_still_registered")
    os.environ.pop("DGTF_DISABLE_EXTERNAL", None)

    # E. 显式 local-only：只留本地
    os.environ["DGTF_LOCAL_ONLY"] = "1"
    check(lo.local_only() is True, "explicit_local_only")
    names = set(backend_impls.build_registry({}).names())
    check("local_hybrid" in names and "remote" not in names
          and "dsh" not in names, "local_only_registry")
    os.environ.pop("DGTF_LOCAL_ONLY", None)

    # F. 本地 hybrid chat 实跑
    reg = backend_impls.build_registry({})
    lb = reg.get("local_hybrid")
    if lb is not None:
        ok, _ = lb.available({})
        if ok:
            res = lb.run("只回答一个数字：1+1等于几？", {})
            check(bool(res.ok) and bool(res.answer), "local_hybrid_chat")
            print("local_hybrid:", str(res.answer)[:30], res.note)
    if FAILS:
        print("FAIL:", ",".join(FAILS))
        return 1
    print("THREE-LANE HYBRID PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
