# -*- coding: utf-8 -*-
"""DGTF 完整架构契约门：11 层 / 无引擎内核依赖 / App 接线 / 时间线。

纯 AST + import，零网络、零 API、秒级；进 fast_gate 与 final_acceptance。
"""
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_engine.sa import arch as dgtf_arch  # noqa: E402
from dgtf_engine.sa.arch import contracts, view  # noqa: E402


def test_layers():
    assert contracts.LAYER_IDS == tuple(str(i) for i in range(11)), \
        "层不是 0..10：%s" % (contracts.LAYER_IDS,)
    model = view.architecture_model()
    assert len(model["layers"]) == 11, "架构模型不是 11 层"
    assert len(model["pipeline"]) == 11, "架构卡 pipeline 不是 11 层"
    assert model["policy"]["audit"] == "five_stage"
    assert model["policy"]["publication"] == "staging_to_publish"


def test_no_engine_core_dependency():
    base = ROOT / "dgtf_super_agent" / "src" / "dgtf_arch"
    bad = []
    for p in sorted(base.glob("*.py")):
        tree = ast.parse(p.read_text(encoding="utf-8"))
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    if a.name.split(".")[0] in ("dgtf_engine", "dgtf_v2", "dgtf_app"):
                        bad.append((p.name, "import " + a.name))
            elif isinstance(n, ast.ImportFrom):
                mod = str(n.module or "")
                if mod.split(".")[0] in ("dgtf_engine", "dgtf_v2", "dgtf_app"):
                    bad.append((p.name, "from " + mod))
    assert not bad, "架构内核直接依赖引擎/App：%s" % bad


def test_app_wiring():
    src = (ROOT / "dgtf_app" / "server.py").read_text(encoding="utf-8")
    for term in ("_sa_arch_run", "dgtf_arch", "wrap_terminal_run",
                 "/api/super_agent/arch/signoff"):
        assert term in src, "App 未接架构入口：" + term


def test_timeline_has_arch_events():
    src = (ROOT / "dgtf_super_agent" / "src" / "backend_dispatch.py").read_text(
        encoding="utf-8")
    for term in ("arch_layer", "arch_audit", "arch_publish",
                 "arch_accept", "arch_external"):
        assert term in src, "timeline 缺事件映射：" + term


def test_run_contract_has_arch():
    src = (ROOT / "scripts" / "test_sa_run_contract.py").read_text(encoding="utf-8")
    assert '"arch"' in src, "run 契约未包含 arch"


def main():
    for fn in (test_layers, test_no_engine_core_dependency, test_app_wiring,
               test_timeline_has_arch_events, test_run_contract_has_arch):
        fn()
    print("SA DGTF architecture contract: PASS")


if __name__ == "__main__":
    main()
