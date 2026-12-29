# -*- coding: utf-8 -*-
"""SA App 统一入口的上下文构建与路由预热（V0.16.16）。

背景：`/api/super_agent/unified/run` 有两条实现——HTTP 默认直调块与
`_super_agent_unified_run_impl`（webhook/retry/dispatch=false 等）。两条链
此前各维护一份 ctx 白名单，impl 链缺 task_class / prefer_backend / exclude /
autonomy / 反馈参数，也都不透传 V0.16.9 的 sa.* 开关与 V0.16.12 的 allow_*。

本模块提供唯一入口：
- `build_ctx(payload, root, run_id)`：payload 白名单 → dispatch ctx（两条链共用）；
- `prepare_routing(ctx, task, root, registry, payload)`：仅生产路径预热
  task_class / 统计偏好 / 熔断排除 / route trace（dry_run / perf_probe 不写）。
"""
from __future__ import annotations

# 允许从 App payload 透传到执行 ctx 的键（唯一白名单；两条入口共用）。
# 顺序无意义；只列会影响后端提示词/路由/权限/多后端效率开关的字段。
PAYLOAD_CTX_KEYS = (
    "backend", "engine", "route", "rounds", "use_kernel_engine",
    "output_mode", "actions", "dry_run", "needs_tools",
    "allow_workbuddy", "allow_deepseek_web", "mcp_config",
    "allowed_tools", "web_wait_s", "images", "image_detail",
    "thinking", "reasoning_effort", "full_power", "review_repairs",
    "native_control", "native_policy", "native_retrieval",
    "native_retrieval_n", "native_tools", "native_backend_policy",
    "optional_backends", "permission", "autonomy", "autonomy_mode",
    "full_access", "allow_web", "orchestration",
    "orchestration_max_nodes", "orchestration_max_parallel",
    "budget_mode", "deepseek_web_mode", "task_timeout_s",
    "feedback_rl_explore", "feedback_rl_c", "profile", "intents",
    # ★ V0.16.9 / V0.16.12 / V0.16.14 多后端效率开关
    "hedge_after_ms", "dispatch_cache", "dispatch_cache_ttl_s",
    "negative_ttl_s", "record_stats", "record_feedback",
    "ignore_negative_cache", "ignore_dispatch_cache", "ignore_circuit",
    "allow_web_fresh", "allow_status_route", "allow_research_route",
    "allow_desktop_route", "allow_local_llm", "allow_planning",
    "allow_relay",
)


def build_ctx(payload: dict, root, run_id: str = "") -> dict:
    """把 App payload 归一成 SA 执行 ctx（纯函数；不探测、不写盘）。"""
    p = dict(payload or {})
    ctx = {"root": str(root), "mode": str(p.get("mode") or "auto")}
    if run_id:
        ctx["run_id"] = str(run_id)
    for k in PAYLOAD_CTX_KEYS:
        if k in p:
            ctx[k] = p.get(k)
    # 显式首选（同成本档排序用）；路由预热时若没有则按统计补。
    if p.get("prefer_backend"):
        ctx["prefer_backend"] = str(p.get("prefer_backend"))
    return ctx


def prepare_routing(ctx: dict, task: str, root, registry,
                    payload: dict = None) -> dict:
    """统一 SA 入口的路由预热（task_class / 偏好 / 熔断 / trace）。

    返回 {task_class, route_trace_id, preferred, excluded, skipped, error?}。
    dry_run / perf_probe 只补 task_class，不写统计/熔断/trace。
    """
    p = dict(payload or {})
    out = {"task_class": "", "route_trace_id": "", "preferred": "",
           "excluded": [], "skipped": ""}
    try:
        from dgtf_engine.sa.arch import action_runtime as _ar
        _cls = str(_ar.task_class(str(task or "")))
        ctx["task_class"] = _cls
        out["task_class"] = _cls
        if bool(ctx.get("dry_run") or p.get("dry_run")
                or p.get("perf_probe")):
            out["skipped"] = "dry_run"
            return out
        if not ctx.get("prefer_backend"):
            try:
                _pref = str(_ar.route_preference(
                    root, str(task or ""), ctx, registry) or "").strip()
            except Exception:  # noqa: BLE001
                _pref = ""
            if _pref:
                ctx["prefer_backend"] = _pref
                out["preferred"] = _pref
        try:
            _bad = list(_ar.failing_backends(
                root, task_cls=_cls) or [])
        except Exception:  # noqa: BLE001
            _bad = []
        if _bad:
            _old = [str(x) for x in (ctx.get("exclude_backends") or [])
                    if str(x)]
            _merged = sorted(set(_old + [str(x) for x in _bad]))
            ctx["exclude_backends"] = _merged
            out["excluded"] = _merged
        try:
            _rt = _ar.trace_route(root, str(task or ""), ctx, registry) or {}
        except Exception:  # noqa: BLE001
            _rt = {}
        _tid = str(_rt.get("trace_id") or "")
        if _tid:
            ctx["route_trace_id"] = _tid
            out["route_trace_id"] = _tid
    except Exception as exc:  # noqa: BLE001
        out["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:160])
    return out
