# -*- coding: utf-8 -*-
"""省 Token 路由臂（config-gated, disabled by default）。

来源：本机技能 token-saver（语义无损压缩）+ token-efficient-task-router
（先判真实需求再决定读多少）。作为 CADF context_pruning 的**兄弟臂**，
不改生产引擎主文件；默认关闭 ⇒ 零行为差。

红线：压缩只做「空白/重复行」折叠，不删非空行、不改数字/否定/专名。
"""
from __future__ import annotations

import json
import math
import re
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "dgtf_memory" / "token_router_config.json"
STATS = ROOT / "dgtf_memory" / "token_router_stats.json"
ARMS = ("baseline", "cadf", "lossless_lite", "router_lite")
_SPACES = re.compile(r"[ \t]{3,}")
_NUMS = re.compile(r"\d+(?:\.\d+)?")
_NEG = ("不", "无", "否", "未", "非", "不能", "不可", "no", "not", "never")
_LOCK = threading.Lock()
_CACHE = {"t": 0.0, "cfg": None}


def config() -> dict:
    with _LOCK:
        if _CACHE["cfg"] is not None and time.time() - _CACHE["t"] < 10:
            return dict(_CACHE["cfg"])
    cfg = {"enabled": False, "arm": "auto", "max_chars": 4000,
           "ucb_c": 0.35, "min_gain": 0.0}
    try:
        if CONFIG.is_file():
            cfg.update(json.loads(CONFIG.read_text(encoding="utf-8")) or {})
    except Exception:
        pass
    with _LOCK:
        _CACHE["cfg"] = cfg
        _CACHE["t"] = time.time()
    return dict(cfg)


def enabled() -> bool:
    return bool(config().get("enabled"))


def _lossless(text: str) -> str:
    """只折叠空白与连续重复行；保留所有非空行与原顺序。"""
    lines = []
    prev = None
    for raw in str(text or "").splitlines():
        line = _SPACES.sub(" ", raw.rstrip())
        if not line.strip():
            if lines and lines[-1] != "":
                lines.append("")
            continue
        if line == prev:
            continue
        lines.append(line)
        prev = line
    out = "\n".join(lines).strip()
    return out if out else str(text or "")


def _router_lite(text: str, query: str, max_chars: int) -> str:
    """先判需求：query 短且明确时只做无损折叠，不截断；复杂时按行相关度选。"""
    folded = _lossless(text)
    if len(folded) <= max_chars or len(str(query or "").strip()) <= 12:
        return folded[:max_chars]
    terms = {t.lower() for t in re.findall(r"[A-Za-z0-9_]{2,}|[\u4e00-\u9fff]{1,4}",
                                           str(query or ""))}
    scored = []
    for i, ln in enumerate(folded.splitlines()):
        have = {t.lower() for t in re.findall(
            r"[A-Za-z0-9_]{2,}|[\u4e00-\u9fff]{1,4}", ln)}
        scored.append((len(terms & have), i, ln))
    scored.sort(key=lambda x: (-x[0], x[1]))
    picked, total = [], 0
    for _, idx, ln in scored:
        if total + len(ln) + 1 > max_chars:
            continue
        picked.append((idx, ln))
        total += len(ln) + 1
    picked.sort(key=lambda x: x[0])
    out = "\n".join(ln for _, ln in picked)
    return out if len(out) <= max_chars else out[:max_chars]


def _load_stats() -> dict:
    try:
        if STATS.is_file():
            return json.loads(STATS.read_text(encoding="utf-8")) or {}
    except Exception:
        pass
    return {}


def _save_stats(stats: dict) -> None:
    STATS.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATS.with_suffix(".tmp")
    tmp.write_text(json.dumps(stats, ensure_ascii=False, indent=1) + "\n",
                   encoding="utf-8")
    tmp.replace(STATS)


def select_arm(stats: dict | None = None) -> str:
    """与引擎 _bf_choose 同公式：mean + c*sqrt(ln(N)/n)。"""
    cfg = config()
    requested = str(cfg.get("arm") or "auto")
    if requested in ARMS:
        return requested
    stats = stats if stats is not None else _load_stats()
    try:
        c = float(cfg.get("ucb_c") or 0.35)
    except Exception:
        c = 0.35
    total = sum(int((stats.get(a) or {}).get("n") or 0) for a in ARMS)
    scores = {}
    for arm in ARMS:
        rec = stats.get(arm) or {}
        n = int(rec.get("n") or 0)
        mean = float(rec.get("mean_saving") or 0.0)
        if n == 0:
            scores[arm] = float("inf")
        else:
            scores[arm] = mean + c * math.sqrt(math.log(total + 1) / n)
    best = max(scores.values())
    return next(a for a in ARMS if scores[a] == best)


def route(text: str, query: str, arm: str | None = None) -> dict:
    """返回 routed 文本与读数；不改动入参。"""
    src = str(text or "")
    chosen = str(arm or select_arm())
    if chosen not in ARMS:
        chosen = "baseline"
    lim_cfg = config().get("max_chars") or 4000
    try:
        lim = max(200, min(20000, int(lim_cfg)))
    except Exception:
        lim = 4000
    if chosen == "baseline":
        out = src
    elif chosen == "cadf":
        try:
            from dgtf_app import context_pruning as _cp
            out = _cp.prune_context(src, query, lim)
        except Exception:
            out = src
    elif chosen == "lossless_lite":
        out = _lossless(src)[:lim]
    else:
        out = _router_lite(src, query, lim)
    before, after = len(src), len(out)
    return {"text": out, "arm": chosen, "before": before, "after": after,
            "saving": (before - after) / before if before else 0.0,
            "verdict": "routed" if out != src else "no_change"}


def record_outcome(run_id: str, arm: str, before: int, after: int,
                   quality: float | None = None) -> dict:
    """纯增量读数：只写 arm 统计，不触碰答案与记忆。"""
    if arm not in ARMS:
        return {"ok": False, "error": "unknown_arm"}
    stats = _load_stats()
    rec = dict(stats.get(arm) or {})
    n = int(rec.get("n") or 0) + 1
    gain = ((int(before or 0) - int(after or 0)) / int(before or 0)
            if int(before or 0) else 0.0)
    old = float(rec.get("mean_saving") or 0.0)
    rec.update({"n": n, "mean_saving": old + (gain - old) / n,
                "last_run_id": str(run_id or ""), "last_at": time.time()})
    if quality is not None:
        q = int(rec.get("quality_n") or 0) + 1
        rec["quality_n"] = q
        rec["mean_quality"] = (float(rec.get("mean_quality") or 0.0)
                               + (float(quality) - float(rec.get("mean_quality") or 0.0)) / q)
    stats[arm] = rec
    _save_stats(stats)
    return {"ok": True, "arm": arm, "n": n}


def status() -> dict:
    cfg = config()
    return {"ok": True, "enabled": enabled(), "arm": str(cfg.get("arm") or "auto"),
            "arms": list(ARMS), "selected": select_arm(),
            "stats": _load_stats(), "config_path": str(CONFIG)}
