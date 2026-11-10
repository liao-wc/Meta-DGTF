# -*- coding: utf-8 -*-
"""Run the standalone Super Agent V2 main chain on a workspace (no DGTF engine)."""
import argparse
import json
from pathlib import Path

from .v2_chain_tools import (make_llm_repair, make_llm_review,
                             make_phase_executor, make_workspace_executor,
                             structural_review)
from .v2_mainchain import SuperAgentV2MainChain
from .cost_optimizer import CachingLLM, RunCache, workspace_fingerprint
from .version import VERSION
from .soul import SOUL_VERSION


def run_workspace_chain(task, root=".", out_dir="runs", self_review=True, emit=None):
    _fp = workspace_fingerprint(root)
    _cache = RunCache(Path(out_dir) / "cache" / "run_results.json")
    _ver = VERSION + "|" + SOUL_VERSION
    _hit = _cache.get(task, root, "workspace", _ver, _fp)
    if _hit:
        _hit["cached"] = True
        # 缓存命中也要把当时的工具过程回放给界面，避免只剩“最终答案”
        if emit:
            for lane in (_hit.get("lanes") or []):
                try:
                    emit({"type": "layer_done",
                          "phase": str(lane.get("lane") or ""),
                          "data": {"tool_details": lane.get("tool_details") or [],
                                   "status": lane.get("status") or "done",
                                   "chars": lane.get("chars") or 0}})
                except Exception:
                    pass
            try:
                rv = _hit.get("review") or {}
                emit({"type": "review",
                      "data": {"text": "缓存命中：复用上次复核结果",
                               "negative": bool(rv.get("negative"))}})
            except Exception:
                pass
        return _hit, Path(out_dir) / (str(_hit.get("run_id")) + ".json")
    chain = SuperAgentV2MainChain(task, emit=emit)
    executor = make_workspace_executor(root)
    snapshot = chain.run(executor, structural_review if self_review else None)
    snapshot["cached"] = False
    path = chain.persist(Path(out_dir) / (snapshot["run_id"] + ".json"))
    _cache.put(task, root, "workspace", snapshot, _ver, _fp)
    return snapshot, path


def main(argv=None):
    ap = argparse.ArgumentParser(description="Super Agent V2 standalone workspace chain")
    ap.add_argument("task", nargs="?", default="检查工作区")
    ap.add_argument("--root", default=".")
    ap.add_argument("--out", default="runs")
    ap.add_argument("--no-review", action="store_true")
    args = ap.parse_args(argv)
    snap, path = run_workspace_chain(args.task, args.root, args.out,
                                     self_review=not args.no_review)
    print(json.dumps({"run_id": snap["run_id"], "status": snap["status"],
                      "lanes": [x["lane"] for x in snap["lanes"]],
                      "saved": path}, ensure_ascii=False))
    return 0 if snap["status"] == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())


def run_llm_chain(task, root=".", out_dir="runs", llm=None,
                  model="deepseek-chat", max_tool_steps=4, emit=None,
                  budget_tokens=0):
    """Run the standalone V2 chain with a real (or injected) LLM."""
    if llm is None:
        from .llm import OpenAICompatibleClient
        llm = OpenAICompatibleClient(model=model)
    _model = str(getattr(llm, "model", model))
    _run_cache = RunCache(Path(out_dir) / "cache" / "run_results.json")
    _fp = workspace_fingerprint(root)
    _cache_ver = VERSION + "|" + SOUL_VERSION
    _hit = _run_cache.get(task, root, _model, _cache_ver, _fp)
    if _hit:
        _hit["cached"] = True
        return _hit, Path(out_dir) / (str(_hit.get("run_id")) + ".json")
    if not isinstance(llm, CachingLLM):
        llm = CachingLLM(llm, cache_dir=Path(out_dir) / "cache",
                         budget_tokens=budget_tokens)
    chain = SuperAgentV2MainChain(task, emit=emit)
    executor = make_phase_executor(llm, root, task,
                                   max_tool_steps=max_tool_steps)
    snapshot = chain.run(executor, make_llm_review(llm), make_llm_repair(llm))
    path = chain.persist(Path(out_dir) / (snapshot["run_id"] + ".json"))
    snapshot["cost"] = llm.stats()
    snapshot["cached"] = False
    _run_cache.put(task, root, _model, snapshot, _cache_ver, _fp)
    Path(path).write_text(json.dumps(snapshot, ensure_ascii=False, indent=1),
                          encoding="utf-8")
    return snapshot, path


def run_auto_chain(task, root=".", out_dir="runs", llm=None, emit=None,
                   budget_tokens=0):
    """Prefer LLM; fall back to workspace when unavailable/failed."""
    reason = ""
    try:
        snap, path = run_llm_chain(task, root, out_dir, llm=llm, emit=emit,
                                   budget_tokens=budget_tokens)
        if snap.get("status") == "done" and str(snap.get("answer") or "").strip():
            snap["mode"] = "llm"
            Path(path).write_text(json.dumps(snap, ensure_ascii=False, indent=1),
                                  encoding="utf-8")
            return snap, path
        reason = "llm_not_done:%s" % snap.get("status")
    except Exception as exc:  # noqa: BLE001
        reason = "%s: %s" % (type(exc).__name__, exc)
    snap, path = run_workspace_chain(task, root, out_dir, emit=emit)
    snap["mode"] = "workspace"
    snap["fallback_reason"] = reason
    Path(path).write_text(json.dumps(snap, ensure_ascii=False, indent=1),
                          encoding="utf-8")
    return snap, path
