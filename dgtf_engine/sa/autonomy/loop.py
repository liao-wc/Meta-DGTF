# -*- coding: utf-8 -*-
"""The autonomy loop: observe → choose goal → act → verify → learn → repeat.

P0 is the closed loop. P2 self-modification is isolated in a git worktree;
P3 adds budget and an independent review gate. No action is done without a
verifier result.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import threading
import time
from pathlib import Path

from .goal_store import GoalStore
from .memory import MemoryStore
from .policy import Policy
from .review import Budget, Reviewer
from .sensors import collect as collect_sensors
from .verifier import Verifier


@contextlib.contextmanager
def _tick_guard(root):
    """跨进程 tick 互斥：同一时刻只允许一个自主循环在跑。"""
    path = Path(root) / "dgtf_memory" / "autonomy" / ".tick.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    fh = path.open("a+b")
    locked = False
    try:
        try:
            import msvcrt
        except Exception:  # noqa: BLE001
            locked = True  # 非 Windows 退化为进程内串行
        else:
            try:
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                locked = True
            except OSError:
                locked = False
        if not locked:
            yield False
            return
        yield True
    finally:
        if locked:
            try:
                import msvcrt
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            except Exception:  # noqa: BLE001
                pass
        try:
            fh.close()
        except Exception:  # noqa: BLE001
            pass


def _wants_self_modify(goal: dict) -> bool:
    text = (str(goal.get("title") or "") + " "
            + str(goal.get("objective") or ""))
    return (str(goal.get("title") or "").startswith("P2")
            or "自我修改" in text or "修改自身" in text)


class AutonomyLoop:
    def __init__(self, root=".", interval: float = 30.0, tests: str = "",
                 runner=None, allow_rollback: bool = False,
                 max_proposals: int = 3, emit=None,
                 review_required: bool = False,
                 allow_self_modify: bool = False, budget=None,
                 safety_gate=None, allow_commit_rollback: bool = False,
                 approval_required: bool = True, human_channel=None,
                 external_registry=None, app_repair: bool = True):
        self.root = Path(root).resolve()
        self.interval = max(1.0, float(interval or 30.0))
        self.tests = str(tests or "")
        self.store = GoalStore(self.root)
        self.memory = MemoryStore(self.root)
        self.policy = Policy(self.root, max_proposals=max_proposals)
        self.verifier = Verifier(self.root, allow_rollback=allow_rollback,
                                 allow_commit_rollback=allow_commit_rollback)
        self.reviewer = Reviewer(required=review_required)
        self.budget = budget or Budget()
        self.allow_self_modify = bool(allow_self_modify)
        self._runner = runner
        self.emit = emit
        # 安全：不可逆操作执行前必须人工批准（默认开）。safety_gate 可注入。
        if safety_gate is None:
            from .safety import SafetyGate
            safety_gate = SafetyGate(self.root, enabled=approval_required)
        self.safety_gate = safety_gate
        # 人类协作：需要问人的目标先发起问题并挂起，收到答复才继续。
        if human_channel is None:
            from .human_channel import HumanChannel
            human_channel = HumanChannel(self.root)
        self.human = human_channel
        # 外部系统：emit 事件经 Registry 路由到 mail/IM/CI/alert 端口。
        self.external_registry = external_registry
        # App 内线程不应再拉起第二个 App；独立 daemon 默认负责重启 App。
        self.app_repair = bool(app_repair)
        self.dir = self.root / "dgtf_memory" / "autonomy"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.stop_file = self.dir / "STOP"
        self.pause_file = self.dir / "PAUSE"
        self.status_file = self.dir / "status.json"
        self.recovery_file = self.dir / "recovery.jsonl"
        self._last_recover = 0.0
        self.last_report = {}

    def _user_runner(self, action: dict = None):
        if self._runner is not None:
            return self._runner
        from .runner import run_sa_action

        def _run(a):
            return run_sa_action(a.get("root") or self.root, a)

        return _run

    def stopped(self) -> bool:
        if os.getenv("DGTF_AUTONOMY_STOP", "").strip() in ("1", "true", "yes"):
            return True
        return self.stop_file.exists()

    def paused(self) -> bool:
        return self.pause_file.exists()

    def _write_status(self, data: dict) -> None:
        data = dict(data)
        data["schema"] = "meta_dgtf.autonomy.status.v1"
        data["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        try:
            tmp = self.status_file.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                           encoding="utf-8")
            os.replace(str(tmp), str(self.status_file))
        except Exception:
            pass
        self.last_report = data
        # 统一外部路由：所有状态（含 awaiting_* / question_requested）都经此
        # 一处分派到 mail/IM/CI/alert 端口——避免逐 emit 点接线漏半边。
        if self.external_registry is not None:
            try:
                from .external_adapters import event_to_event_name
                self.external_registry.dispatch(
                    event_to_event_name(data), data)
            except Exception:
                pass

    def _route_external(self, event: str, payload: dict) -> None:
        if self.external_registry is None:
            return
        try:
            self.external_registry.dispatch(event, payload)
        except Exception:
            pass

    def _recover_stale_goals(self) -> list:
        now = time.time()
        if now - float(self._last_recover or 0) < 60.0:
            return []
        self._last_recover = now
        try:
            # 心跳每 30s；60s 无心跳即回收。活任务不会被误杀，
            # 异常线程可在一个 tick 周期内重排。
            _stale_s = float(os.getenv("DGTF_GOAL_STALE_S", "60") or 60)
            rows = self.store.recover_stale(max_age_s=max(45.0, _stale_s),
                                            max_retry_age_s=86400.0)
        except Exception as exc:  # noqa: BLE001
            rows = [{"error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}]
        if rows:
            try:
                with self.recovery_file.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps({"ts": now, "recovered": rows},
                                        ensure_ascii=False) + chr(10))
            except Exception:
                pass
        return rows

    def tick(self) -> dict:
        with _tick_guard(self.root) as _got:
            if not _got:
                return {"ok": False, "skipped": "tick_busy"}
            return self._tick_locked()

    def _tick_locked(self) -> dict:
        if self.stopped():
            self._write_status({"state": "stopped", "goal": {}})
            return self.last_report
        if self.paused():
            self._write_status({"state": "paused", "goal": {}})
            return self.last_report
        self._recover_stale_goals()
        # 自主学习：只在真实工作区运行；temp 测试根目录不触发聊天/扫描。
        try:
            from dgtf_engine.sa.learning_agenda import ROOT as _CROOT, tick_if_due as _learn_tick
            if Path(self.root).resolve() == _CROOT:
                self.last_learning = _learn_tick()
                try:
                    from dgtf_engine.sa.self_feedback import tick as _feedback_tick
                    self.last_feedback = _feedback_tick()
                except Exception as _fe:
                    self.last_feedback = {"ok": False,
                                          "error": str(_fe)[:200]}
                try:
                    from dgtf_engine.sa.hardware_body import tick as _body_tick
                    self.last_body = _body_tick()
                except Exception as _be:
                    self.last_body = {"ok": False, "error": str(_be)[:200]}
                try:
                    from dgtf_engine.sa.hardware_scheduler import tick as _compute_tick
                    self.last_compute = _compute_tick()
                except Exception as _ce:
                    self.last_compute = {"ok": False, "error": str(_ce)[:200]}
        except Exception as _le:
            self.last_learning = {"ok": False,
                                  "error": "%s: %s" % (type(_le).__name__,
                                                        str(_le)[:200])}
        sensors = collect_sensors(self.root)
        # 外围自主层不仅跑目标，也负责 11 层与 App 的存活/健康：
        # App 掉线时按冷却重启；11 层异常进入 policy 生成修复目标。
        # ★ 2026-11-19：App 内线程（app_repair=False）不再调用 supervise。
        #   总守护是独立的 guard-only daemon；两个写者同时写 guard.json
        #   会互相覆盖 heartbeat/attempts/degraded，等于没有单一负责人。
        #   架构异常仍由 policy 直接消费 sensors["architecture"]。
        if self.app_repair:
            try:
                from dgtf_engine.sa.guard import supervise as _supervise
                _g = _supervise(self.root, sensors, repair_enabled=True)
                if _g.get("actions"):
                    sensors["guard"] = _g
            except Exception as _ge:
                sensors["guard"] = {"error": "%s: %s" % (
                    type(_ge).__name__, str(_ge)[:200])}
        goal = self.policy.next_goal(self.store, sensors, self.memory)
        if not goal:
            self._write_status({"state": "idle",
                                "sensors_summary": {
                                    "anomalies": len(sensors.get("anomalies") or [])},
                                "stats": self.store.stats()})
            return self.last_report
        # action 只 build 一次，human 门与 safety 门共用同一个 dict；
        # 若各自 build 会覆盖前一门写入的 human_answer（时序颠倒变体）。
        action = self.policy.build_task(goal, sensors, self.memory)
        # ★ 原始目标文本随 action 下传：runner 用它在 native 路由前做答案类判定。
        action["goal_title"] = str(goal.get("title") or "")
        action["goal_objective"] = str(goal.get("objective") or "")
        # ★ 把上轮 DNT 读数在“执行前”传给动作治理，供混合打法选 evidence_first。
        try:
            _pd = ((goal.get("result") or {}).get("dnt") or {})
            if _pd:
                action["dnt_state"] = _pd
        except Exception:  # noqa: BLE001
            pass
        # ★ 单目标成本策略：允许每个 goal 独立选择 prefer_cheap / 预算。
        try:
            if goal.get("prefer_cheap"):
                action["prefer_cheap"] = True
            if goal.get("prefer_cloud"):
                action["prefer_cloud"] = True
            _gb = goal.get("hybrid_budget")
            if isinstance(_gb, dict) and _gb:
                action["budget"] = dict(_gb)
        except Exception:  # noqa: BLE001
            pass
        # ★ 历史成本回传：预算估算用真实 cloud 平均 token，而非固定常数。
        try:
            _stats = self.memory.stats()
            _arms = (_stats.get("decay_planner_arms")
                     or _stats.get("recent_planner_arms")
                     or _stats.get("planner_arms") or {})
            _cloud = ((_arms or {}).get("cloud") or {})
            _cr = int(_cloud.get("runs") or 0)
            _at = _cloud.get("avg_tokens")
            _am = _cloud.get("avg_ms")
            if _cr and _at is not None:
                action["hybrid_costs"] = {
                    "cloud_avg_tokens": int(round(float(_at))),
                    "cloud_avg_ms": int(round(float(_am or 0)))
                }
            _mcp_arm = (_arms or {}).get("mcp") or {}
            if _mcp_arm:
                action.setdefault("hybrid_costs", {})["mcp_avg_ms"] = int(
                    round(float(_mcp_arm.get("avg_ms") or 0)))
            else:
                _ct = int(_cloud.get("tokens") or 0)
                if _ct and _cr:
                    action["hybrid_costs"] = {
                        "cloud_avg_tokens": int(round(_ct / _cr)),
                        "cloud_avg_ms": int(round(float(_am or 0)))}
        except Exception:  # noqa: BLE001
            pass
        # ★ 人类协作门：需要问人的目标，先发起问题并挂起；收到答复才继续。
        # 与审批门独立：问人=获取信息，审批=授权动作，两者都通过才执行。
        try:
            from .human_channel import needs_human
            if self.human is not None and needs_human(goal):
                answered = self.human.answered_for_goal(goal.get("id"))
                if not answered:
                    q = self.human.ask(
                        str(goal.get("objective") or goal.get("title") or ""),
                        context=str(goal.get("title") or ""),
                        goal_id=str(goal.get("id") or ""))
                    st = self.human.status(q.get("qid")) if q else {
                        "verdict": "no_question"}
                    if st.get("verdict") == "answered":
                        answered = st.get("item") or {}
                    else:
                        report = {"state": "awaiting_human",
                                  "goal": {"id": goal.get("id"),
                                           "title": goal.get("title")},
                                  "question": q, "question_status": st}
                        self._write_status(report)
                        msg = {"state": "question_requested",
                               "goal": report["goal"], "question": q}
                        # 外部路由不依赖 emit 是否设置——否则"emit 了没人接"
                        # 变成"没 emit 就完全不通知"，通道静默失效。
                        self._route_external("question_requested", msg)
                        try:
                            if self.emit:
                                self.emit(msg)
                                self.emit(report)
                        except Exception:
                            pass
                        return report
                # 有答复：注入到 action.task，让执行器看到人的决定。
                action["human_answer"] = str(answered.get("answer") or "")
                action["task"] = (str(action.get("task") or "")
                                  + "\n\n[人类答复] " + action["human_answer"])
        except Exception:
            pass  # 问人通道故障不能卡死主循环；审批门仍兜底

        # ★ 执行前安全门：不可逆操作先审批，pending/rejected 时绝不调用 runner。
        # ★★ gate 必须在 store.start() 之前：start 会把目标置为 active，而
        # next_ready() 只选 pending——若先 start，挂起的目标下一轮再也选不回来，
        # 批准/答复永远无法生效（读写落在不同生命周期对象的变体）。
        gate = self.safety_gate
        gate_check = (gate.check(goal, action) if gate is not None
                      else {"verdict": "allow"})
        gv = gate_check.get("verdict")
        if gv in ("require_approval", "pending", "rejected"):
            ap = gate_check.get("approval") or {}
            if gv == "require_approval":
                # 主动推送审批请求：外部路由不依赖 emit 是否设置。
                msg = {"state": "approval_requested",
                       "goal": {"id": goal.get("id"),
                                "title": goal.get("title")},
                       "approval": ap, "safety": gate_check}
                self._route_external("approval_requested", msg)
                try:
                    if self.emit:
                        self.emit(msg)
                except Exception:
                    pass
            state = "awaiting_approval" if gv != "rejected" else "approval_rejected"
            # 拒绝：目标记 failed；不算 done，也不调用 runner。
            if gv == "rejected":
                self.store.finish(goal["id"], "failed",
                                  error="approval_rejected_by_human")
            report = {"state": state, "goal": {"id": goal.get("id"),
                                               "title": goal.get("title")},
                      "safety": gate_check, "approval": ap,
                      "stats": self.store.stats()}
            self._write_status(report)
            if self.emit:
                try:
                    self.emit(report)
                except Exception:
                    pass
            return report
        if gv == "approved":
            # 批准只消费一次，防止同一审批被无限次执行。
            try:
                ap = gate_check.get("approval") or {}
                gate.store.consume(ap.get("approval_id"))
            except Exception:
                pass

        # ★ 重试提示类空转目标：直接失败，不能交给 planner 随手执行无关命令。
        try:
            from dgtf_engine.sa.arch.action_governor import is_air_spin_text as _air
            if _air(str(goal.get("title") or "") + " "
                    + str(goal.get("objective") or "")):
                try:
                    from dgtf_engine.sa.arch.action_governor import _audit as _ag_audit
                    _ag_audit({"event": "air_spin_rejected",
                               "goal_id": goal.get("id"),
                               "title": str(goal.get("title") or "")[:200],
                               "objective": str(goal.get("objective") or "")[:500]})
                except Exception:  # noqa: BLE001
                    pass
                self.store.start(goal["id"])
                self.store.finish(goal["id"], "failed",
                                  error="air_spin_rejected")
                self._write_status({"state": "idle",
                                    "goal": {"id": goal["id"],
                                             "title": goal.get("title"),
                                             "status": "failed"},
                                    "air_spin_rejected": True})
                return self.last_report
        except Exception:  # noqa: BLE001
            pass
        # gate 放行后才 start（目标进入 active，本轮真正执行）。
        started = self.store.start(goal["id"])
        worktree = None
        run_root = self.root
        verifier = self.verifier
        cp = {}
        if self.allow_self_modify and _wants_self_modify(started):
            from .worktree import WorktreeManager
            wt = WorktreeManager(self.root).create("goal:" + str(goal.get("id")))
            if wt.get("ok"):
                worktree = wt
                run_root = Path(wt["path"])
                action["root"] = str(run_root)
                verifier = Verifier(run_root, allow_rollback=True)
        cp = verifier.checkpoint("goal:" + str(goal.get("title") or ""))
        result = {}
        _phase_goal = (str(started.get("source") or "").startswith("phase")
                       or "阶段验收" in str(started.get("title") or ""))
        # ★ 执行期间保持租约：长任务不会被 180s stale 回收，
        #   同时进程/线程异常后 heartbeat 停止，目标可被回收重试。
        _hb_stop = threading.Event()
        def _hb_loop():
            while not _hb_stop.wait(30.0):
                try:
                    self.store.heartbeat(goal["id"])
                except Exception:  # noqa: BLE001
                    pass
        _hb = threading.Thread(target=_hb_loop, daemon=True,
                               name="goal-heartbeat")
        _hb.start()
        try:
            if _phase_goal:
                from .phase_report import build as _phase_build
                result = _phase_build(run_root, started)
            else:
                result = self._user_runner(action)(action)
        except Exception as exc:  # noqa: BLE001
            result = {"ok": False, "error": "%s: %s"
                      % (type(exc).__name__, str(exc)[:500])}
        finally:
            _hb_stop.set()
        # ★ L3 编排证据：policy 真实构建了本轮任务。
        try:
            _policy_meta = {
                "schema": "autonomy_policy_v1",
                "task_chars": len(str(action.get("task") or "")),
                "capability_class": str(action.get("capability_class") or ""),
                "retry_strategy": bool(action.get("retry_strategy")),
                "retry_hints": [ln[:300] for ln in
                                str(action.get("task") or "").splitlines()
                                if ("运行时关键层缺失" in ln
                                    or "补证据动作" in ln)][:4],
                "memory_lessons": len(list(action.get("memory_lessons") or [])),
            }
            if isinstance(result, dict):
                result.setdefault("meta", {})["autonomy_policy"] = _policy_meta
        except Exception:  # noqa: BLE001
            pass
        # ★ DNT L3：记录本轮证据签名，供 novelty_stop 判断是否空转。
        _hist, _nov = [], {}
        try:
            _hist = [h for h in (started.get("dnt_history") or [])
                     if isinstance(h, dict)]
            _sig_src = json.dumps({
                "answer": (result or {}).get("answer"),
                "evidence": ((result or {}).get("evidence")
                             or ((result or {}).get("result") or {}).get("evidence")
                             or [])}, ensure_ascii=False, sort_keys=True, default=str)
            _sig = hashlib.sha256(_sig_src.encode("utf-8", "replace")).hexdigest()[:16]
            _hist.append({"signature": _sig, "at": time.time()})
            self.store.patch(goal["id"], {"dnt_history": _hist[-6:]})
            from .dnt_gate import novelty_stop as _nov_fn
            _nov = _nov_fn(_hist, patience=2)
            verified["novelty"] = _nov
        except Exception:  # noqa: BLE001
            _nov = {}
        budget = self.budget.check(elapsed_s=float(result.get("elapsed_s") or 0),
                                   tokens=int(result.get("tokens") or 0))
        tests = self.tests or str(action.get("tests") or "")
        # 2026-12-09 接线：未显式指定 tests 且开关开启时，按变更文件自动推断门禁。
        #   开关解析集中在 runtime_flags（此前内联三份，语义漂移风险）。
        if not tests:
            try:
                from dgtf_engine.sa.runtime_flags import auto_gate_enabled as _ag
                if _ag():
                    tests = "auto"
            except Exception:
                pass
        verified = verifier.verify(goal, result, cp, tests=tests)
        # ★ DNT L1：三态证据门。只把“无实质证据却要完成”拦下，
        #   有 shell/file/tests 机器证据时允许 pending/undecided 继续。
        try:
            from .dnt_gate import evaluate as _dnt_evaluate
            _dnt = _dnt_evaluate(goal, result, verified)
            verified["dnt"] = _dnt
            if verified.get("ok") and not _dnt.get("ok"):
                verified = {"ok": False, "reason": "dnt_undecided",
                            "error": str(_dnt.get("reason") or "")[:1000],
                            "evidence": verified.get("evidence") or [],
                            "dnt": _dnt}
        except Exception:  # noqa: BLE001
            pass
        if verified.get("ok") and not budget.get("ok"):
            verified = {"ok": False, "reason": "budget_exceeded",
                        "error": ",".join(budget.get("errors") or []),
                        "evidence": verified.get("evidence") or []}
        if verified.get("ok") and self.reviewer.required:
            review = self.reviewer.review(goal, result, verified)
            verified["review"] = review
            if not review.get("ok"):
                verified = {"ok": False, "reason": "review_rejected",
                            "error": "; ".join(str(x) for x in
                                                (review.get("reasons") or [])),
                            "evidence": verified.get("evidence") or [],
                            "review": review}
        if worktree is not None:
            from .worktree import WorktreeManager
            manager = WorktreeManager(self.root)
            if verified.get("ok"):
                committed = manager.commit(
                    worktree, "autonomy: " + str(goal.get("title")))
                verified["worktree_commit"] = committed
                if not committed.get("ok"):
                    verified = {"ok": False, "reason": "worktree_commit_failed",
                                "error": committed.get("output", "")[:1000],
                                "evidence": verified.get("evidence") or []}
            if verified.get("ok"):
                merged = manager.merge(worktree, "autonomy: " + str(goal.get("title")))
                verified["merge"] = merged
                if not merged.get("ok"):
                    verified = {"ok": False, "reason": "merge_failed",
                                "error": merged.get("output", "")[:1000],
                                "evidence": verified.get("evidence") or []}
                manager.discard(worktree)
            else:
                verified["discarded"] = manager.discard(worktree)
        # 失败回滚：仅在显式开启 commit_rollback 且工作区/分支未自行撤销时动作。
        # worktree 场景 discard 已删除分支，无需再 revert。
        if (not verified.get("ok") and worktree is None
                and self.verifier.allow_commit_rollback and cp):
            rb = self.verifier.rollback_commits(cp)
            verified["commit_rollback"] = rb
            if not rb.get("ok") and rb.get("error") != "no_new_commits":
                verified["error"] = (str(verified.get("error") or "")
                                     + "; commit_rollback_failed:"
                                     + str(rb.get("error")))[:1000]
        # DNT trace 必须随目标结果落库，供复盘/自学习检索。
        try:
            if isinstance(result, dict) and verified.get("dnt"):
                result["dnt"] = verified.get("dnt")
        except Exception:  # noqa: BLE001
            pass
        if verified.get("ok"):
            finished = self.store.finish(goal["id"], "done", result=result,
                                         evidence=verified.get("evidence"))
            lesson = "目标完成：%s" % (goal.get("title") or "")
        elif _nov.get("stop"):
            finished = self.store.finish(
                goal["id"], "blocked", result=result,
                error="dnt_novelty_stop：连续 %d 轮无新证据，停止重试"
                      % int(_nov.get("patience") or 2))
            lesson = "目标阻塞：%s；DNT novelty_stop" % (goal.get("title") or "")
        else:
            finished = self.store.retry_or_fail(
                goal["id"], str(verified.get("error")
                                or verified.get("reason") or "verify_failed"),
                result=result)
            lesson = "目标未通过：%s；%s" % (
                goal.get("title") or "",
                str(verified.get("error") or verified.get("reason"))[:300])
        _dnt_sum, _eng_sum = {}, {}
        try:
            _d = verified.get("dnt") or {}
            _dnt_sum = {k: _d.get(k) for k in ("state", "support", "phase",
                                               "substantive", "reason")
                        if _d.get(k) is not None}
            _la = _d.get("layer_attribution") or {}
            if _la.get("failed_layers"):
                _dnt_sum["failed_layers"] = [
                    str(x.get("layer")) for x in _la.get("failed_layers")][:11]
            _lr = _d.get("layer_runtime") or {}
            if _lr:
                _dnt_sum["layer_coverage"] = _lr.get("coverage_ratio")
                _cm = _lr.get("critical_missing") or []
                if _cm:
                    _dnt_sum["critical_missing_layers"] = [
                        str(x.get("layer")) for x in _cm][:4]
            _rr = (result or {}).get("result") or {}
            _raw_layers = _rr.get("layers") or _rr.get("lanes") or {}
            _chain = []
            if isinstance(_raw_layers, dict):
                for _k, _v in list(_raw_layers.items())[:11]:
                    if isinstance(_v, dict):
                        _chain.append({
                            "layer": str(_k),
                            "title": str(_v.get("title") or "")[:60],
                            "status": str(_v.get("status") or "")[:30],
                            "tool_events": int(_v.get("tool_events") or 0)})
                    else:
                        _chain.append({"layer": str(_k), "status": str(_v)[:30]})
            elif isinstance(_raw_layers, list):
                for _i, _v in enumerate(_raw_layers[:11]):
                    _chain.append({"layer": str(_i + 1),
                                   "status": str(_v)[:60]})
            _ev_all = ((result or {}).get("evidence")
                       or _rr.get("evidence") or [])
            _ev_types = {}
            for _e in _ev_all:
                _t = str(_e.get("type") or _e.get("tool") or "?") \
                    if isinstance(_e, dict) else "str"
                _ev_types[_t] = _ev_types.get(_t, 0) + 1
            _mh = _rr.get("meta") or {}
            _top_meta = result.get("meta") if isinstance(result, dict) else {}
            _pol = ((_top_meta or {}).get("autonomy_policy")
                    or (_mh.get("autonomy_policy") if isinstance(_mh, dict) else {})
                    or {})
            _retry_hints = list(_pol.get("retry_hints") or [])
            _hyb = {}
            try:
                _hyb = ((_top_meta or {}).get("hybrid")
                        or (_mh.get("hybrid") if isinstance(_mh, dict) else {})
                        or {})
            except Exception:  # noqa: BLE001
                _hyb = {}
            _eng_sum = {
                "hybrid_mode": str(_hyb.get("mode") or ""),
                "hybrid_first_arm": str(_hyb.get("first_arm") or ""),
                "hybrid_arms": [str(x.get("arm")) for x in
                                (_hyb.get("arms") or [])][:4],
                "hybrid_elapsed_ms": int((_top_meta or {}).get(
                    "hybrid_elapsed_ms") or (_mh.get("hybrid_elapsed_ms")
                    if isinstance(_mh, dict) else 0) or 0),
                "planner_arm": str((_top_meta or {}).get("planner_arm")
                                   or (_mh.get("planner_arm")
                                       if isinstance(_mh, dict) else "") or ""),
                "planner_tokens": int((((_top_meta or {}).get(
                    "planner_usage") or {}).get("total_tokens"))
                    or (((_mh or {}).get("planner_usage") or {}).get(
                        "total_tokens") if isinstance(_mh, dict) else 0) or 0),
                "memory_hits": int(_mh.get("memory_hits") or 0),
                "memory_hit_titles": list(_mh.get("memory_hit_titles") or [])[:3],
                "retry_hints": _retry_hints[:4],
                "retry_hints_n": len(_retry_hints),
                "backend": (result or {}).get("backend") or _rr.get("backend"),
                "stop_reason": _rr.get("stop_reason"),
                "n_layers": len(_raw_layers) if hasattr(_raw_layers, "__len__") else 0,
                "layer_chain": _chain,
                "evidence_types": _ev_types,
            }
            _eng_sum = {k: v for k, v in _eng_sum.items() if v}
        except Exception:  # noqa: BLE001
            pass
        self.memory.record(goal, action,
                           "done" if finished.get("status") == "done" else "failed",
                           lesson=lesson, evidence=verified.get("evidence"),
                           cost=float(result.get("elapsed_s") or 0),
                           dnt=_dnt_sum, engine=_eng_sum)
        report = {"state": "tick",
                  "goal": {"id": goal.get("id"), "title": goal.get("title"),
                           "status": finished.get("status")},
                  "action": action.get("type"), "verified": verified,
                  "budget": budget,
                  "result_ok": bool(result.get("ok")),
                  "stats": self.store.stats(),
                  "sensors_summary": {
                      "anomalies": len(sensors.get("anomalies") or [])}}
        self._write_status(report)
        if self.emit:
            try:
                self.emit(report)
            except Exception:
                pass
        return report

    def run(self, steps: int = 1, interval: float = None) -> list:
        steps = max(1, int(steps or 1))
        out = []
        for i in range(steps):
            if self.stopped():
                break
            out.append(self.tick())
            if i < steps - 1:
                time.sleep(max(0.0, float(interval if interval is not None
                                          else self.interval)))
        return out

    def status(self) -> dict:
        try:
            if self.status_file.is_file():
                return json.loads(self.status_file.read_text(encoding="utf-8"))
        except Exception:
            pass
        return {"schema": "meta_dgtf.autonomy.status.v1",
                "state": "new", "stats": self.store.stats()}


def run_once(root=".", tests: str = "", runner=None, **kw) -> dict:
    return AutonomyLoop(root, tests=tests, runner=runner, **kw).tick()
