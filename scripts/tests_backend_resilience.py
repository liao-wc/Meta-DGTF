# -*- coding: utf-8 -*-
"""Backend resilience regression: FastGate lock, watchdog live-task guard, orphan recovery."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "dgtf_app"))

PASS = 0
FAIL = 0


def ck(name, ok, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print("PASS", name)
    else:
        FAIL += 1
        print("FAIL", name, detail)


def main() -> int:
    # 1) FastGate single-flight lock
    import fast_gate as fg
    fg._GATE_LOCK = ROOT / "tmp" / ".test_fast_gate.lock"
    fg._GATE_LOCK.parent.mkdir(parents=True, exist_ok=True)
    fg._GATE_LOCK.unlink(missing_ok=True)
    ck("gate lock acquire", fg._gate_lock_acquire(1))
    ck("gate lock file exists", fg._GATE_LOCK.is_file())
    fg._gate_lock_release()
    ck("gate lock release", not fg._GATE_LOCK.exists())
    ck("gate lock re-acquire", fg._gate_lock_acquire(1))
    fg._gate_lock_release()

    # 2) watchdog live-task guard
    from dgtf_super_agent.src import watchdog as wd
    p = ROOT / "outputs" / "test_backend_resilience.run.json"
    p.write_text(json.dumps({"id": "test_backend_resilience", "question": "x",
                             "status": "running", "live": True,
                             "created_at": time.time()}), encoding="utf-8")
    try:
        ck("watchdog sees live task",
           "test_backend_resilience" in wd._live_tasks())
    finally:
        p.unlink(missing_ok=True)
    ck("watchdog clears live task", not wd._live_tasks())

    # 2a0) runtime layer coverage
    from dgtf_engine.sa.arch.sa_layer_runtime import evaluate as _lrt
    _lr_ok = _lrt({"ok": True, "answer": "done",
                   "evidence": [{"type": "shell", "returncode": 0}]},
                  {"ok": True, "evidence": []}, {"trace": {}})
    ck("layer runtime accepts shell action", _lr_ok.get("ok") is True)
    _lr_bad = _lrt({"ok": True, "answer": "done", "evidence": []},
                   {"ok": True, "evidence": []}, {"trace": {}})
    ck("layer runtime flags missing L5",
       any(str(x.get("layer")) == "5"
           for x in (_lr_bad.get("critical_missing") or [])))

    # 2a) engine 11-layer contract coverage
    from dgtf_engine.sa.arch.sa_layer_map import coverage as _cov
    _c = _cov()
    ck("sa layer map covers 11 layers",
       _c.get("total") == 11 and _c.get("mapped") == 11,
       json.dumps(_c, ensure_ascii=False)[:300])

    # 2b) autonomy policy injects episodes into planning context
    from dgtf_super_agent.src.autonomy.memory import MemoryStore
    from dgtf_super_agent.src.autonomy.policy import Policy
    _mem = MemoryStore(ROOT)
    _task = Policy(ROOT).build_task(
        {"id": "test_ctx", "title": "检查 DSH 状态",
         "objective": "检查 DSH RPC 与守护状态", "success_criteria": []},
        {}, _mem)
    _ctx = str(_task.get("task") or "")
    ck("memory lessons in plan context", "历史经验" in _ctx and len(_ctx) > 100)
    _gfb = {"id": "gfb", "title": "修复失败", "objective": "修复 X",
            "success_criteria": [], "last_error": "LayerExecutionError: boom",
            "result": {"dnt": {"layer_attribution": {
                "failed_layers": [{"layer": "3"}, {"layer": "5"}]}}}}
    _fb = str(Policy(ROOT).build_task(_gfb, {}, _mem).get("task") or "")
    ck("policy carries failure layers", "失败层：3,5" in _fb, _fb[:300])
    ck("policy carries last error", "LayerExecutionError" in _fb, _fb[:300])
    _gfb2 = {"id": "gfb2", "title": "修复失败", "objective": "修复 X",
             "success_criteria": [], "last_error": "LayerExecutionError: boom",
             "result": {"dnt": {"layer_attribution": {
                 "failed_layers": [{"layer": "3", "title": "动作治理"}],
                 "tool_empty_layers": [{"layer": "3"}]}}}}
    _fb2 = str(Policy(ROOT).build_task(_gfb2, {}, _mem).get("task") or "")
    ck("policy selects retry strategy", "重试策略" in _fb2
       and "动作治理失败" in _fb2 and "没有工具事件" in _fb2, _fb2[:300])
    _gfb3 = {"id": "gfb3", "title": "补证据", "objective": "补证据 X",
             "success_criteria": [], "last_error": "dnt_undecided",
             "result": {"dnt": {"critical_missing_layers": ["5", "7"]}}}
    _fb3 = str(Policy(ROOT).build_task(_gfb3, {}, _mem).get("task") or "")
    ck("policy carries runtime missing layers", "关键层缺失：5,7" in _fb3,
       _fb3[:300])
    ck("policy maps missing layer actions",
       "L5 工具执行证据" in _fb3 and "L7 审计证据行" in _fb3, _fb3[:500])
    _gfb4 = {"id": "gfb4", "title": "补证据", "objective": "补证据 Y",
             "success_criteria": [], "last_error": "dnt_undecided",
             "result": {"dnt": {"layer_runtime": {"critical_missing": [
                 {"layer": "5"}, {"layer": "9"}]}}}}
    _fb4 = str(Policy(ROOT).build_task(_gfb4, {}, _mem).get("task") or "")
    ck("policy reads layer_runtime critical missing",
       "关键层缺失：5,9" in _fb4 and "L5 工具执行证据" in _fb4, _fb4[:500])
    ck("memory has lessons", len(_mem.lessons(3)) > 0)

    # 2c) DNT gate: machine evidence passes, empty evidence blocks
    from dgtf_super_agent.src.autonomy.dnt_gate import evaluate as _dnt_eval
    _dg = _dnt_eval({"title": "检查 DSH", "objective": "检查 DSH 状态"},
                    {"ok": True, "answer": "done",
                     "result": {"evidence": [{"type": "shell",
                                               "command": "Get-Process",
                                               "returncode": 0}]}},
                    {"ok": True, "evidence": []})
    ck("dnt gate accepts shell evidence", _dg.get("ok") is True,
       json.dumps(_dg, ensure_ascii=False)[:300])
    _dg_b = _dnt_eval({"title": "浏览器", "objective": "打开网页并点击"},
                      {"ok": True, "answer": "done",
                       "result": {"evidence": [{"type": "browser_click",
                                                "selector": "#go", "ok": True}]}},
                      {"ok": True, "evidence": []})
    ck("dnt gate accepts browser_* evidence", _dg_b.get("ok") is True,
       json.dumps(_dg_b, ensure_ascii=False)[:300])
    _dg2 = _dnt_eval({"title": "写报告", "objective": "写报告"},
                     {"ok": True, "answer": "done"}, {"ok": True, "evidence": []})
    ck("dnt gate blocks empty evidence", _dg2.get("ok") is False,
       json.dumps(_dg2, ensure_ascii=False)[:300])
    _dg_prod = _dnt_eval(
        {"title": "生产测试目标", "objective": "运行 test 验证", "source": "app"},
        {"ok": True, "answer": "done"}, {"ok": True, "evidence": []})
    ck("dnt test bypass requires source=test",
       _dg_prod.get("ok") is False, json.dumps(_dg_prod, ensure_ascii=False)[:300])
    _dg_test = _dnt_eval(
        {"title": "P0 test", "objective": "verify", "source": "test"},
        {"ok": True, "answer": "done"}, {"ok": True, "evidence": []})
    ck("dnt test source bypass works", _dg_test.get("ok") is True)
    _dg_appr = _dnt_eval(
        {"title": "审批动作", "objective": "写文件", "source": "app"},
        {"ok": True, "answer": "该动作可能有破坏性，已暂停执行。确认请回复：批准 act-123"},
        {"ok": True, "evidence": ["output:approval_required"]})
    ck("dnt rejects pending approval", _dg_appr.get("ok") is False,
       json.dumps(_dg_appr, ensure_ascii=False)[:300])
    from dgtf_super_agent.src.autonomy import dnt_gate as _dgm
    _orig_lr = _dgm.layer_runtime
    try:
        _dgm.layer_runtime = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))
        _dg_lr = _dgm.evaluate({"title": "写文件", "objective": "写文件"},
                               {"ok": True, "answer": "done"},
                               {"ok": True, "evidence": [{"type": "shell"}]})
    finally:
        _dgm.layer_runtime = _orig_lr
    ck("dnt layer runtime fail-closed", _dg_lr.get("ok") is False,
       json.dumps(_dg_lr, ensure_ascii=False)[:300])
    from dgtf_engine.sa.arch.sa_layer_runtime import (
        evaluate as _lr_eval)
    _lr = _lr_eval({"answer": "done", "result": {
        "evidence": [{"type": "shell", "returncode": 0}],
        "meta": {"native_control": "action_governor"}}},
        {"ok": True, "evidence": []},
        {"calibration": {"x": 1}, "trace": {"x": 1},
         "layer_attribution": {"schema": "x"}})
    _obs = _lr.get("observed") or {}
    ck("layer runtime maps L0/L1/L2/L8/L10",
       all(k in _obs for k in ("0", "1", "2", "8", "10")) and not _lr.get("critical_missing"),
       json.dumps(_obs, ensure_ascii=False)[:300])
    _lr3 = _lr_eval({"answer": "done", "meta": {
        "native_control": "action_governor",
        "autonomy_policy": {"schema": "autonomy_policy_v1"}},
        "result": {"evidence": [{"type": "shell", "returncode": 0}]}},
        {"ok": True, "evidence": []},
        {"calibration": {"x": 1}, "trace": {"x": 1},
         "layer_attribution": {"schema": "x"}})
    ck("layer runtime maps L3 policy",
       "3" in (_lr3.get("observed") or {}), json.dumps(_lr3.get("observed"), ensure_ascii=False)[:300])
    _dg3 = _dnt_eval({"title": "写文件", "objective": "写文件"},
                     {"ok": True, "answer": "done",
                      "evidence": [{"type": "file_write", "path": "x",
                                    "chars": 1}]},
                     {"ok": True, "evidence": []})
    ck("dnt gate accepts file_write critical layers", _dg3.get("ok") is True,
       json.dumps(_dg3, ensure_ascii=False)[:300])
    _bad_layer = _dnt_eval(
        {"title": "x", "objective": "y"},
        {"ok": False, "answer": "",
         "result": {"lanes": {"1": {"status": "error", "tool_events": 0}}}},
        {"ok": True, "evidence": []})
    ck("dnt gate attributes failed layer",
       bool((_bad_layer.get("layer_attribution") or {}).get("failed_layers"))
       and "失败层" in str(_bad_layer.get("reason") or ""))
    from dgtf_engine.sa.arch.dnt_number_evidence import check as _num_check
    ck("dnt number evidence supported",
       _num_check("3B 激活，35B 总参数", ["35B 总参数、3B 激活"])["ok"] is True)
    ck("dnt number evidence unsupported",
       _num_check("答案是 7", ["2+3=5"])["ok"] is False)
    from dgtf_engine.sa.arch.dnt_calibration import calibrate as _cal
    _c = _cal({"state": "commit", "support": 0.9, "phase": "hard"})
    ck("dnt commit head downgraded", _c.get("effective_state") == "pending",
       json.dumps(_c, ensure_ascii=False)[:300])
    from dgtf_super_agent.src.autonomy.dnt_gate import novelty_stop as _nov
    ck("dnt novelty_stop stops repeated evidence",
       _nov([{"signature": "a"}] * 3, 2).get("stop") is True)
    ck("dnt novelty_stop keeps fresh evidence",
       _nov([{"signature": "a"}, {"signature": "b"}, {"signature": "c"}],
            2).get("stop") is False)

    # 2d) memory stores DNT + engine summary
    from dgtf_super_agent.src.autonomy.memory import MemoryStore as _MS
    _mp = ROOT / "tmp" / "test_memory_dnt.jsonl"
    _mp.unlink(missing_ok=True)
    _ms = _MS(ROOT, path=str(_mp))
    _ms.record({"id": "m1", "title": "t"}, {"type": "sa"}, "done",
               lesson="x", evidence=["e"],
               dnt={"state": "pending", "support": 0.5},
               engine={"backend": "sa_core", "n_layers": 2,
                       "layer_chain": [{"layer": "1", "status": "done"}],
                       "evidence_types": {"shell": 1}})
    _last = _ms.tail(1)[0]
    ck("memory stores dnt", (_last.get("dnt") or {}).get("state") == "pending")
    ck("memory stores engine", (_last.get("engine") or {}).get("backend") == "sa_core")
    ck("memory stores layer chain",
       bool((_last.get("engine") or {}).get("layer_chain")))
    ck("memory search hits engine", bool(_ms.search("sa_core", 3)))
    ck("memory search hits dnt", bool(_ms.search("pending", 3)))
    _ms.record({"id": "m2", "title": "hit"}, {"type": "sa"}, "done",
               lesson="hit", engine={"memory_hits": 2})
    _st = _ms.stats()
    ck("memory hit stats", _st.get("memory_hit_runs") == 1
       and _st.get("memory_hit_done") == 1, json.dumps(_st, ensure_ascii=False))
    _ms.record({"id": "m3", "title": "hint"}, {"type": "sa"}, "done",
               lesson="hint", engine={"retry_hints_n": 2})
    _st2 = _ms.stats()
    ck("retry hint stats", _st2.get("retry_hint_runs") == 1
       and _st2.get("retry_hint_done") == 1, json.dumps(_st2, ensure_ascii=False))
    _ms.record({"id": "m4", "title": "hybrid"}, {"type": "sa"}, "done",
               lesson="hybrid", engine={"hybrid_mode": "deterministic_first"})
    _st3 = _ms.stats()
    ck("hybrid mode stats",
       (_st3.get("hybrid_modes") or {}).get("deterministic_first", {}).get("done") == 1,
       json.dumps(_st3, ensure_ascii=False)[:400])
    _ms.record({"id": "m5", "title": "hybrid-ms"}, {"type": "sa"}, "done",
               lesson="hybrid-ms",
               engine={"hybrid_mode": "deterministic_first",
                       "hybrid_elapsed_ms": 120})
    _st4 = _ms.stats()
    ck("hybrid latency stats",
       (_st4.get("hybrid_modes") or {}).get("deterministic_first", {}).get("avg_ms") is not None,
       json.dumps(_st4.get("hybrid_modes"), ensure_ascii=False))
    _ms.record({"id": "m6", "title": "hybrid-arm"}, {"type": "sa"}, "done",
               lesson="hybrid-arm",
               engine={"hybrid_mode": "engine_first",
                       "hybrid_first_arm": "engine",
                       "hybrid_elapsed_ms": 90})
    _st5 = _ms.stats()
    ck("hybrid first-arm stats",
       (_st5.get("hybrid_first_arms") or {}).get("engine", {}).get("runs") >= 1,
       json.dumps(_st5.get("hybrid_first_arms"), ensure_ascii=False)[:300])
    _ms.record({"id": "m7", "title": "planner-arm"}, {"type": "sa"}, "done",
               lesson="planner-arm", engine={"planner_arm": "deterministic"})
    _st6 = _ms.stats()
    ck("planner arm stats",
       (_st6.get("planner_arms") or {}).get("deterministic", {}).get("runs") == 1,
       json.dumps(_st6.get("planner_arms"), ensure_ascii=False)[:300])
    _ms.record({"id": "m8", "title": "cloud-tokens"}, {"type": "sa"}, "done",
               lesson="cloud-tokens",
               engine={"planner_arm": "cloud", "planner_tokens": 123,
                       "hybrid_elapsed_ms": 456})
    _st7 = _ms.stats()
    ck("planner token stats",
       (_st7.get("planner_arms") or {}).get("cloud", {}).get("tokens") == 123
       and (_st7.get("planner_arms") or {}).get("cloud", {}).get("avg_ms") is not None,
       json.dumps(_st7.get("planner_arms"), ensure_ascii=False)[:300])
    ck("planner recent window stats",
       bool(_st7.get("recent_planner_arms")),
       json.dumps(_st7.get("recent_planner_arms"), ensure_ascii=False)[:300])
    import tempfile as _wtd
    from dgtf_super_agent.src.autonomy.memory import MemoryStore as _MWS
    with _wtd.TemporaryDirectory() as _wd:
        _mw = _MWS(ROOT, path=str(Path(_wd) / "m.jsonl"))
        for _i in range(5):
            _mw.record({"id": "w%d" % _i}, {"type": "sa"}, "done",
                       lesson="w", engine={"planner_arm": "local"})
        _sw = _mw.stats(window=2)
        ck("memory window length configurable",
           _sw.get("recent_window") == 2
           and (_sw.get("recent_planner_arms") or {}).get("local", {}).get("runs") == 2,
           json.dumps(_sw.get("recent_planner_arms"), ensure_ascii=False)[:300])
        _mi = _MWS(ROOT, path=str(Path(_wd) / "lesson_mem.jsonl"))
        _mi.record({"id": "L1", "title": "lesson"}, {"type": "sa"},
                   "done", lesson="LESSON_KEEP_XYZ")
        _mi.path.write_text("", encoding="utf-8")
        ck("lesson index survives memory truncation",
           "LESSON_KEEP_XYZ" in _mi.lessons(5), str(_mi.lessons(5))[:200])
        ck("lesson index search fallback",
           bool(_mi.search("LESSON_KEEP_XYZ", 3)),
           json.dumps(_mi.search("LESSON_KEEP_XYZ", 3), ensure_ascii=False)[:200])
        ck("memory decay stats",
           bool(_sw.get("decay_planner_arms"))
           and (_sw.get("decay_planner_arms") or {}).get("local", {}).get("runs") == 2,
           json.dumps(_sw.get("decay_planner_arms"), ensure_ascii=False)[:300])
    _mp.unlink(missing_ok=True)

    # 2d2) optional backend deterministic fallback
    from dgtf_super_agent.src.dgtf_native.optional_backend import (
        OptionalBackendLayerExecutor as _OB)
    ck("optional backend local arithmetic",
       _OB._local_deterministic_answer("2加3等于几？只回答数字") == "5")
    ck("optional backend local refuses chat",
       _OB._local_deterministic_answer("你好") == "")
    _long_task = ("你正在自主目标循环中工作。\n目标：纯回答\n"
                  "目标说明：只回答：1+1等于几，不使用工具\n"
                  "成功标准：实际完成\n历史经验：无")
    ck("optional backend extracts long-task arithmetic",
       _OB._local_deterministic_answer(_long_task) == "2")

    # 2d2a0000) audit chain append+verify
    import tempfile as _tf2
    from pathlib import Path as _P2
    from dgtf_engine.sa.arch import action_governor as _ag3
    with _tf2.TemporaryDirectory() as _td2:
        _orig = _ag3.AUDIT_FILE
        _ag3.AUDIT_FILE = _P2(_td2) / "audit.jsonl"
        try:
            _ag3._audit({"event": "test", "n": 1})
            _ag3._audit({"event": "test", "n": 2})
            _va = _ag3.verify_audit()
        finally:
            _ag3.AUDIT_FILE = _orig
    ck("audit chain append+verify", bool(_va.get("ok")) and _va.get("rows") == 2,
       json.dumps(_va, ensure_ascii=False)[:300])

    # 2d29f) GoalStore stale-instance finish must not lose the new goal
    import tempfile as _gtf
    from dgtf_super_agent.src.autonomy.goal_store import GoalStore as _GS
    with _gtf.TemporaryDirectory() as _gtd:
        _gp = str(Path(_gtd) / "goals.json")
        _s1 = _GS(ROOT, path=_gp)
        _s2 = _GS(ROOT, path=_gp)
        _g = _s1.add("stale-race", "stale-race", priority=1)
        _fin = _s2.finish(_g.get("id"), "done", {"x": 1})
        ck("goal store stale finish keeps goals",
           bool(_fin) and _fin.get("status") == "done", str(_fin)[:200])
        _s3 = _GS(ROOT, path=_gp)
        _g2 = _s1.add("fresh-race", "fresh-race", priority=1)
        _nxt = _s3.next_ready()
        ck("goal store stale next_ready reloads",
           str((_nxt or {}).get("id")) == str(_g2.get("id")),
           str(_nxt)[:200])

    # 2d29e) autonomy tick guard is exclusive
    from dgtf_super_agent.src.autonomy.loop import _tick_guard as _tg
    import tempfile as _ttg
    with _ttg.TemporaryDirectory() as _tdg:
        with _tg(_tdg) as _a:
            with _tg(_tdg) as _b:
                ck("autonomy tick guard exclusive",
                   bool(_a) and not bool(_b), "%s/%s" % (_a, _b))
        with _tg(_tdg) as _c:
            ck("autonomy tick guard reacquire", bool(_c), str(_c))

    # 2d2a000) hybrid evidence-first priority
    from dgtf_engine.sa.arch import hybrid_strategy as _hys
    _hp = _hys.plan("运行命令：echo A", {},
                    {"dnt": {"state": "undecided"}, "evidence": []})
    ck("hybrid evidence-first priority", _hp.get("mode") == "evidence_first",
       json.dumps(_hp, ensure_ascii=False)[:300])

    # 2d2a00) two-step followup predicate
    from dgtf_engine.sa.arch.action_governor import (
        _needs_followup as _nf)
    ck("followup after read for replace",
       _nf("将 tmp/a.txt 里的 A 替换为 B，并确认", "file_read"))
    ck("no followup for pure read",
       not _nf("读取 a.txt 并解释", "file_read"))

    # 2d2a00) full-access workspace overwrite is allowed
    import tempfile as _tf
    from dgtf_engine.sa.arch import action_governor as _ag2
    with _tf.TemporaryDirectory() as _td:
        _p = Path(_td) / "tmp" / "ow.txt"
        _p.parent.mkdir(parents=True, exist_ok=True)
        _p.write_text("old", encoding="utf-8")
        _ow = _ag2.handle("创建文件 tmp/ow.txt，内容为 new",
                          {"root": _td, "permission": "danger-full-access",
                           "session_id": "ow-test"})
        ck("full access overwrite allowed",
           bool(_ow and _ow.get("ok")) and _p.read_text(encoding="utf-8") == "new",
           json.dumps(_ow or {}, ensure_ascii=False)[:300])
        _p.write_text("old", encoding="utf-8")
        _ow2 = _ag2.handle("创建文件 tmp/ow.txt，内容为 new",
                           {"root": _td, "permission": "workspace-write",
                            "session_id": "ow-test2"})
        ck("workspace write existing needs approval",
           (str(_ow2.get("stop_reason")) == "approval_required"
            and _p.read_text(encoding="utf-8") == "old"),
           json.dumps(_ow2 or {}, ensure_ascii=False)[:300])

    # 2d2a0) planner receives DNT retry hints
    from dgtf_engine.sa.arch.action_governor import (
        _retry_hint_lines as _rhl)
    _hint_task = "目标\n运行时关键层缺失：5,7\n补证据动作：L5 工具执行证据\n其他"
    ck("planner extracts retry hints", len(_rhl(_hint_task)) == 2)

    # 2d2a) Windows PATH refresh from registry
    from dgtf_engine.sa.arch.action_governor import (
        _refresh_env_path as _rpath)
    _rpath()
    import os as _os
    ck("windows PATH refresh", bool(_os.environ.get("PATH")) and
       any("Python" in x for x in _os.environ.get("PATH", "").split(_os.pathsep)))

    # 2d2b) multi-command fast plan keeps all steps
    from dgtf_engine.sa.arch import action_governor as _ag
    _mp = _ag.fast_plan("运行命令：echo A; echo B")
    ck("multi-command plan keeps steps",
       _mp.get("tool") == "shell" and ";" in str((_mp.get("args") or {}).get("command") or ""),
       json.dumps(_mp, ensure_ascii=False))

    # 2d3) autonomy runner retrieves memory hits
    from dgtf_super_agent.src.autonomy.runner import _memory_hits as _mh
    ck("runner retrieves memory lessons", bool(_mh(ROOT, "subprocess 解码", 3)))
    _long_q = ("验证记忆命中统计\n目标说明：创建报告，内容：subprocess 解码防护经验")
    _long_hits = _mem.search(_long_q, 10)
    ck("memory token search on long task",
       any("subprocess" in (str(x.get("goal_title") or "") + str(x.get("lesson") or "")).lower()
           for x in _long_hits), json.dumps(_long_hits, ensure_ascii=False)[:300])

    # 2e) stale goal recovery with short lease
    from dgtf_super_agent.src.autonomy.goal_store import GoalStore as _GS
    _gp = ROOT / "tmp" / "test_goals_stale.json"
    _gp.unlink(missing_ok=True)
    _gs = _GS(ROOT, path=str(_gp))
    _gg = _gs.add("stale-test", "stale", dedupe=False)
    _gs.start(_gg["id"])
    _old = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - 300))
    for _x in _gs._data.get("goals", []):
        if _x.get("id") == _gg["id"]:
            _x["heartbeat_at"] = _old
            _x["updated_at"] = _old
            _x["started_at"] = _old
            _x["owner_pid"] = 0
    _gs._save()
    _rows = _gs.recover_stale(max_age_s=180.0, max_retry_age_s=86400.0)
    ck("stale active goal recovered", bool(_rows),
       json.dumps(_rows, ensure_ascii=False)[:300])
    ck("recovered goal not active",
       str((_gs.get(_gg["id"]) or {}).get("status")) != "active")
    _gp.unlink(missing_ok=True)

    # 3) orphan recovery writes back to memory
    import engine_runner as er
    tid = "test_orphan_resilience_%d" % int(time.time())
    jp = er.oi.OUTPUTS_DIR / (tid + ".run.json")
    lp = er.oi.OUTPUTS_DIR / (tid + ".run.log")
    jp.write_text(json.dumps({"id": tid, "question": "孤儿恢复测试",
                              "status": "running", "live": True,
                              "app_pid": 0, "created_at": time.time() - 2,
                              "started_at": time.time() - 1, "mock": False,
                              "opts": {}, "mode": {}, "cmd": [], "error": ""}),
                  encoding="utf-8")
    lp.write_text("test log\n", encoding="utf-8")
    try:
        er.recover_orphans()
        task = er._tasks.get(tid) or {}
        ck("orphan in memory", bool(task), tid)
        ck("orphan interrupted", str(task.get("status")) == "interrupted",
           task.get("status"))
        ck("orphan live false", task.get("live") is False, task.get("live"))
    finally:
        for f in list(er.oi.OUTPUTS_DIR.glob(tid + "*")):
            f.unlink(missing_ok=True)
        for f in list(er.oi.OUTPUTS_DIR.glob("*孤儿恢复测试*")):
            f.unlink(missing_ok=True)
        er._tasks.pop(tid, None)

    print("BACKEND RESILIENCE PASS %d / FAIL %d" % (PASS, FAIL))
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
