# -*- coding: utf-8 -*-
"""判据：混合系统模式部署控制面 + 任务级动态路由（默认 legacy 不受影响）。

S1 非 App 进程不读部署文件（测试/脚本仍 legacy）
S2 App 进程（DGTF_HYBRID_DEPLOY=1）读文件 → hybrid/auto/balanced
S3 环境变量优先级高于部署文件
S4 简单任务/短算术 → 4B 快通道；复杂任务 → Qwen3.6-35B
S5 全局生效配置（params.effective_flat）仅在 hybrid 部署时切本地
S6 清部署文件 → 回 legacy
S7 自带变异体：非法 mode/upstream/policy 拒绝写入
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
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


def _fake_probe(base, timeout=1.5):
    ms = {"8080": 120.0, "8081": 20.0, "8773": 5.0}
    key = next(x for x in ("8080", "8081", "8773") if x in base)
    return {"ok": True, "ms": ms[key], "models": ["m"], "url": base}


def main() -> int:
    import dgtf_app.hybrid_chain as hc
    import dgtf_app.params as prm

    td = tempfile.mkdtemp()
    old = {k: os.environ.get(k) for k in
           ("DGTF_HYBRID_MODE_FILE", "DGTF_HYBRID_DEPLOY",
            "DGTF_LOCAL_CHAIN", "DGTF_HYBRID_AUTO", "DGTF_HYBRID_UPSTREAM",
            "DGTF_HYBRID_POLICY")}
    old_probe = hc._probe_models
    try:
        os.environ["DGTF_HYBRID_MODE_FILE"] = str(Path(td) / "mode.json")
        for k in ("DGTF_HYBRID_DEPLOY", "DGTF_LOCAL_CHAIN",
                  "DGTF_HYBRID_AUTO", "DGTF_HYBRID_UPSTREAM",
                  "DGTF_HYBRID_POLICY"):
            os.environ.pop(k, None)
        hc.reset_selection_cache()

        # S1 非 App 进程：文件存在也不生效
        hc.set_deploy("hybrid", auto=True, policy="balanced")
        check(hc.mode() == "legacy", "S1_non_app_legacy")
        check(hc.auto_enabled() is False, "S1_non_app_auto_off")

        # S2 App 进程读文件
        os.environ["DGTF_HYBRID_DEPLOY"] = "1"
        check(hc.mode() == "hybrid", "S2_app_hybrid")
        check(hc.auto_enabled() is True, "S2_app_auto")
        check(hc.policy() == "balanced", "S2_app_policy")

        # S3 env 优先
        os.environ["DGTF_LOCAL_CHAIN"] = "legacy"
        check(hc.mode() == "legacy", "S3_env_mode")
        os.environ["DGTF_LOCAL_CHAIN"] = "hybrid"
        os.environ["DGTF_HYBRID_POLICY"] = "quality"
        check(hc.policy() == "quality", "S3_env_policy")
        os.environ.pop("DGTF_HYBRID_POLICY", None)

        # S4 任务级路由
        hc._probe_models = _fake_probe
        hc.reset_selection_cache()
        short = "回复 OK"
        math = "3+3 等于几？只输出数字"
        long = ("请分析并比较 Meta-DGTF 的混合链路架构与 DNT 验证方案，"
                "给出多步实现路径、证据链与动态调优取舍。")
        ss = hc.select(force=True, task=short)
        sm = hc.select(force=True, task=math)
        sl = hc.select(force=True, task=long)
        check(ss["task_complexity"] < 0.45, "S4_short_complexity")
        check(ss["upstream"] in ("shim", "forge"), "S4_short_fast")
        # 4B 快通道已替换 0.5B：短算术不再强制走 35B
        check(sm["task_complexity"] < 0.45, "S4_math_fast_complexity")
        check(sm["upstream"] in ("shim", "forge"), "S4_math_fast")
        check(sl["task_complexity"] >= 0.45, "S4_long_complexity")
        check(sl["upstream"] == "llama", "S4_long_llama")
        ovs = hc.engine_overrides({}, task=short)
        ovl = hc.engine_overrides({}, task=long)
        check(":8080" not in ovs["api.base_url"], "S4_short_not_llama")
        check(":8080" in ovl["api.base_url"], "S4_long_base")
        check(ovl["api.default_model"] == "qwen3.6-35b-a3b", "S4_long_model")

        # S5 全局生效配置
        os.environ.pop("DGTF_LOCAL_CHAIN", None)
        flat = prm.effective_flat()
        check(":8080" in str(flat.get("api.base_url")), "S5_global_local")
        hc.set_deploy("legacy", auto=False, policy="quality")
        flat2 = prm.effective_flat()
        check(":8080" not in str(flat2.get("api.base_url")), "S5_legacy_cloud")

        # S6 清文件
        hc.set_deploy("hybrid", auto=True, policy="balanced")
        check(hc.mode() == "hybrid", "S6_before_clear")
        hc.clear_deploy()
        check(hc.mode() == "legacy", "S6_after_clear")

        # S7 非法值拒绝
        for kw in ({"mode": "cloud"}, {"upstream": "cloud"},
                   {"policy": "turbo"}):
            try:
                hc.set_deploy(**kw)
                bad = False
            except ValueError:
                bad = True
            check(bad, "S7_reject_" + next(iter(kw)))
    finally:
        hc._probe_models = old_probe
        hc.reset_selection_cache()
        try:
            hc.clear_deploy()
        except Exception:
            pass
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        import shutil
        shutil.rmtree(td, ignore_errors=True)

    if FAILS:
        print("FAIL:", ",".join(FAILS))
        return 1
    print("PASS: 部署模式控制面/任务级路由/全局覆盖/变异体 全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
