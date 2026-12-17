# -*- coding: utf-8 -*-
"""本地混合后端 fail-fast 超时判据（默认 60s / 环境覆盖 / 超时快速失败）。"""
from __future__ import annotations

import os
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import dgtf_app  # noqa: E402
import dgtf_engine.sa.llm as llm_mod  # noqa: E402
from dgtf_engine.sa.backend_impls import LocalHybridBackend  # noqa: E402

checks = []


def ck(name, cond, detail=""):
    checks.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)) if not cond else ""))


def main() -> int:
    captured = {}

    class FakeHC(types.ModuleType):
        def preset_overrides(self, task=""):
            return {}

        def primary_base_url(self, task=""):
            return "http://127.0.0.1:8081/v1"

        def health_snapshot(self):
            return {"forge": {"ok": True}}

    fake_hc = FakeHC("dgtf_app.hybrid_chain")
    old_hc = getattr(dgtf_app, "hybrid_chain", None)
    dgtf_app.hybrid_chain = fake_hc
    sys.modules["dgtf_app.hybrid_chain"] = fake_hc

    real_cls = llm_mod.OpenAICompatibleClient

    class FakeClient:
        def __init__(self, **kw):
            captured.update(kw)

        def chat(self, msgs):
            return types.SimpleNamespace(content="ok")

    llm_mod.OpenAICompatibleClient = FakeClient
    try:
        os.environ.pop("DGTF_SA_LOCAL_CHAT_TIMEOUT", None)
        r = LocalHybridBackend().run("你好")
        ck("default_timeout_60", captured.get("timeout") == 60.0, captured.get("timeout"))
        ck("run_ok", bool(r.ok) and r.answer == "ok")

        os.environ["DGTF_SA_LOCAL_CHAT_TIMEOUT"] = "25"
        LocalHybridBackend().run("你好")
        ck("env_override", captured.get("timeout") == 25.0, captured.get("timeout"))

        os.environ["DGTF_SA_LOCAL_CHAT_TIMEOUT"] = "not-a-number"
        LocalHybridBackend().run("你好")
        ck("bad_env_fallback", captured.get("timeout") == 60.0,
           captured.get("timeout"))

        os.environ["DGTF_SA_LOCAL_CHAT_TIMEOUT"] = "5"
        LocalHybridBackend().run("你好")
        ck("clamp_min", captured.get("timeout") == 10.0, captured.get("timeout"))

        os.environ.pop("DGTF_SA_LOCAL_CHAT_TIMEOUT", None)

        class TimeoutClient(FakeClient):
            def chat(self, msgs):
                raise TimeoutError("timed out")

        llm_mod.OpenAICompatibleClient = TimeoutClient
        r2 = LocalHybridBackend().run("你好")
        ck("timeout_fast_fail", not r2.ok and "本地混合失败" in r2.note,
           r2.note)
    finally:
        llm_mod.OpenAICompatibleClient = real_cls
        if old_hc is None:
            try:
                delattr(dgtf_app, "hybrid_chain")
            except AttributeError:
                pass
        else:
            dgtf_app.hybrid_chain = old_hc
        sys.modules.pop("dgtf_app.hybrid_chain", None)
        os.environ.pop("DGTF_SA_LOCAL_CHAT_TIMEOUT", None)

    n_fail = sum(1 for _, ok, _ in checks if not ok)
    print("TOTAL %d PASS %d FAIL %d backend_failfast" %
          (len(checks), len(checks) - n_fail, n_fail))
    return 1 if n_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
