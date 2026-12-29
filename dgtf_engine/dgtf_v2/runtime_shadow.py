# -*- coding: utf-8 -*-
"""B-P2 · runtime 契约影子复判（opt-in，只读，不阻断主流程）。

在引擎组装完 F2–F5 契约后，把产物映射给 `packages/dgtf_runtime` 的
`validate_stage` 再判一次，结果写入 `packed.runtime_contract`。
默认关闭：只有 `DGTF_RUNTIME` 为 1/on/true/yes 时由引擎调用。

边界：
- 只读；不改答案、不改 packed 里既有字段（只新增 runtime_contract）；
- 任何异常都被吞掉并记入 errors，绝不让影子判据影响主链路。
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

SCHEMA = "dgtf.runtime_shadow.v1"
_REPO_ROOT = Path(__file__).resolve().parents[2]
_PACKAGES = _REPO_ROOT / "packages"


def _ensure_path() -> None:
    p = str(_PACKAGES)
    if p not in sys.path:
        sys.path.insert(0, p)


def _d(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _l(value: Any) -> list:
    return list(value) if isinstance(value, (list, tuple)) else []


def artifacts_from_pack(pack: dict) -> dict[str, dict]:
    """把 packed 的四份契约映射成 runtime 可校验的产物。"""
    pack = _d(pack)
    out: dict[str, dict] = {}
    zero = _d(pack.get("zero_contract"))
    if zero:
        aspects = _l(zero.get("aspects"))
        out["0"] = {"aspects": aspects, "aspect_map": aspects,
                    "suspensions": _l(zero.get("suspensions")),
                    "probe_queue": _l(zero.get("probes")),
                    "novelty_curve": _l(zero.get("novelty_curve"))}
    one = _d(pack.get("one_contract"))
    if one:
        answers = _l(one.get("answers"))
        out["1"] = {"answers": answers, "answer_set": answers,
                    "coverage": one.get("coverage", 0.0),
                    "abstentions": _l(one.get("abstentions")),
                    "citations": _l(one.get("citations")),
                    "debt_set": _l(one.get("debt_set"))}
    both = _d(pack.get("both_argument"))
    if both:
        graph = _d(both.get("argument_graph"))
        defeated = _l(graph.get("defeated"))
        undecided = _l(graph.get("undecided"))
        out["both"] = {
            "claims": defeated + undecided,
            "defeated": defeated,
            "undecided": undecided,
            "score": 0.0,
            "synthesis": str(graph.get("synthesis") or ""),
            "argument_graph": graph,
            "tension_set": _l(both.get("tension_set")) or defeated,
        }
    allc = _d(pack.get("all_closure"))
    if allc:
        out["all"] = {
            "decision": allc.get("decision"),
            "actions": _l(allc.get("actions")),
            "not_do": _l(allc.get("not_do")),
            "residual_risks": _l(allc.get("residual_risks")),
            "provenance": _l(allc.get("provenance")),
            "confidence": allc.get("confidence", 0.0),
        }
    return out


def attach_runtime_contract(pack: dict) -> dict:
    """校验并把结果写进 ``pack["runtime_contract"]``；永不抛异常。"""
    out: dict[str, Any] = {"schema": SCHEMA, "ok": False,
                           "stages": {}, "errors": []}
    try:
        _ensure_path()
        try:
            from dgtf_runtime import (RuntimeContractError,  # noqa: PLC0415
                                      validate_stage)
        except ImportError:
            # 干净 checkout 若缺 packages/dgtf_runtime/__init__.py（曾被
            # 本地 .git/info/exclude 的 `_*` 误忽略），命名空间包仍可从
            # runtime 子模块取到同一对象，避免 CI 假红。
            from dgtf_runtime.runtime import (  # noqa: PLC0415
                RuntimeContractError, validate_stage)
    except Exception as exc:  # noqa: BLE001
        out["errors"].append("import dgtf_runtime failed: %s" % exc)
        _d(pack)["runtime_contract"] = out
        return out
    try:
        arts = artifacts_from_pack(pack)
    except Exception as exc:  # noqa: BLE001
        out["errors"].append("map pack failed: %s" % exc)
        _d(pack)["runtime_contract"] = out
        return out
    state = _d(_d(pack.get("layer_scheduler")).get("state"))
    score = state.get("tension_score")
    for stage, art in arts.items():
        if stage == "both":
            art["score"] = float(score) if isinstance(
                score, (int, float)) else 0.0
        try:
            validate_stage(stage, art)
            out["stages"][stage] = {"ok": True, "error": ""}
        except RuntimeContractError as exc:
            out["stages"][stage] = {"ok": False, "error": str(exc)}
        except Exception as exc:  # noqa: BLE001
            out["stages"][stage] = {
                "ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
    out["ok"] = bool(out["stages"]) and all(
        v.get("ok") for v in out["stages"].values())
    if not out["stages"]:
        out["errors"].append("packed 里没有可校验的 F2–F5 契约")
    _d(pack)["runtime_contract"] = out
    return out
