# -*- coding: utf-8 -*-
"""云/本地/混合后端选择器（受控能力证据驱动）。

设计依据（docs/技术融合_云端本地协同_20261102.md）：
- 级联/推迟：本地健康且质量风险可控时用 hybrid（云生成+本地自省）；
- 验证器：本地不健康/busy 直接云；预算极低才考虑 local；
- 证据驱动：阈值来自 capability 帕累托 JSON（受控 A/B），不是拍脑袋。

本模块只做纯决策，不直接改引擎配置；调用方把返回的
self_check_mode/dual_judge_mode 写进 opts / CLI。
"""
from __future__ import annotations

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
EVIDENCE_CANDIDATES = (
    "docs/capability_pareto_n15_20261102.json",
    "docs/capability_pareto_n10_20261102.json",
    "docs/capability_pareto_n5_v124_20261102.json",
    "docs/capability_pareto_n5_20261102.json",
    "docs/capability_pareto_20261102.json",
)
QUALITY_MARGIN = 0.03          # hybrid 质量允许比 cloud 低不超过 3pp
TOKEN_MARGIN = 1.02            # hybrid tokens 不超过 cloud 的 102%
WALL_RATIO_LIMIT = 1.15        # 非 quality_first 时 hybrid 墙钟不超过 cloud 的 115%
LOW_BALANCE_LOCAL_ONLY = 2.0   # 余额极低 + 本地健康 ⇒ local-only 兜底
LOCAL_LAST_RESORT_CNY = 0.5    # 余额 <¥0.5 ⇒ 本地最后兜底（不分质量，避免完全失败）
MIN_EVIDENCE_N = 3             # 每臂最少样本数
EVIDENCE_MAX_AGE_DAYS = 30     # 证据最大年龄（天）


def load_points() -> dict:
    for rel in EVIDENCE_CANDIDATES:
        p = PROJECT_ROOT / rel
        if p.is_file():
            try:
                d = json.loads(p.read_text(encoding="utf-8", errors="replace"))
                pts = d.get("points") or {}
                if isinstance(pts, dict) and pts:
                    return {"points": pts, "protocol": d.get("protocol") or {},
                            "evidence": rel, "ts": d.get("ts"),
                            "engine": d.get("engine")}
            except Exception:  # noqa: BLE001
                continue
    return {"points": {}, "protocol": {}, "evidence": ""}


def _num(d, k, default=0.0):
    try:
        return float((d or {}).get(k) or default)
    except (TypeError, ValueError):
        return default


def _parse_ts(s):
    from datetime import datetime
    s = str(s or "").strip()
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def evidence_ok(ev: dict) -> tuple:
    """证据可用性：每臂 n>=MIN_EVIDENCE_N 且 ts 在 EVIDENCE_MAX_AGE_DAYS 内。"""
    from datetime import datetime
    pts = (ev or {}).get("points") or {}
    for arm in ("cloud", "hybrid"):
        try:
            n = int((pts.get(arm) or {}).get("n") or 0)
        except (TypeError, ValueError):
            n = 0
        if n < MIN_EVIDENCE_N:
            return False, "证据 %s 臂样本不足（n=%d < %d）" % (arm, n, MIN_EVIDENCE_N)
    ts = _parse_ts((ev or {}).get("ts"))
    if ts is None:
        return False, "证据缺少可解析 ts"
    age = (datetime.now() - ts).days
    if age > EVIDENCE_MAX_AGE_DAYS:
        return False, "证据过期（%d 天 > %d）" % (age, EVIDENCE_MAX_AGE_DAYS)
    return True, ""


def select_backend(tier: str = "quality",
                   balance_cny=None,
                   local_ok: bool = True,
                   local_busy: bool = False,
                   wall_budget_s=None,
                   quality_first: bool = False,
                   project_related: bool = False,
                   kind: str = "",
                   deep_plan: bool = False,
                   points: dict | None = None) -> dict:
    """返回 {backend, self_check_mode, dual_judge_mode, reason, evidence, metrics}。

    backend ∈ {"cloud", "hybrid", "local"}；默认安全回退 cloud。
    points 可注入（测试/证据隔离）；缺省读 capability JSON。
    """
    ev = load_points()
    pts = points if isinstance(points, dict) and points else ev["points"]
    cloud = pts.get("cloud") or {}
    hyb = pts.get("hybrid") or {}
    local = pts.get("local") or {}

    def out(backend, scm, djm, reason, metrics=None):
        return {"backend": backend, "self_check_mode": scm,
                "dual_judge_mode": djm, "reason": reason,
                "evidence": ev.get("evidence", ""),
                "metrics": metrics or {}}

    # 0) 纯本硬门：hybrid 部署默认禁止云回退（DGTF_ALLOW_CLOUD=1 才放行）
    try:
        from dgtf_app import local_only as _lo
        _local_only_on = _lo.enabled()
    except Exception:  # noqa: BLE001
        _local_only_on = False
    if _local_only_on:
        if not local_ok or local_busy:
            return out("local", "local", "local",
                       "local-only：本地忙/不可用，禁止云回退（API 仅可选）",
                       {"local_ok": local_ok, "local_busy": local_busy,
                        "local_only": True, "tier": tier})
        backend = "hybrid" if str(tier) == "quality" else "local"
        return out(backend, "local", "local",
                   "local-only：纯本地混合链路（API 仅可选）",
                   {"local_ok": local_ok, "local_busy": local_busy,
                    "local_only": True, "tier": tier,
                    "deep_plan": bool(deep_plan)})

    # 1) 本地不可用/忙 ⇒ 云
    if not local_ok or local_busy:
        # ★ [App 2.1.18] 本地 busy fail-open 时仍保留 deep_plan 标记，
        #   让 build_plan 深链路 cloud 继续用 serial（质量第一），而不是退化为 B。
        return out("cloud", "llm", "llm",
                   "本地不可用/busy ⇒ 云主链（fail-open）",
                   {"local_ok": local_ok, "local_busy": local_busy,
                    "deep_plan": bool(deep_plan)})
    # ★ [App 2.1.00] 证据健康门：缺证据/样本不足/过期 ⇒ 保守回云（质量优先）
    if points is None:
        _ok_ev, _why_ev = evidence_ok(ev)
        if not _ok_ev:
            return out("cloud", "llm", "llm",
                       "能力证据不可用（%s）⇒ 云（保守）" % _why_ev,
                       {"evidence_ts": ev.get("ts")})

    # ★ [App 2.1.00] 余额 <¥0.5 ⇒ 本地最后兜底（不分质量，避免完全失败）
    if isinstance(balance_cny, (int, float)) and float(balance_cny) < LOCAL_LAST_RESORT_CNY:
        return out("local", "local", "local",
                   "余额 <¥%.1f ⇒ 本地最后兜底（避免完全无输出）" % LOCAL_LAST_RESORT_CNY,
                   {"balance_cny": balance_cny, "local": local})

    # 2) 余额极低 ⇒ 本地兜底（仍在质量档下使用，避免完全无输出）
    if isinstance(balance_cny, (int, float)) and float(balance_cny) < LOW_BALANCE_LOCAL_ONLY:
        if _num(local, "quality_mean", 0) > 0:
            return out("local", "local", "local",
                       "余额 <¥%.1f ⇒ 本地兜底（仍有读数）" % LOW_BALANCE_LOCAL_ONLY,
                       {"balance_cny": balance_cny, "local": local})
        return out("cloud", "llm", "llm",
                   "余额极低但本地无能力读数 ⇒ 仍云（质量优先）",
                   {"balance_cny": balance_cny})
    # ★ [App 2.0.99] 余额进入预算降级区（<¥5）⇒ 不用 hybrid 的云调用，
    #   直接云 fast/常规（质量守卫已由 tier 降级处理），避免低预算下继续 hybrid 烧云。
    if isinstance(balance_cny, (int, float)) and float(balance_cny) < 5.0:
        return out("cloud", "llm", "llm",
                   "余额 <¥5（预算降级区）⇒ 不用 hybrid 云调用",
                   {"balance_cny": balance_cny})

    # ★ [App 2.1.01] project 硬门取消：n=10 复跑（首轮+次轮）显示 project 题
    #   hybrid 与 cloud 质量基本持平（0.1138 vs 0.1135），首轮“cloud 更好”不可复现；
    #   因此不再按题型硬切，交回统一质量/成本/墙钟证据判定。
    # ★ [App 2.1.02] 深链路墙钟保护：真实 App 默认深链路（route 含 both/all 或 rounds=auto）
    #   hybrid 实测 405s vs cloud 260s（+56%）、质量 0.399 vs 0.406（无显著优势）；
    #   质量第一、效率第二 ⇒ 非 quality_first 的深链路默认回 cloud。
    if deep_plan and not quality_first:
        return out("cloud", "llm", "llm",
                   "深链路（both/all/auto）真实 App 两样本 cloud 质量均更高"
                   "（0.406 vs 0.399 / 0.900 vs 0.388）⇒ 云（质量第一）；"
                   "墙钟可能高 1–2×（Q2 730s vs 355s），质量优先接受",
                   {"deep_plan": True})

    # 3) 只对质量档做 hybrid 升级
    if str(tier) != "quality":
        return out("cloud", "llm", "llm", "fast 档 ⇒ 云（墙钟/成本优先）")

    if not cloud or not hyb:
        return out("cloud", "llm", "llm", "无受控 evidence 点 ⇒ 云主链（保守）")

    q_c, q_h = _num(cloud, "quality_mean"), _num(hyb, "quality_mean")
    t_c, t_h = _num(cloud, "tokens_mean", 0), _num(hyb, "tokens_mean", 0)
    w_c, w_h = _num(cloud, "wall_mean_s", 0), _num(hyb, "wall_mean_s", 0)

    if q_h < q_c - QUALITY_MARGIN:
        return out("cloud", "llm", "llm",
                   "hybrid 质量低于 cloud 超 margin（%.3f vs %.3f）⇒ 云" % (q_h, q_c),
                   {"cloud": cloud, "hybrid": hyb})
    # ★ [App 2.1.14] 质量显著性门：非 quality_first 时，只有 hybrid 质量 CI 下界
    #   高于 cloud 均值（统计上可称“更好”）才愿意承担更高墙钟；否则默认选墙钟更低的 cloud。
    if not quality_first:
        _q_h_low = q_h - _num(hyb, "quality_ci95", 0.0)
        if _q_h_low < q_c:
            return out("cloud", "llm", "llm",
                       "hybrid 质量优势不显著（CI 下界 %.4f < cloud %.4f）"
                       "⇒ 云（质量第一：无显著优势时取低墙钟）" % (_q_h_low, q_c),
                       {"cloud": cloud, "hybrid": hyb})
    if t_c and t_h > t_c * TOKEN_MARGIN:
        return out("cloud", "llm", "llm",
                   "hybrid tokens 不省（%.0f vs %.0f）⇒ 云" % (t_h, t_c),
                   {"cloud": cloud, "hybrid": hyb})
    # 质量第一、效率第二：若 hybrid 质量有可见增益（≥1pp），允许更高墙钟上限。
    _wall_limit = 1.35 if q_h >= q_c + 0.010 else WALL_RATIO_LIMIT
    if (not quality_first and w_c and w_h > w_c * _wall_limit):
        return out("cloud", "llm", "llm",
                   "hybrid 墙钟超 cloud ×%.2f（%.0fs vs %.0fs）⇒ 云" %
                   (_wall_limit, w_h, w_c),
                   {"cloud": cloud, "hybrid": hyb, "wall_limit": _wall_limit})
    if isinstance(wall_budget_s, (int, float)) and wall_budget_s > 0 and w_h > float(wall_budget_s):
        return out("cloud", "llm", "llm",
                   "hybrid 墙钟 %.0fs 超任务预算 %.0fs ⇒ 云" % (w_h, wall_budget_s),
                   {"cloud": cloud, "hybrid": hyb})

    return out("hybrid", "local", "local",
               "质量档 + 本地健康 + hybrid 质量≥cloud−margin 且 tokens 更省 ⇒ hybrid",
               {"cloud": cloud, "hybrid": hyb})


def parallel_for_backend(backend: str) -> str:
    """hybrid 后端固定串行：受控 A/B 串行 hybrid 质量/成本优于并行 B。"""
    return "serial" if str(backend) == "hybrid" else ""
