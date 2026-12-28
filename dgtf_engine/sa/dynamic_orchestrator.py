# -*- coding: utf-8 -*-
"""Runtime orchestration controller.

The 11-layer control plane stays fixed. Inside the engine layer, this
controller lets the model choose the execution shape at runtime:
- answer directly
- use a subset of native layers
- choose tool/backend capability order
- stop and synthesize

It is deliberately bounded by budgets and validated against the actual
capability inventory, with deterministic fallback if the model is unavailable.
"""
from __future__ import annotations

import json
import threading
import time

LAYERS = ("0", "1", "both", "all")
MODES = ("answer", "fast_tool", "native", "stop")

# 运行期计划缓存：同一进程内重复任务（状态轮询/固定只读查询）不再额外调用
# 规划模型；复杂/新任务仍由模型决定。短 TTL 防止统计漂移长期失效。
_PLAN_CACHE = {}
_PLAN_CACHE_LOCK = threading.Lock()
_PLAN_CACHE_TTL = 300.0
_PLAN_CACHE_MAX = 128


def _extract(text: str) -> dict:
    raw = str(text or "").strip()
    i, j = raw.find("{"), raw.rfind("}")
    if i < 0 or j <= i:
        return {}
    try:
        return json.loads(raw[i:j + 1])
    except Exception:
        return {}


def complexity_signals(task: str, cls: str = ""):
    """从任务文本粗提变更面：疑似文件路径 + 是否需要执行验证。

    只做词法判断，不读文件、不调模型；用于给 plan 附复杂度元数据。
    """
    toks = (str(task or "").replace("\\", "/")
            .replace(",", " ").replace("，", " ").split())
    exts = ("py", "js", "ps1", "md", "json", "html", "css", "cmd", "vbs",
            "yaml", "yml")
    paths = []
    for tk in toks:
        s = tk.strip("()[]{}<>\"'`：:；;、")
        if "." in s and s.rsplit(".", 1)[-1].lower() in exts:
            paths.append(s)
    return list(dict.fromkeys(paths)), (str(cls or "") == "action")


def task_class(task: str, cap: str = "") -> str:
    low = str(task or "").lower()
    if any(w in low for w in ("修改", "写入", "创建", "删除", "运行",
                              "执行", "测试", "部署", "git add", "git commit",
                              "write", "run ", "execute", "fix", "implement")):
        return "action"
    if any(w in low for w in ("深度研究", "全面研究", "调研", "论证",
                              "比较", "证据", "research", "analyze")):
        return "research"
    if any(w in low for w in ("读取", "查看", "阅读", "打开", "read ",
                              "list ", "显示")):
        return "read"
    if cap in ("answer", "chat"):
        return "answer"
    return "qa"


def _fallback(task: str, cap: str = "") -> dict:
    low = str(task or "").lower()
    if cap in ("answer", "chat"):
        return {"mode": "answer", "layers": [], "tools": [],
                "backends": [], "reason": "fallback:cap_answer"}
    if any(w in low for w in ("读取", "查看", "read ", "list ", "打开")):
        return {"mode": "fast_tool", "layers": ["1"],
                "tools": ["read_file", "list_files"],
                "backends": [], "reason": "fallback:read"}
    if cap == "research":
        return {"mode": "native", "layers": ["1", "both", "all"],
                "tools": [], "backends": [], "reason": "fallback:research"}
    return {"mode": "native", "layers": ["1", "all"], "tools": [],
            "backends": [], "reason": "fallback:tools"}


def _plan_cache_get(key: str):
    now = time.time()
    with _PLAN_CACHE_LOCK:
        hit = _PLAN_CACHE.get(key)
        if not hit:
            return None
        ts, plan = hit
        if now - ts > _PLAN_CACHE_TTL:
            _PLAN_CACHE.pop(key, None)
            return None
        return dict(plan)


def _plan_cache_put(key: str, plan: dict) -> None:
    with _PLAN_CACHE_LOCK:
        if len(_PLAN_CACHE) >= _PLAN_CACHE_MAX:
            oldest = min(_PLAN_CACHE.items(), key=lambda kv: kv[1][0])[0]
            _PLAN_CACHE.pop(oldest, None)
        _PLAN_CACHE[key] = (time.time(), dict(plan))


class DynamicOrchestrator:
    def __init__(self, llm=None, root=".", max_steps: int = 3):
        self.llm = llm
        self.root = str(root or ".")
        self.max_steps = max(1, int(max_steps or 3))

    def inventory(self) -> dict:
        try:
            from dgtf_engine.sa.native.tool_ops import LAYER_BACKENDS, LAYER_TOOLS
            tools = sorted({t for v in LAYER_TOOLS.values() for t in v})
            backends = sorted({b for v in LAYER_BACKENDS.values() for b in v})
        except Exception:
            tools, backends = [], []
        return {"layers": list(LAYERS), "tools": tools,
                "backends": backends}

    def score(self, plan: dict, task: str = "", ctx: dict = None) -> dict:
        """Estimate cost/latency/quality for a candidate plan; lower is better."""
        p = dict(plan or {})
        cls = str(p.get("task_class") or task_class(task))
        mode = str(p.get("mode") or "native")
        layers = len(p.get("layers") or [])
        base = {"answer": 1200, "fast_tool": 3000, "native": 12000}.get(
            mode, 12000)
        est = base + max(0, layers - 1) * 6000
        quality = {"answer": 1, "fast_tool": 1, "native": 2}.get(mode, 1)
        if cls == "action" and mode != "native":
            quality = 0
        if cls == "research" and mode != "native":
            quality = 0
        try:
            from .orchestration_stats import snapshot
            for r in snapshot(self.root)["modes"]:
                if (str(r.get("mode")) == mode
                        and int(r.get("fail") or 0) < 3):
                    est = float(r.get("avg_ms") or est) or est
                    break
        except Exception:
            pass
        return {"class": cls, "mode": mode, "layers": layers,
                "est_ms": round(est, 1), "quality": quality,
                "score": round(est / max(1, quality), 1)}

    def _simple_read(self, task: str) -> bool:
        low = str(task or "").lower()
        if not any(w in low for w in ("读取", "查看", "阅读", "打开",
                                      "read ", "list ", "显示")):
            return False
        return not any(w in low for w in (
            "修改", "写入", "创建", "删除", "运行", "执行", "测试",
            "部署", "深度研究", "全面研究", "分析"))

    def optimize(self, plan: dict, task: str, ctx: dict = None) -> dict:
        """Runtime optimality override: if a simple read was planned as
        native, use the fast tool path unless explicitly disabled or the
        online stats show fast_tool is unhealthy."""
        c = dict(ctx or {})
        p = dict(plan or {})
        if (p.get("mode") not in ("fast_tool", "answer")
                and c.get("fast_tool", True) is not False
                and self._simple_read(task)):
            try:
                from .orchestration_stats import snapshot
                rows = snapshot(self.root)["modes"]
                fast = [r for r in rows if r.get("mode") == "fast_tool"]
                if fast and int(fast[0].get("fail") or 0) > 2:
                    return p
                if fast and int(fast[0].get("ok") or 0) > 3 and float(
                        fast[0].get("avg_ms") or 0) > 15000:
                    return p
            except Exception:
                pass
            p = dict(p)
            p.update({"mode": "fast_tool", "layers": ["1"],
                      "tools": ["read_file", "list_files"],
                      "backends": [],
                      "source": str(p.get("source") or "model") + "+optimizer",
                      "reason": (str(p.get("reason") or "") +
                                 "；runtime_optimizer:simple_read")})
        cls = str(p.get("task_class") or task_class(task))
        p["task_class"] = cls
        if cls == "answer" and p.get("mode") not in ("answer", "fast_tool"):
            p = dict(p)
            p.update({"mode": "answer", "layers": [],
                      "source": str(p.get("source") or "model") + "+optimizer",
                      "reason": (str(p.get("reason") or "") +
                                 "；runtime_optimizer:task_class_answer")})
        elif cls == "action" and p.get("mode") in ("answer", "fast_tool"):
            p = dict(p)
            p.update({"mode": "native", "layers": ["1", "all"],
                      "tools": ["read_file", "write_file", "edit_file",
                                "run_shell", "run_python"],
                      "backends": [b for b in (p.get("backends") or []) if b],
                      "source": str(p.get("source") or "model") + "+optimizer",
                      "reason": (str(p.get("reason") or "") +
                                 "；runtime_optimizer:task_class_action")})
        elif cls == "research" and p.get("mode") in ("answer", "fast_tool"):
            p = dict(p)
            p.update({"mode": "native", "layers": ["1", "both", "all"],
                      "source": str(p.get("source") or "model") + "+optimizer",
                      "reason": (str(p.get("reason") or "") +
                                 "；runtime_optimizer:task_class_research")})
        try:
            p["score"] = self.score(p, task, c)
        except Exception:
            pass
        try:
            _budget = float(c.get("task_timeout_s")
                            or c.get("max_wall_s") or 0)
        except Exception:
            _budget = 0.0
        if (_budget and _budget <= 90 and p.get("mode") == "native"
                and len(p.get("layers") or []) > 1):
            p = dict(p)
            if cls in ("read", "answer"):
                p.update({"mode": "answer", "layers": [],
                          "reason": (str(p.get("reason") or "") +
                                     "；runtime_optimizer:budget_downgrade")})
            elif cls != "action":
                p["layers"] = ["1"]
                p["reason"] = (str(p.get("reason") or "") +
                               "；runtime_optimizer:budget_downgrade")
        # 自反馈 RL：同 task_class|cap 的组内相对 Q 值达到样本门槛后，
        # 允许覆盖模型计划；action/research 不允许降为纯回答。
        if c.get("feedback_rl", True) is not False:
            try:
                from .feedback_memory import FeedbackMemory
                _cap = str(c.get("capability_class") or "")
                _explore = bool(c.get("feedback_rl_explore", False))
                _rec = FeedbackMemory(self.root).recommend(
                    task, _cap, explore=_explore,
                    c=float(c.get("feedback_rl_c") or 0.8))
                _act = str((_rec or {}).get("action") or "")
                _vis = int((_rec or {}).get("visits") or 0)
                _q = float((_rec or {}).get("q") or 0)
                _skip = False
                if (_vis < 3 or (_q < 0.2 and not _explore)
                        or _act not in ("answer", "fast_tool", "native")):
                    _skip = True
                if cls == "action" and _act != "native":
                    _skip = True
                if cls == "research" and _act in ("answer", "fast_tool"):
                    _skip = True
                if cls == "answer" and _act not in ("answer", "fast_tool"):
                    # ★ [SA V0.15.3] answer 类由确定性优化器锁定在
                    #   answer/fast_tool；RL 只可在这两者间选，不得把简单
                    #   问答升级成 native（Q 表曾给出 answer|answer→native
                    #   q=0.68，导致单次直答被拖进四层、答案被包成研究结论）。
                    _skip = True
                if not _skip and _act != str(p.get("mode") or ""):
                    p = dict(p)
                    if _act == "answer":
                        p.update({"mode": "answer", "layers": [],
                                  "tools": [], "backends": []})
                    elif _act == "fast_tool":
                        p.update({"mode": "fast_tool", "layers": ["1"],
                                  "tools": ["read_file", "list_files"],
                                  "backends": []})
                    else:
                        p.update({"mode": "native",
                                  "layers": (["1", "both", "all"]
                                             if cls == "research"
                                             else ["1", "all"])})
                    p["source"] = str(p.get("source") or "model") + "+feedback_rl"
                    p["reason"] = (str(p.get("reason") or "")
                                   + "；feedback_rl:" + _act
                                   + " q=%.3f visits=%d" % (_q, _vis))
                    p["feedback_rl"] = dict(_rec or {})
                    p["feedback_rl"]["explore"] = _explore
            except Exception:
                pass
        return p

    def record(self, plan: dict, elapsed_ms: float, ok: bool) -> dict:
        try:
            from .orchestration_stats import record as _record
            return _record(self.root, plan, elapsed_ms, ok)
        except Exception:
            return {}

    def choose_node(self, ready: list, done: dict = None,
                    ctx: dict = None) -> dict:
        ready = [dict(x) for x in (ready or [])]
        if not ready:
            return {}
        if len(ready) == 1 or self.llm is None:
            return ready[0]
        prompt = (chr(10) * 2).join([
            "你是运行时 DAG 调度器。只在就绪节点中选择下一个执行节点。",
            "就绪节点：" + json.dumps(
                [{"id": x.get("id"), "title": x.get("title")
                  or x.get("instruction")} for x in ready],
                ensure_ascii=False)[:2000],
            "已完成：" + json.dumps(
                {str(k): str((v or {}).get("answer") or "")[:200]
                 for k, v in (done or {}).items()}, ensure_ascii=False)[:1200],
            '只输出 JSON：{"node":"id","reason":"简短"}',
        ])
        try:
            msg = self.llm.chat([{"role": "user", "content": prompt}],
                                temperature=0.0, max_tokens=160)
            text = (msg.get("content") if isinstance(msg, dict)
                    else getattr(msg, "content", ""))
            obj = _extract(text)
            nid = str(obj.get("node") or "")
            for x in ready:
                if str(x.get("id")) == nid:
                    return x
        except Exception:
            pass
        return ready[0]

    def plan(self, task: str, ctx: dict = None, cap: str = "") -> dict:
        """对外入口：原计划 + 复杂度元数据。

        2026-12-09 接线：只附加 complexity / planned_steps / parallel_points
        三个只读字段供审计与统计，**不改 mode / layers / tools / backends**，
        因此不改变既有执行行为。任何异常都退回原计划。
        """
        p = self._plan_core(task, ctx, cap)
        try:
            p = dict(p)
            paths, need_val = complexity_signals(task, str(p.get("task_class") or ""))
            from .task_complexity import decide as _tc_decide
            _tc = _tc_decide(paths, need_validation=need_val)
            p["complexity"] = _tc["assessment"]["tier"]
            p["planned_steps"] = _tc["plan"]["target_steps"]
            p["parallel_points"] = _tc["plan"]["parallel_points"]
            p["complexity_reason"] = _tc["assessment"]["reason"]
        except Exception:
            pass
        return p

    def _plan_core(self, task: str, ctx: dict = None, cap: str = "") -> dict:
        c = dict(ctx or {})
        inv = self.inventory()
        fallback = _fallback(task, cap)
        fallback["task_class"] = task_class(task, cap)
        if (fallback.get("mode") == "fast_tool"
                and c.get("fast_tool") is False):
            fallback = {"mode": "native", "layers": ["1", "all"],
                        "tools": [], "backends": [],
                        "reason": "fallback:fast_tool_disabled"}
        _cls = str(fallback.get("task_class") or "")
        # 简单回答/简单只读不需要额外规划模型：fallback+optimizer 已是
        # 运行时最优解；把一次完整 LLM 往返省掉（延迟/费用大头）。
        if (_cls == "answer"
                or (_cls == "read" and self._simple_read(task))):
            fallback["source"] = "fast_path:deterministic"
            fallback["reason"] = (str(fallback.get("reason") or "")
                                  + "；no_planner_simple_task")
            return fallback
        if self.llm is None:
            return fallback
        _cache_key = "|".join((self.root, _cls, str(cap),
                               str(task or "")[:200]))
        _cached = _plan_cache_get(_cache_key)
        if _cached is not None:
            _cached["source"] = str(_cached.get("source") or "model") + "+cache"
            _cached["reason"] = (str(_cached.get("reason") or "")
                                 + "；plan_cache_hit")
            _cached["task_class"] = _cls
            return _cached
        try:
            from .orchestration_stats import snapshot as _snap
            _st = _snap(self.root)
        except Exception:
            _st = {}
        prompt = (chr(10) * 2).join([
            "你是 Super Agent 的运行时编排器。11 层控制面固定，不要改它。",
            "你只决定引擎内部这一轮怎么执行。只能输出 JSON。",
            "可选 mode：answer（直接回答）/ native（走部分 native 层+能力）/ stop。",
            "layers 可选：" + json.dumps(inv["layers"], ensure_ascii=False),
            "tools 可选：" + json.dumps(inv["tools"], ensure_ascii=False),
            "backends 可选：" + json.dumps(inv["backends"], ensure_ascii=False),
            "近期运行时统计：" + json.dumps(_st, ensure_ascii=False)[:1200],
            "任务：" + str(task or "")[:2500],
            "输出：{\"mode\":\"native\",\"layers\":[\"1\",\"all\"],"
            "\"tools\":[\"read_file\"],\"backends\":[],\"reason\":\"简短\"}",
        ])
        try:
            msg = self.llm.chat([{"role": "user", "content": prompt}],
                                temperature=0.0, max_tokens=240)
            text = (msg.get("content") if isinstance(msg, dict)
                    else getattr(msg, "content", ""))
            obj = _extract(text)
        except Exception:
            return fallback
        if not obj:
            return fallback
        mode = str(obj.get("mode") or "").strip().lower()
        if mode not in MODES:
            return fallback
        layers = [str(x) for x in (obj.get("layers") or [])
                  if str(x) in LAYERS]
        if mode == "native" and not layers:
            layers = fallback["layers"]
        tools = [str(x) for x in (obj.get("tools") or [])
                 if str(x) in inv["tools"]]
        backends = [str(x) for x in (obj.get("backends") or [])
                    if str(x) in inv["backends"]]
        _plan = {"mode": mode, "layers": layers, "tools": tools,
                 "backends": backends,
                 "task_class": task_class(task, cap),
                 "reason": str(obj.get("reason") or "")[:300],
                 "source": "model"}
        _plan_cache_put(_cache_key, _plan)
        return _plan
