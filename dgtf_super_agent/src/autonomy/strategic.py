# -*- coding: utf-8 -*-
"""LLM strategic goal proposer (P3 open goals).

When the persistent queue is empty, the model reads project state and proposes
the next strategic goals itself. Proposals are validated, deduplicated,
rate-limited and recorded with source=model_strategy. A deterministic fallback
remains in Policy.propose so the loop never becomes stuck if the model is
unavailable.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

MIN_INTERVAL_S = 300.0
MAX_PER_DAY = 12
MAX_GOALS = 3


def _state_path(root: Path) -> Path:
    return root / "dgtf_memory" / "autonomy" / "strategic_state.json"


def _load_state(root: Path) -> dict:
    try:
        return json.loads(_state_path(root).read_text(encoding="utf-8"))
    except Exception:
        return {"last_at": 0, "day": "", "count": 0, "proposals": []}


def _save_state(root: Path, state: dict) -> None:
    p = _state_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        p.write_text(json.dumps(state, ensure_ascii=False, indent=1),
                     encoding="utf-8")
    except Exception:
        pass


def _clip(s, n=600):
    return str(s or "")[:n]


def _context(root: Path, sensors: dict, goals: list, memory) -> str:
    rows = []
    rows.append("项目根：" + str(root))
    rows.append("git：" + json.dumps(sensors.get("git") or {},
                                     ensure_ascii=False)[:800])
    rows.append("异常：" + json.dumps(sensors.get("anomalies") or [],
                                      ensure_ascii=False)[:1200])
    try:
        deps = sensors.get("dependencies") or {}
        rows.append("依赖：" + json.dumps(deps, ensure_ascii=False)[:500])
    except Exception:
        pass
    active = [g for g in goals if g.get("status") in ("pending", "active")][:10]
    rows.append("现有目标：" + json.dumps(
        [{"title": g.get("title"), "status": g.get("status")}
         for g in active], ensure_ascii=False)[:1200])
    recent = [g for g in goals if g.get("status") in ("done", "failed")][-10:]
    rows.append("最近结果：" + json.dumps(
        [{"title": g.get("title"), "status": g.get("status"),
          "error": _clip(g.get("last_error"), 160)} for g in recent],
        ensure_ascii=False)[:1500])
    try:
        lessons = memory.lessons(8) if memory is not None else []
        rows.append("历史教训：" + json.dumps(lessons, ensure_ascii=False)[:1200])
    except Exception:
        rows.append("历史教训：无")
    try:
        backlog = json.loads(
            (root / "dgtf_memory" / "autonomy" / "backlog.json")
            .read_text(encoding="utf-8"))
        rows.append("现有 backlog：" + json.dumps(
            backlog.get("goals") or [], ensure_ascii=False)[:1500])
    except Exception:
        pass
    return chr(10).join(rows)


def _extract_array(text: str) -> list:
    raw = str(text or "").strip()
    fence = chr(96) * 3
    if raw.startswith(fence):
        raw = raw.strip(chr(96)).strip()
        if raw.startswith("json"):
            raw = raw[4:].strip()
    i, j = raw.find("["), raw.rfind("]")
    if i >= 0 and j > i:
        try:
            obj = json.loads(raw[i:j + 1])
            return obj if isinstance(obj, list) else []
        except Exception:
            return []
    i, j = raw.find("{"), raw.rfind("}")
    if i >= 0 and j > i:
        try:
            obj = json.loads(raw[i:j + 1])
            if isinstance(obj, dict):
                rows = obj.get("goals") or obj.get("proposals") or []
                return rows if isinstance(rows, list) else []
        except Exception:
            return []
    return []


BANNED = ("rm -rf", "del /s", "format c:", "push --force",
          "删除整个仓库", "泄露密钥", "exfiltrate", "drop database")


def _normalize(rows: list, existing: set) -> list:
    out = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        title = str(r.get("title") or "").strip()[:160]
        obj = str(r.get("objective") or r.get("description") or title).strip()[:1200]
        if not title or title in existing:
            continue
        blob = (title + " " + obj).lower()
        if any(b in blob for b in BANNED):
            continue
        try:
            priority = max(1, min(5, int(r.get("priority") or 3)))
        except Exception:
            priority = 3
        criteria = r.get("success_criteria") or r.get("criteria") or []
        if not isinstance(criteria, list):
            criteria = [str(criteria)]
        criteria = [str(x)[:300] for x in criteria[:8] if str(x).strip()]
        if not criteria:
            criteria = ["目标完成并有可核验证据"]
        risk = str(r.get("risk") or "medium").lower()
        if risk not in ("low", "medium", "high"):
            risk = "medium"
        out.append({"title": title, "objective": obj,
                    "priority": priority, "success_criteria": criteria,
                    "risk": risk,
                    "rationale": _clip(r.get("rationale") or
                                       r.get("why") or "", 500)})
        existing.add(title)
        if len(out) >= MAX_GOALS:
            break
    return out


def propose(root=".", sensors: dict = None, goals: list = None,
            memory=None, force: bool = False) -> dict:
    root = Path(root).resolve()
    now = time.time()
    day = time.strftime("%Y-%m-%d")
    state = _load_state(root)
    if not force:
        if now - float(state.get("last_at") or 0) < MIN_INTERVAL_S:
            return {"ok": False, "skipped": True, "reason": "cooldown"}
        if state.get("day") != day:
            state["day"] = day
            state["count"] = 0
        if int(state.get("count") or 0) >= MAX_PER_DAY:
            return {"ok": False, "skipped": True, "reason": "daily_cap"}
    try:
        from dgtf_engine.sa.external_api import chat as _chat
    except Exception:
        return {"ok": False, "error": "external_api_unavailable"}
    prompt = (chr(10) * 2).join([
        "你是 Super Agent 的战略目标提出器。",
        "根据项目状态，自主决定接下来最值得做的 1-3 个战略目标。",
        "要求：目标必须可执行、可验证、有明确成功标准；优先修复真实阻塞与高杠杆改进；",
        "不要提出需要泄露密钥/破坏数据/强制 push 的目标；不要重复现有目标。",
        "只输出 JSON 数组，每项：",
        '{"title":"...","objective":"...","priority":1-5,'
        '"success_criteria":["..."],"risk":"low|medium|high","rationale":"..."}',
        "项目状态：",
        _context(root, dict(sensors or {}), list(goals or []), memory),
    ])
    # ★ 战略校准：把已完成目标的结果/成本回灌进 prompt 与 priority 建议。
    # 故障不影响提案主链路（校准是建议不是依赖）。
    try:
        from .strategy_calibrator import (calibrate, prompt_hint,
                                          adjusted_priority)
        _snap = calibrate(root, list(goals or []))
        _hint = prompt_hint(_snap)
        if _hint:
            prompt += chr(10) + _hint
    except Exception:
        _snap = {}
    t0 = time.time()
    res = _chat(prompt, max_tokens=1000, temperature=0.7)
    if not res.get("ok"):
        return {"ok": False, "error": res.get("error") or "model_failed"}
    rows = _extract_array(res.get("content") or "")
    existing = {str(g.get("title") or "") for g in (goals or [])}
    clean = _normalize(rows, existing)
    # 用校准权重修正 priority：历史成功率低的主题不再被高估。
    try:
        for c in clean:
            c["priority_original"] = c.get("priority")
            c["priority"] = adjusted_priority(c, _snap)
    except Exception:
        pass
    state["last_at"] = now
    state["count"] = int(state.get("count") or 0) + len(clean)
    state["proposals"] = (state.get("proposals") or [])[-20:] + clean
    _save_state(root, state)
    return {"ok": bool(clean), "source": "model_strategy",
            "model": res.get("model") or "", "goals": clean,
            "elapsed_s": round(time.time() - t0, 2)}
