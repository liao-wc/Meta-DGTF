# -*- coding: utf-8 -*-
"""DGTF 完整架构契约门：11 层 / 依赖方向 / App 接线 / 时间线。

纯 AST + import，零网络、零 API、秒级；进 fast_gate 与 final_acceptance。

依赖方向（M6v/M6w 迁移后重定义）：架构内核已从 dgtf_super_agent/src 迁入
dgtf_engine/sa/arch，与引擎侧同级模块物理相邻，「零引擎依赖」不再结构可表达。
现口径为：**不得依赖 App 层**、**不得直接吃引擎单体 dgtf_engine.dgtf_v2**，
其余引擎同级依赖只能落在下面可指认的白名单里——新增一条就必须登记一条。
"""
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# 架构内核自 M6w 起迁入引擎侧 dgtf_engine/sa/arch（原 dgtf_super_agent/src 已清空）
ARCH_DIR = ROOT / "dgtf_engine" / "sa" / "arch"
SELF_PKG = "dgtf_engine.sa.arch"
MIN_ARCH_FILES = 40  # 范围自检：扫不到够多文件说明判据已空转
# 已登记的引擎侧同级依赖（白名单；不在表内即判红）
ALLOWED_ENGINE_DEPS = (
    "dgtf_engine.sa",              # 包级：from dgtf_engine.sa import X
    "dgtf_engine.sa.arch",
    "dgtf_engine.sa.llm",
    "dgtf_engine.sa.mcp_client",
    "dgtf_engine.sa.web_search",
    "dgtf_engine.sa.backend_dispatch",
    "dgtf_engine.sa.v2_port",
    "dgtf_engine.sa.native",
    "dgtf_engine.sa.executor_port",
    "dgtf_engine.sa.external_api",
    "dgtf_engine.sa.cache",
    "dgtf_engine.sa.knowledge_governance",  # 2026-12-17：检索层时效/权威/去重治理
    "dgtf_engine.sa.feedback_memory",
    "dgtf_engine.sa.sa_core",
)
FORBIDDEN_PREFIXES = ("dgtf_app", "dgtf_engine.dgtf_v2")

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


def _allowed(mod):
    # 包级 dgtf_engine.sa 只允许精确命中；若按前缀放行，等于把整个引擎侧全豁免
    if mod == "dgtf_engine.sa":
        return True
    return any(mod == a or mod.startswith(a + ".")
               for a in ALLOWED_ENGINE_DEPS if a != "dgtf_engine.sa")


def test_no_engine_core_dependency():
    """不得依赖 App 层 / 引擎单体；引擎同级依赖必须在白名单内（且必须命中）。"""
    files = sorted(ARCH_DIR.glob("*.py"))
    assert len(files) >= MIN_ARCH_FILES, \
        "架构目录扫描范围不足（%d 个文件，期望≥%d）：%s" % (
            len(files), MIN_ARCH_FILES, ARCH_DIR)
    bad = []
    allowed = 0
    for p in files:
        tree = ast.parse(p.read_text(encoding="utf-8"))
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    name = a.name
                    if name.split(".")[0] in ("dgtf_engine", "dgtf_v2", "dgtf_app"):
                        if _allowed(name):
                            allowed += 1
                        else:
                            bad.append((p.name, "import " + name))
            elif isinstance(n, ast.ImportFrom):
                if n.level:
                    continue  # 相对导入：包内引用
                mod = str(n.module or "")
                if mod.split(".")[0] in ("dgtf_engine", "dgtf_v2", "dgtf_app"):
                    if _allowed(mod):
                        allowed += 1
                    else:
                        bad.append((p.name, "from " + mod))
    assert not bad, "架构内核越界依赖（App/引擎单体/未登记同级）：%s" % bad
    assert allowed > 0, "白名单 0 命中：谓词或扫描路径可能已失效"


def test_app_wiring():
    src = (ROOT / "dgtf_app" / "server.py").read_text(encoding="utf-8")
    for term in ("_sa_arch_run", "dgtf_arch", "wrap_terminal_run",
                 "/api/super_agent/arch/signoff"):
        assert term in src, "App 未接架构入口：" + term


def test_timeline_has_arch_events():
    src = (ROOT / "dgtf_engine" / "sa" / "backend_dispatch.py").read_text(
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
