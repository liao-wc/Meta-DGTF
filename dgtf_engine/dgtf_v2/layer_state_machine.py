# -*- coding: utf-8 -*-
"""实时层状态机 v0：与引擎调度层融合的 shadow/可开调度器。

原则：
- 0/1/both/all 不是固定序列；每个 entry 运行前按当前状态决定 run/skip；
- v0 默认 shadow（只记录，不改变执行）；DGTF_LAYER_SCHEDULER=on 才实际 skip；
- 状态来自已跑层的结果，不预判全部。
"""
from __future__ import annotations

import json
import os
from pathlib import Path as _Path

try:
    from .traversal_goal import goal_status as _goal_status
    from .traversal_goal import POLICIES as _POLICIES
except Exception:  # noqa: BLE001
    _goal_status = lambda *a, **k: {}
    _POLICIES = {}
try:
    from .traversal_plan import PASSES as _PASSES
except Exception:  # noqa: BLE001
    _PASSES = {}

try:
    from .state_jumps import ALLOWED_LAYERS as _JL, ALLOWED_POLICIES as _JP
    from .state_jumps import valid_layer as _valid_layer
    from .state_jumps import valid_policy as _valid_policy
except Exception:  # noqa: BLE001
    _JL = ("0", "1", "both", "all")
    _JP = ("descend", "ascend", "dialectic")
    _valid_layer = lambda x: str(x)
    _valid_policy = lambda x: str(x)

try:
    from .tension import band_for as _band_for
    from .tension import compute_tension as _compute_tension
except Exception:  # noqa: BLE001
    _band_for = None
    _compute_tension = None


def _d(x) -> dict:
    return x if isinstance(x, dict) else {}


def _l(x) -> list:
    return x if isinstance(x, list) else []


def _view_dict(x) -> dict:
    if isinstance(x, dict):
        return x
    fn = getattr(x, "to_dict", None)
    if callable(fn):
        try:
            return fn() or {}
        except Exception:  # noqa: BLE001
            return {}
    return {}


def default_guard_path() -> _Path:
    return _Path.cwd() / "dgtf_memory" / "layer_scheduler_guard.json"


def load_guard(path=None) -> dict:
    p = _Path(path) if path else default_guard_path()
    try:
        d = json.loads(p.read_text(encoding="utf-8", errors="replace"))
        return d if isinstance(d, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def infer_qtype(question: str) -> str:
    q = str(question or "")
    if any(k in q for k in ("是否必须", "二选一", "冲突", "矛盾", "张力", "对立")):
        return "conflict"
    if any(k in q for k in ("综合", "整合", "最终决策", "部署决策", "残余风险", "未解决")):
        return "decision"
    if any(k in q for k in ("是多少", "多少", "哪一年", "是谁", "等于几", "正常范围")):
        return "fact"
    if any(k in q for k in ("未知", "证据不足", "不确定", "留白", "边界")):
        return "boundary"
    return "open"


class LayerScheduler:
    def __init__(self, question: str = "", route=None, enforce: bool = False,
                 entry_policy: str = "ascend", qtype: str = "",
                 guard: dict | None = None, guard_path=None,
                 allow_relaxed: bool = False, max_added: int = 2,
                 policy_source: str = "explicit", auto_jump: bool = False,
                 dialectic_entry: str = "descend",
                 tension_v1: bool = False):
        self.question = str(question or "")
        self.route = [str(x) for x in (route or [])]
        self.entry_policy = str(entry_policy or "ascend")
        self.dialectic_entry = str(dialectic_entry or "descend")
        if self.dialectic_entry not in ("descend", "ascend"):
            self.dialectic_entry = "descend"
        self.policy_source = str(policy_source or "explicit")
        self.qtype = str(qtype or infer_qtype(question))
        self.entry_route = self._entry_route(self.entry_policy)
        self.traversed = []
        self.current_policy = self.entry_policy
        self.policy_path = [self.entry_policy]
        if self.entry_policy == "dialectic":
            # 新定义：入口可为 descend 或 ascend；固定先执行入口 policy 再另一条
            self.current_policy = self.dialectic_entry
            self.policy_path = ["dialectic", self.dialectic_entry]
        self.goal = _goal_status(self.entry_policy, self.traversed,
                                  self.dialectic_entry)
        self.enforce = bool(enforce)
        self.auto_jump_enabled = bool(auto_jump)
        # 默认开启：任意层完成后按状态回跳；可用 DGTF_LAYER_REENTRY=0 关闭。
        self.auto_reentry_enabled = str(
            os.environ.get("DGTF_LAYER_REENTRY", "1")).strip().lower() not in (
                "0", "off", "false", "no")
        self.guard_path = _Path(guard_path) if guard_path else default_guard_path()
        self.guard = dict(guard if guard is not None else load_guard(self.guard_path))
        self.allow_relaxed = bool(allow_relaxed)
        self.max_added = max(0, int(max_added))
        self.added_layers = []
        self.pending_jumps = []
        self.pending_policy_jumps = []
        self.pending_entry_jumps = []
        self.forced_layers = set()
        self.jump_count = 0
        self.max_jumps = max(0, int(max_added or 0) * 4)
        # 状态驱动自动 policy 跳转的上限：避免 policy 子帧来回振荡。
        self.auto_policy_left = 2
        # ★ 目标导向跳转：上圈是否有新产物 / 剩余重复次数
        self.last_yield = 0
        self.last_layer = ""
        self.goal_repeat_left = 2
        # ★ 完成 all 后允许一次状态回跳（0/1/both），不只沿途前进。
        self.reentry_left = 1
        self.trace = []
        # ★ 张力强度记录（默认关；只记录，不改变既有动作）
        self.tension_v1 = bool(tension_v1)
        # ★ JumpStack 正式接入主状态机：跳层/跳 policy 都压调用栈，子帧完成回父帧。
        try:
            from .jump_stack import JumpStack as _JS
            self.jump_stack = _JS(self.entry_policy, self.entry_route,
                                  self.dialectic_entry, max_depth=8)
        except Exception:  # noqa: BLE001
            self.jump_stack = None
        self.review = {}
        self.execution = {}
        self.state = {
            "unknown_n": 0, "candidates0": 0, "amps0": 0,
            "answers1": 0, "citations1": 0,
            "threads_both": 0, "adjudications": 0,
            "actions_all": 0, "residual_all": 0,
            "tension_seen": False, "decision_goal": self._decision_goal(),
            "fact_goal": self._fact_goal(),
            "tension_score": 0.0, "tension_band": "low",
        }

    def _entry_route(self, policy: str) -> list:
        """入口前缀必须保真：ascend 0→1，descend 1→0，dialectic 1→0→1。"""
        _pd = _POLICIES.get(str(policy)) or {}
        if str(policy) == "dialectic":
            prefix = [str(x) for x in
                      ((_pd.get("start_layers_by_entry") or {})
                       .get(self.dialectic_entry) or [])]
        else:
            prefix = [str(x) for x in (_pd.get("start_layers") or [])]
        passes = _PASSES.get(policy) or []
        out = list(prefix)
        for p in passes:
            e = str(p.get("layer") or "")
            if e and e not in out:
                out.append(e)
        return out or ["0", "1", "both", "all"]

    def _decision_goal(self) -> bool:
        q = self.question
        return self.qtype in ("decision",) or any(
            k in q for k in ("综合", "整合", "最终决策", "部署决策",
                             "残余风险", "未解决"))

    def _fact_goal(self) -> bool:
        q = self.question
        return any(k in q for k in ("是多少", "多少", "哪一年", "是谁",
                                    "等于几", "正常范围", "什么标准"))

    def _tension_hint(self) -> bool:
        q = self.question
        return any(k in q for k in ("冲突", "矛盾", "张力", "对立", "二选一", "是否必须"))

    def _skip_reason(self, entry: str) -> str:
        # 终点层不可跳过：否则 policy 终点永远无法兑现
        _end = str((self.goal or {}).get("end") or "")
        if entry and entry == _end:
            return ""
        if _end == "all" and entry in ("both", "all"):
            return ""
        if self.allow_relaxed and self.qtype == "fact" \
                and not self.state["tension_seen"] \
                and int(self.state.get("answers1") or 0) > 0:
            return "relaxed 实验：fact 已有 1 层候选且无张力，试探跳过"
        if entry == "both" and not self.state["tension_seen"] \
                and not self._tension_hint() and not self.state["decision_goal"]:
            return "无张力信号（0/1 无 threads/amps，题面无冲突）"
        if entry == "all" and not self.state["decision_goal"] \
                and not self.state["tension_seen"]:
            return "无整合/决策目标且无已观测张力，状态机按策略跳过 all"
        return ""

    def before_layer(self, entry: str, results: dict | None = None) -> dict:
        self._update_from_results(results or {})
        if entry in self.forced_layers:
            self.forced_layers.discard(entry)
            why = "显式跳转强制：任意跳转目标不因启发式 skip 被拦"
            action = "run"
        else:
            _key = "%s:%s" % (self.qtype, entry)
            _guarded = _key in self.guard
            if _guarded:
                why = "guard：上次跳过 %s 时丢了信号（%s）" % (entry, self.guard.get(_key))
            else:
                why = self._skip_reason(entry)
            action = "run" if _guarded else ("skip" if why else "run")
        rec = {"layer": entry, "action": action, "why": why,
               "entry_policy": self.entry_policy,
               "enforced": self.enforce, "shadow": not self.enforce}
        self.trace.append(rec)
        return rec

    def after_layer(self, entry: str, view):
        v = _view_dict(view)
        if entry == "0":
            self.state["candidates0"] = len(_l(v.get("candidates")))
            self.state["amps0"] = len(_l(v.get("amps")))
            self.state["unknown_n"] = len(_l(v.get("suspensions"))) + 0
        elif entry == "1":
            self.state["answers1"] = len(_l(v.get("candidates")))
            self.state["citations1"] = len(_l(v.get("provenance")))
        elif entry == "both":
            self.state["threads_both"] = len(_l(v.get("threads")))
            self.state["adjudications"] = len(_l(v.get("adjudications")))
        elif entry == "all":
            self.state["actions_all"] = len(_l(v.get("actions")))
            self.state["residual_all"] = len(_l(v.get("residual_risks")))
        self.last_layer = entry
        self.last_yield = (len(_l(v.get("amps"))) + len(_l(v.get("threads")))
                           + len(_l(v.get("candidates"))) + len(_l(v.get("actions"))))
        if entry not in self.traversed:
            self.traversed.append(entry)
        self.goal = _goal_status(self.entry_policy, self.traversed,
                                 self.dialectic_entry)
        try:
            self.goal["start_completed"] = self.start_complete()
        except Exception:  # noqa: BLE001
            pass
        if self.state["threads_both"] > 0 or self.state["amps0"] > 0:
            self.state["tension_seen"] = True
        if self.tension_v1 and _compute_tension is not None:
            try:
                _t = _compute_tension(self.state, v)
                _prev = str(self.state.get("tension_band") or "low")
                _band = _band_for(_t["score"], _prev)
                self.state["tension_score"] = float(_t["score"])
                self.state["tension_band"] = _band
                self.trace.append({
                    "layer": entry, "action": "tension",
                    "score": float(_t["score"]), "band": _band,
                    "inputs": _t.get("inputs") or {},
                    "missing": list(_t.get("missing") or []),
                    "entry_policy": self.entry_policy,
                    "enforced": self.enforce, "shadow": not self.enforce})
            except Exception as _exc:  # noqa: BLE001
                self.trace.append({"layer": entry, "action": "tension_error",
                                   "why": str(_exc),
                                   "entry_policy": self.entry_policy,
                                   "enforced": self.enforce,
                                   "shadow": not self.enforce})
        added = []
        # 按状态“增加”缺失层：不是只跳过
        if entry == "1" and "both" not in self.route \
                and (self.state["tension_seen"] or self._tension_hint()
                     or self.state["decision_goal"]):
            added.append("both")
        if entry in ("both",) and "all" not in self.route \
                and (self.state["decision_goal"] or self.state["actions_all"] > 0
                     or self.state["threads_both"] > 0):
            added.append("all")
        _newly = []
        for _a in added:
            if len(self.added_layers) >= self.max_added:
                self.trace.append({"layer": _a, "action": "add_blocked",
                                   "why": "达到 max_added 上限",
                                   "entry_policy": self.entry_policy,
                                   "enforced": self.enforce,
                                   "shadow": not self.enforce})
                continue
            if _a not in self.route:
                self.route.append(_a)
            self.trace.append({"layer": _a, "action": "add",
                               "why": "状态要求增加缺失层",
                               "entry_policy": self.entry_policy,
                               "enforced": self.enforce,
                               "shadow": not self.enforce})
            self.added_layers.append(_a)
            _newly.append(_a)
        try:
            self.auto_jump(entry)
        except Exception:  # noqa: BLE001
            pass
        try:
            self.auto_layer_reentry(entry)
        except Exception:  # noqa: BLE001
            pass
        return _newly

    def auto_layer_reentry(self, entry: str) -> str:
        """任意层完成后按状态回跳；不只 all，目标是补当前缺失的层。"""
        if (not self.auto_jump_enabled or not self.auto_reentry_enabled
                or self.reentry_left <= 0):
            return ""
        target = ""
        why = ""
        if int(self.state.get("unknown_n") or 0) > 0 and str(entry) != "0":
            target = "0"
            why = entry + " 后仍有未判定/悬置 %d 条，回跳 0" % int(self.state["unknown_n"])
        elif int(self.state.get("answers1") or 0) == 0 and str(entry) != "1":
            target = "1"
            why = entry + " 后研究层无答案候选，回跳 1"
        elif (int(self.state.get("threads_both") or 0) == 0
              and str(entry) != "both"
              and (self.state.get("tension_seen") or self.state.get("decision_goal"))):
            target = "both"
            why = entry + " 后对撞线为空，回跳 both 补张力"
        elif (int(self.state.get("actions_all") or 0) == 0
              and str(entry) != "all" and self.state.get("decision_goal")):
            target = "all"
            why = entry + " 后缺整合动作，回跳 all"
        if not target:
            return ""
        if self.jump_count >= self.max_jumps:
            self.trace.append({"layer": target, "action": "reentry_blocked",
                               "why": "max_jumps 上限", "entry_policy": self.entry_policy,
                               "enforced": self.enforce, "shadow": not self.enforce})
            return ""
        self.reentry_left -= 1
        res = self.request_jump(target, why)
        if not res.get("blocked"):
            self.trace.append({"layer": target, "action": "auto_reentry",
                               "why": why, "entry_policy": self.entry_policy,
                               "enforced": self.enforce, "shadow": not self.enforce})
            return target
        return ""

    def request_jump(self, target: str, why: str = "") -> dict:
        """状态机请求下一层任意跳转；不假设顺序、允许回跳。"""
        t = _valid_layer(target)
        if self.jump_count >= self.max_jumps:
            self.trace.append({"layer": t, "action": "jump_blocked",
                               "why": "达到 max_jumps 上限",
                               "entry_policy": self.entry_policy,
                               "enforced": self.enforce,
                               "shadow": not self.enforce})
            return {"target": "", "blocked": True}
        self.jump_count += 1
        rec = {"layer": t, "action": "jump_request", "why": why or "状态机任意跳层",
               "entry_policy": self.entry_policy,
               "enforced": self.enforce, "shadow": not self.enforce}
        self.trace.append(rec)
        self.pending_jumps.append({"target": t, "why": rec["why"]})
        try:
            if self.jump_stack is not None:
                self.jump_stack.jump_layer(t, rec["why"])
        except Exception:  # noqa: BLE001
            pass
        self.forced_layers.add(t)
        return {"target": t, "blocked": False}

    def start_complete(self) -> bool:
        prefix = list((self.goal or {}).get("start_layers") or [])
        if not prefix:
            return True
        seq = [str(x.get("layer")) for x in self.trace
               if isinstance(x, dict) and x.get("action") == "executed"]
        pos = 0
        for p in prefix:
            try:
                pos = seq.index(p, pos) + 1
            except ValueError:
                return False
        return True

    def take_jump(self) -> dict:
        return self.pending_jumps.pop(0) if self.pending_jumps else {}

    def settle_jump_stack(self, completed_layers=None) -> int:
        """落盘前回收已完成层帧，避免 final 栈残留已完成子帧。"""
        n = 0
        try:
            # 根帧已完成 ⇒ 未执行的子帧（pending jump）全部作废，只留根帧。
            if self.jump_stack is not None and self.jump_stack.root_done():
                n += max(0, self.jump_stack.depth() - 1)
                self.jump_stack.stack = [self.jump_stack.root]
                return n
            for layer in (completed_layers or []):
                while any(f.get("kind") == "layer" and f.get("layer") == str(layer)
                          for f in list(self.jump_stack.stack)):
                    self.jump_stack.on_executed(str(layer))
                    n += 1
        except Exception:  # noqa: BLE001
            pass
        return n

    def restore_jump_stack(self, data: dict, completed_layers=None) -> bool:
        """从 ckpt 恢复父子帧栈；已完成层对应帧立即回收。"""
        try:
            if self.jump_stack is not None and data:
                self.jump_stack.load_stack(data)
                for layer in (completed_layers or []):
                    if any(f.get("kind") == "layer" and f.get("layer") == str(layer)
                           for f in list(self.jump_stack.stack)):
                        self.jump_stack.on_executed(str(layer))
                return True
        except Exception:  # noqa: BLE001
            pass
        return False

    def auto_request(self, entry: str) -> dict:
        """状态驱动任意下一层：不按 0→1→both→all 顺序，按当前信号选。

        只在显式开启 DGTF_JUMP_AUTO=on 时由引擎调用；
        不是固定序列，允许 1→0 回跳、0→both 跨层、all→0 回看。
        """
        if not self.auto_jump_enabled:
            return {}
        executed = [str(r.get("layer")) for r in self.trace
                    if isinstance(r, dict) and r.get("action") == "executed"]
        executed_set = set(executed)
        if not self.start_complete():
            # ★ 按“序列位置”找缺失前缀，不能用 set：
            #   例如 dialectic descend 前缀 1,0,1，已执行 0,1,1 时 set 认为
            #   0/1 都在，但顺序不成立，会误判“无需补”，路线死在中途。
            _miss = self.next_start_layer()
            if _miss:
                return self.request_jump(
                    _miss, "强制入口前缀：%s 未完，先补 %s" % (self.entry_policy, _miss))
            return {}
        end = str((self.goal or {}).get("end") or "")
        # ★ [dgtf_oracle jumps] opt-in：中间状态跳转也由 oracle 决定。
        try:
            _orj = str(__import__("os").environ.get(
                "DGTF_ORACLE_JUMPS", "off")).strip().lower() in (
                    "1", "on", "true", "yes")
        except Exception:  # noqa: BLE001
            _orj = False
        if _orj:
            try:
                from dgtf_v2.dgtf_oracle import DGTFOracle
                _op = {"question": str(getattr(self, "question", "") or ""),
                       "pools": getattr(self, "pools", {}) or {},
                       "layer_scheduler": {"goal": self.goal or {},
                                           "state": self.state,
                                           "trace": self.trace}}
                _oj = DGTFOracle().choose_jump(_op)
                _ol = str(_oj.get("layer") or "")
                _opol = str(_oj.get("policy") or "")
                _cur = str((self.goal or {}).get("current_layer") or "")
                # ★ 任意四层+路径：允许回跳/重访，不再只限未访问层。
                if _ol and _ol != _cur:
                    _why = str(_oj.get("why") or "dgtf_oracle 任意跳转")
                    if _opol and _opol != str(getattr(self, "entry_policy", "") or ""):
                        try:
                            self.queue_policy(_opol, _why + "；policy=" + _opol)
                        except Exception:  # noqa: BLE001
                            pass
                    return self.request_jump(_ol, _why)
            except Exception:  # noqa: BLE001
                pass
        # ★ [goal-directed] opt-in：有新增先重复（重复收益）；无新增再探索。
        #   与 coverage 探索不同：不为覆盖而覆盖，只为终局推进。
        try:
            _goaljump = str(__import__("os").environ.get(
                "DGTF_STATE_JUMP_GOAL", "off")).strip().lower() in (
                    "1", "on", "true", "yes")
        except Exception:  # noqa: BLE001
            _goaljump = False
        if _goaljump:
            if (self.last_yield > 0 and self.last_layer == entry
                    and entry != end and self.goal_repeat_left > 0):
                self.goal_repeat_left -= 1
                return self.request_jump(
                    entry, "目标导向：上圈有新增，重复本层（剩 %d）" % self.goal_repeat_left)
            self.goal_repeat_left = 2
            try:
                from dgtf_v2.state_jump_policy import choose_layer as _clg
                _gst = {"unknown": self.state.get("unknown_n", 0),
                        "answers": self.state.get("answers1", 0),
                        "tension": self.state.get("threads_both", 0),
                        "residual": self.state.get("residual_all", 0)}
                _gp = _clg(_gst, executed)["layer"]
                if _gp not in executed_set:
                    return self.request_jump(
                        _gp, "目标导向：无新增，探索未覆盖层 %s" % _gp)
            except Exception:  # noqa: BLE001
                pass
        # ★ [state explore] opt-in：强未访问探索，保证四层覆盖；
        #   不开时完全保持既有 auto_request 行为。
        try:
            _explore = str(__import__("os").environ.get(
                "DGTF_STATE_JUMP_EXPLORE", "off")).strip().lower() in (
                    "1", "on", "true", "yes")
        except Exception:  # noqa: BLE001
            _explore = False
        if _explore:
            try:
                from dgtf_v2.state_jump_policy import choose_layer as _cl
                _pst = {"unknown": self.state.get("unknown_n", 0),
                        "answers": self.state.get("answers1", 0),
                        "tension": self.state.get("threads_both", 0),
                        "residual": self.state.get("residual_all", 0)}
                _pick = _cl(_pst, executed)["layer"]
                if _pick not in executed_set:
                    return self.request_jump(
                        _pick, "状态探索：未访问层 %s（信号推断）" % _pick)
            except Exception:  # noqa: BLE001
                pass
        cand = []
        # 0：未判定/悬置信号；已跑过 all/both 仍可回跳 0
        if int(self.state.get("unknown_n") or 0) > 0 and (
                "0" not in executed_set or entry in ("both", "all")):
            cand.append(("0", 4 + int(self.state.get("unknown_n") or 0)))
        # 1：还没有答案；可跨过 both 先补 1
        if int(self.state.get("answers1") or 0) == 0 and "1" not in executed_set:
            cand.append(("1", 3))
        # both：张力信号；可跳过 1 直接进 both
        if self.state.get("tension_seen") and "both" not in executed_set:
            cand.append(("both", 5))
        # all：已有张力线/裁决/决策目标；可跳过中间层
        if int(self.state.get("threads_both") or 0) > 0 and "all" not in executed_set:
            cand.append(("all", 6 + int(self.state.get("threads_both") or 0)))
        if self.state.get("decision_goal") and "all" not in executed_set:
            cand.append(("all", 6))
        # 终点兜底：所有信号层都跑过仍没收束，直接跳终点
        if not cand and end and end not in executed_set:
            cand.append((end, 1))
        if not cand:
            return {}
        target, _score = max(cand, key=lambda x: x[1])
        return self.request_jump(target, "状态任意跳：%s 信号选中 %s" % (entry, target))

    def request_policy(self, target: str, why: str = "") -> dict:
        """任意 policy 跳转；终点仍按入口 policy 兑现。"""
        t = _valid_policy(target)
        _why = why or "状态机任意跳 policy"
        self.pending_policy_jumps.append({"target": t, "why": _why})
        return self.jump_policy(t, _why)

    def queue_policy(self, target: str, why: str = "") -> dict:
        """只排队 policy 跳转，不立即改 current；由引擎取用时再落。"""
        t = _valid_policy(target)
        rec = {"target": t, "why": why or "policy plan", "queued": True}
        self.pending_policy_jumps.append(rec)
        self.trace.append({"layer": None, "action": "policy_queued",
                           "to": t, "why": rec["why"],
                           "entry_policy": self.entry_policy,
                           "enforced": self.enforce,
                           "shadow": not self.enforce})
        return rec

    def take_policy_jump(self) -> dict:
        return (self.pending_policy_jumps.pop(0)
                if self.pending_policy_jumps else {})

    def queue_entry_variant(self, target: str, why: str = "") -> dict:
        if self.entry_policy != "dialectic":
            return {"target": "", "blocked": True,
                    "why": "只有 dialectic 支持入口变体"}
        t = str(target or "").strip()
        if t not in ("descend", "ascend"):
            return {"target": "", "blocked": True, "why": "非法入口变体"}
        rec = {"target": t, "why": why or "entry plan", "queued": True}
        self.pending_entry_jumps.append(rec)
        self.trace.append({"layer": None, "action": "entry_queued",
                           "to": t, "why": rec["why"],
                           "entry_policy": self.entry_policy,
                           "enforced": self.enforce,
                           "shadow": not self.enforce})
        return rec

    def apply_entry_variant(self, target: str, why: str = "") -> dict:
        if self.entry_policy != "dialectic":
            return {"target": "", "blocked": True,
                    "why": "只有 dialectic 支持入口变体"}
        t = str(target or "").strip()
        if t not in ("descend", "ascend"):
            return {"target": "", "blocked": True, "why": "非法入口变体"}
        _from = self.dialectic_entry
        self.dialectic_entry = t
        self.entry_route = self._entry_route(self.entry_policy)
        self.goal = _goal_status(self.entry_policy, self.traversed,
                                  self.dialectic_entry)
        self.trace.append({"layer": None, "action": "jump_entry_variant",
                           "from": _from, "to": t,
                           "why": why or "状态机任意跳 dialectic 入口",
                           "entry_policy": self.entry_policy,
                           "enforced": self.enforce,
                           "shadow": not self.enforce})
        return {"from": _from, "to": t, "blocked": False}

    def request_entry_variant(self, target: str, why: str = "") -> dict:
        """dialectic 入口变体之间任意跳转：descend ⇄ ascend。"""
        rec = self.queue_entry_variant(target, why)
        if rec.get("blocked"):
            return rec
        out = self.apply_entry_variant(rec["target"], why)
        rec["applied"] = True
        return out

    def take_entry_jump(self) -> dict:
        return (self.pending_entry_jumps.pop(0)
                if self.pending_entry_jumps else {})

    def next_start_layer(self) -> str:
        """返回入口前缀中“按顺序”第一个还没兑现的层。

        必须按 trace 的 executed 序列扫描，不能看 set：前缀 1,0,1 遇到
        0,1,1 时 set 会误判已完成，实际顺序未兑现，需要重跑 0。
        """
        prefix = [str(x) for x in ((self.goal or {}).get("start_layers") or [])]
        seq = [str(x.get("layer")) for x in self.trace
               if isinstance(x, dict) and x.get("action") == "executed"]
        pos = 0
        for x in prefix:
            try:
                pos = seq.index(x, pos) + 1
            except ValueError:
                return x
        return ""

    def policy_start(self, policy: str) -> str:
        """policy 跳转后的第一个落点；不是完整路线。"""
        return {"ascend": "0", "descend": "1", "dialectic": "0"}.get(
            str(policy or ""), "")

    def mark_forced(self, target: str) -> None:
        """外部跳转计划：该层即使被启发式判定 skip 也必须真实执行。"""
        self.forced_layers.add(_valid_layer(target))

    def _update_from_results(self, results: dict) -> None:
        v0 = _view_dict(results.get("0")); v1 = _view_dict(results.get("1"))
        vb = _view_dict(results.get("both"))
        self.state["candidates0"] = len(_l(v0.get("candidates")))
        self.state["amps0"] = len(_l(v0.get("amps")))
        self.state["threads_both"] = len(_l(vb.get("threads")))
        self.state["tension_seen"] = bool(
            self.state["amps0"] or self.state["threads_both"]
            or self._tension_hint())

    def _view_signals(self, v: dict) -> list:
        sig = []
        for k in ("threads", "duel_suspensions", "adjudications", "actions",
                  "residual_risks", "not_do", "candidates", "amps"):
            if _l(v.get(k)):
                sig.append("%s=%d" % (k, len(_l(v.get(k)))))
        if str(v.get("decision") or "").strip():
            sig.append("decision")
        return sig

    def mark_executed(self, entry: str, rounds: int = 0) -> None:
        """真实执行完一层后落一条 executed；与 before_layer 的 run 计划区分。"""
        try:
            if self.jump_stack is not None:
                self.jump_stack.on_executed(str(entry))
        except Exception:  # noqa: BLE001
            pass
        self.trace.append({"layer": str(entry), "action": "executed",
                           "rounds": int(rounds or 0),
                           "entry_policy": self.entry_policy,
                           "enforced": self.enforce,
                           "shadow": not self.enforce})
        try:
            self.goal["start_completed"] = self.start_complete()
        except Exception:  # noqa: BLE001
            pass

    def finalize(self, views: dict | None = None) -> dict:
        """shadow 后对账：若 planned skip 的层实际有信号，写入 guard，未来不再跳过。"""
        vs = views or {}
        learned = {}
        for rec in self.trace:
            if rec.get("action") != "skip":
                continue
            e = str(rec.get("layer") or "")
            sig = self._view_signals(_view_dict(vs.get(e)))
            if sig:
                key = "%s:%s" % (self.qtype, e)
                self.guard[key] = ",".join(sig)
                learned[e] = sig
        if learned:
            try:
                self.guard_path.parent.mkdir(parents=True, exist_ok=True)
                self.guard_path.write_text(json.dumps(self.guard, ensure_ascii=False, indent=1),
                                          encoding="utf-8")
            except Exception:  # noqa: BLE001
                pass
        return learned

    def jump_policy(self, target: str, why: str = "") -> dict:
        try:
            if self.jump_stack is not None:
                self.jump_stack.jump_policy(str(target), self.dialectic_entry, why)
        except Exception:  # noqa: BLE001
            pass
        """中间过程可跳 policy；终点仍按入口 policy 兑现。"""
        target = str(target or "").strip()
        self.trace.append({"layer": None, "action": "jump_policy",
                           "from": self.current_policy, "to": target,
                           "why": why or "状态机中途跳 policy",
                           "entry_policy": self.entry_policy,
                           "enforced": self.enforce,
                           "shadow": not self.enforce})
        if target:
            self.current_policy = target
            if not self.policy_path or self.policy_path[-1] != target:
                self.policy_path.append(target)
        return {"from": self.policy_path[-2] if len(self.policy_path) > 1 else self.entry_policy,
                "to": target, "path": list(self.policy_path)}

    def auto_jump(self, entry: str) -> str:
        """dialectic 中间自动在 ascend/descend 间跳；其他 policy 暂不自动跳。"""
        if self.entry_policy != "dialectic":
            return ""
        if not self.start_complete():
            return ""
        if (self.goal or {}).get("can_stop"):
            return ""
        if entry == "1" and self.current_policy == "ascend":
            self.jump_policy("descend", "dialectic：到达 1 后转 descend 回看")
            return "descend"
        if entry == "0" and self.current_policy == "descend":
            self.jump_policy("ascend", "dialectic：到达 0 后转 ascend 重建")
            return "ascend"
        return ""

    def auto_policy_request(self, entry: str) -> dict:
        """按运行状态选下一个 policy；只排队，不改入口/终点/前缀。

        条件只在 start_complete 后成立；最多 auto_policy_left 次，避免振荡。
        """
        try:
            _ap_off = str(__import__("os").environ.get(
                "DGTF_AUTO_POLICY", "on")).strip().lower() in (
                    "0", "off", "false", "no")
        except Exception:  # noqa: BLE001
            _ap_off = False
        if _ap_off:
            return {}
        if not self.auto_jump_enabled or self.auto_policy_left <= 0:
            return {}
        if not self.start_complete():
            return {}
        if (self.goal or {}).get("can_stop"):
            return {}
        target = ""
        why = ""
        if int(self.state.get("unknown_n") or 0) > 0 and self.current_policy != "descend":
            target = "descend"
            why = "状态选 policy：未判定/悬置 %d 条 → descend" % int(self.state["unknown_n"])
        elif int(self.state.get("answers1") or 0) > 0 and self.current_policy != "ascend":
            target = "ascend"
            why = "状态选 policy：已有答案候选 %d 条 → ascend" % int(self.state["answers1"])
        elif bool(self.state.get("tension_seen")) and self.current_policy != "dialectic":
            target = "dialectic"
            why = "状态选 policy：出现张力线 → dialectic"
        if not target:
            return {}
        if _valid_policy(target) != target:
            return {}
        self.auto_policy_left -= 1
        self.trace.append({"layer": None, "action": "policy_auto_request",
                           "from": self.current_policy, "to": target,
                           "why": why, "entry_policy": self.entry_policy,
                           "enforced": self.enforce, "shadow": not self.enforce})
        return self.queue_policy(target, why)

    def attach_execution(self, execution: dict | None = None) -> dict:
        """Attach a shared V2 ExecutionState to this state machine."""
        self.execution = dict(execution or {})
        return dict(self.execution)

    def ingest_agent_execution(self, execution: dict | None = None,
                               max_phases: int = 50) -> int:
        """Write Super-Agent phase results into the main-chain state machine."""
        ex = dict(execution or getattr(self, "execution", {}) or {})
        phases = (((ex.get("agent") or {}).get("phases")) or [])[:max(0, int(max_phases))]
        n = 0
        for p in phases:
            row = {"action": "agent_phase", "layer": str(p.get("phase") or ""),
                   "status": str(p.get("status") or ""), "agent": True,
                   "ts": p.get("ts")}
            self.trace.append(row)
            n += 1
        self.review = dict((ex.get("agent") or {}).get("review") or self.review or {})
        return n

    def record_to_execution(self, execution: dict | None = None) -> dict:
        """Write main-chain layers/review back into the shared ExecutionState."""
        ex = dict(execution or getattr(self, "execution", {}) or {})
        if not ex:
            return {}
        try:
            from .execution_state import set_mainchain_layers, set_review
            layers = [str(x.get("layer")) for x in self.trace
                      if isinstance(x, dict) and x.get("status") == "done"
                      and x.get("layer")]
            set_mainchain_layers(ex, layers[-32:], {"goal": self.goal})
            if self.review:
                set_review(ex, self.review, plane="mainchain")
        except Exception:
            pass
        self.execution = ex
        return dict(ex.get("mainchain") or {})

    def note_review(self, review: dict | None = None) -> dict:
        """Attach the V2 final review result to the layer state machine."""
        self.review = dict(review or {})
        if getattr(self, "execution", None):
            try:
                from .execution_state import set_review
                set_review(self.execution, self.review, plane="both")
            except Exception:
                pass
        return dict(self.review)

    def should_stop(self) -> bool:
        return bool((self.goal or {}).get("can_stop"))

    def snapshot(self) -> dict:
        return {"schema": "dgtf.layer_scheduler.v0",
                "goal": dict(self.goal or {}),
                "policy_source": self.policy_source,
                "current_policy": self.current_policy,
                "policy_path": list(self.policy_path), "entry_policy": self.entry_policy,
                "dialectic_entry": self.dialectic_entry,
                "qtype": self.qtype, "allow_relaxed": self.allow_relaxed,
                "entry_route": list(self.entry_route), "route": list(self.route),
                "enforce": self.enforce, "shadow": not self.enforce,
                "state": dict(self.state), "guard": dict(self.guard),
                "review": dict(self.review or {}),
                "added": list(self.added_layers),
                "max_added": self.max_added,
                "jump_count": int(self.jump_count),
                "pending_jumps": list(self.pending_jumps),
                "pending_policy_jumps": list(self.pending_policy_jumps),
                "pending_entry_jumps": list(self.pending_entry_jumps),
                "executed_layers": [str(x.get("layer")) for x in self.trace
                                    if isinstance(x, dict)
                                    and x.get("action") == "executed"],
                "trace": list(self.trace),
                "jump_stack": ({"depth": self.jump_stack.depth(),
                                 "root_done": self.jump_stack.root_done(),
                                 "current": {k: (self.jump_stack.current() or {}).get(k)
                                             for k in ("id", "kind", "layer", "policy")},
                                 "frames": [{"id": f.get("id"), "kind": f.get("kind"),
                                             "layer": f.get("layer"), "policy": f.get("policy"),
                                             "endpoint": f.get("endpoint"),
                                             "entry_variant": f.get("entry_variant"),
                                             "order": list(f.get("order") or []),
                                             "index": f.get("index"),
                                             "executed": list(f.get("executed") or []),
                                             "done": f.get("done")}
                                            for f in self.jump_stack.stack],
                                 "trace": list(self.jump_stack.trace[-20:])}
                                if self.jump_stack is not None else None),
                "note": "三公式是默认入口路线；状态机只在运行中动态选层；skip guard 自学习"}
