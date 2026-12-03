# -*- coding: utf-8 -*-
"""Autonomous self-curriculum.

The loop chooses a safe learning topic on a fixed cadence, performs a real
read-only observation, records the lesson and pushes a short activity message
to the user's SA inbox. It never installs software, edits system settings or
merges code; those remain approval-gated.
"""
from __future__ import annotations

import json
import re
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE_PATH = ROOT / "dgtf_memory" / "self" / "learning_state.json"
NOTE_PATH = ROOT / "dgtf_memory" / "self" / "learning_notes.jsonl"
DEFAULT_INTERVAL = 180.0
MAX_PER_DAY = 48
TOPICS = ["host", "tools", "code", "memory", "skills", "environment"]


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _today() -> str:
    return time.strftime("%Y-%m-%d")


def _load() -> dict:
    try:
        d = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        if isinstance(d, dict):
            return d
    except Exception:
        pass
    return {"schema": "meta_dgtf.self.curriculum.v1", "enabled": True,
            "interval_s": DEFAULT_INTERVAL, "last_run": 0, "runs": 0,
            "day": _today(), "day_runs": 0, "topic_index": 0,
            "last_topic": "", "last_summary": ""}


def _save(d: dict) -> dict:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    if d.get("day") != _today():
        d["day"] = _today()
        d["day_runs"] = 0
    d["updated"] = _now()
    tmp = STATE_PATH.with_name(STATE_PATH.name + ".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(STATE_PATH)
    return d


def _note(topic: str, summary: str, evidence=None) -> None:
    try:
        NOTE_PATH.parent.mkdir(parents=True, exist_ok=True)
        rec = {"ts": _now(), "topic": topic, "summary": summary[:3000],
               "evidence": [str(x)[:400] for x in (evidence or [])][:10]}
        with NOTE_PATH.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + chr(10))
    except Exception:
        pass


def _host() -> dict:
    from dgtf_engine.sa import host_profile
    r = host_profile.refresh(record=True)
    return {"summary": "本机盘点：" + str(r.get("summary") or "")[:700],
            "evidence": [r.get("path")], "learned": "本机基线/变化"}


def _tools() -> dict:
    try:
        from dgtf_engine.sa import self_kernel
        caps = self_kernel.capabilities()
        names = [(x.get("label") or x.get("name") or x.get("id"))
                 for x in (caps or []) if x.get("available")]
        names = [x for x in names if x]
        return {"summary": "工具/能力复查：%d 项可用；%s"
                % (len(names), "、".join(names[:8])),
                "evidence": [], "learned": "能力边界复查"}
    except Exception as exc:  # noqa: BLE001
        return {"summary": "工具复查失败：%s" % type(exc).__name__,
                "evidence": [], "learned": ""}


def _code() -> dict:
    try:
        r = subprocess.run(["git", "log", "--oneline", "-3"], cwd=str(ROOT),
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=10)
        log = (r.stdout or "").strip().replace(chr(10), " | ")
        py = len(list((ROOT / "dgtf_super_agent" / "src").rglob("*.py")))
        reports = len(list((ROOT / "docs" / "reports").glob("*.json")))
        return {"summary": "代码/证据复查：%d 个 SA 源码文件、%d 份报告；最近提交 %s"
                % (py, reports, log[:300]),
                "evidence": ["dgtf_super_agent/src", "docs/reports"],
                "learned": "代码与证据新鲜度"}
    except Exception as exc:  # noqa: BLE001
        return {"summary": "代码复查失败：%s" % type(exc).__name__,
                "evidence": [], "learned": ""}


def _memory() -> dict:
    try:
        from dgtf_engine.sa import self_kernel
        jr = self_kernel.journal(12)
        kinds = {}
        for x in jr:
            k = str(x.get("type") or "?")
            kinds[k] = kinds.get(k, 0) + 1
        return {"summary": "记忆复查：最近 %d 条 journal；类型 %s"
                % (len(jr), json.dumps(kinds, ensure_ascii=False)),
                "evidence": [str(self_kernel.STATE_PATH)], "learned": "近期活动模式"}
    except Exception as exc:  # noqa: BLE001
        return {"summary": "记忆复查失败：%s" % type(exc).__name__,
                "evidence": [], "learned": ""}


def _skills() -> dict:
    try:
        from dgtf_engine.sa import skill_lifecycle
        s = skill_lifecycle.summary(100)
        active = [x.get("name") for x in (s.get("skills") or [])
                  if x.get("status") == "active"]
        cand = [x.get("name") for x in (s.get("skills") or [])
                if x.get("status") == "candidate"]
        return {"summary": "技能复查：active %d（%s）；candidate %d（%s）"
                % (len(active), "、".join(active[:5]) or "无",
                   len(cand), "、".join(cand[:5]) or "无"),
                "evidence": [s.get("path")], "learned": "技能库状态"}
    except Exception as exc:  # noqa: BLE001
        return {"summary": "技能复查失败：%s" % type(exc).__name__,
                "evidence": [], "learned": ""}


def _environment() -> dict:
    try:
        from dgtf_engine.sa import runtime_deps, self_budget
        rd = runtime_deps.status()
        b = self_budget.status()
        paths = rd.get("paths") or {}
        return {"summary": "环境复查：D 盘依赖=%s；缓存=%s；预算剩余=%s"
                % (paths.get("deps"), paths.get("cache"),
                   json.dumps(b.get("remaining") or {}, ensure_ascii=False)[:300]),
                "evidence": [paths.get("deps") or ""], "learned": "运行环境健康"}
    except Exception as exc:  # noqa: BLE001
        return {"summary": "环境复查失败：%s" % type(exc).__name__,
                "evidence": [], "learned": ""}


def status() -> dict:
    d = _load()
    return {"ok": True, "enabled": bool(d.get("enabled", True)),
            "interval_s": float(d.get("interval_s") or DEFAULT_INTERVAL),
            "last_run": d.get("last_run") or 0,
            "last_run_iso": (time.strftime("%Y-%m-%dT%H:%M:%S",
                                           time.localtime(d["last_run"]))
                             if d.get("last_run") else ""),
            "runs": int(d.get("runs") or 0),
            "day_runs": int(d.get("day_runs") or 0),
            "last_topic": d.get("last_topic") or "",
            "last_summary": d.get("last_summary") or "",
            "path": str(STATE_PATH), "topics": TOPICS}


def set_enabled(enabled: bool) -> dict:
    d = _load()
    d["enabled"] = bool(enabled)
    _save(d)
    return status()


def run_once(force: bool = False) -> dict:
    d = _load()
    if not d.get("enabled", True):
        return {"ok": True, "skipped": "disabled"}
    now = time.time()
    interval = float(d.get("interval_s") or DEFAULT_INTERVAL)
    if not force and d.get("last_run") and now - float(d["last_run"]) < interval:
        return {"ok": True, "skipped": "not_due"}
    if int(d.get("day_runs") or 0) >= MAX_PER_DAY:
        return {"ok": True, "skipped": "daily_limit"}
    topic = TOPICS[int(d.get("topic_index") or 0) % len(TOPICS)]
    fn = {"host": _host, "tools": _tools, "code": _code,
          "memory": _memory, "skills": _skills,
          "environment": _environment}[topic]
    try:
        got = fn()
    except Exception as exc:  # noqa: BLE001
        got = {"summary": "学习动作失败：%s: %s" % (type(exc).__name__,
                                                    str(exc)[:300]),
               "evidence": [], "learned": ""}
    d["topic_index"] = (int(d.get("topic_index") or 0) + 1) % len(TOPICS)
    d["last_topic"] = topic
    d["last_summary"] = str(got.get("summary") or "")[:1000]
    d["last_run"] = now
    d["runs"] = int(d.get("runs") or 0) + 1
    d["day_runs"] = int(d.get("day_runs") or 0) + 1
    _save(d)
    _note(topic, d["last_summary"], got.get("evidence"))
    msg = "【自主学习】第 %d 次 · %s\n%s" % (
        d["runs"], topic, d["last_summary"])
    try:
        from dgtf_engine.sa import self_messages
        self_messages.push_sa(msg, kind="learning",
                              refs=got.get("evidence") or [])
    except Exception:
        pass
    try:
        from dgtf_engine.sa import self_kernel
        self_kernel.append_journal({"type": "autonomous_learning",
                                    "topic": topic, "run": d["runs"],
                                    "summary": d["last_summary"][:1000]})
    except Exception:
        pass
    return {"ok": True, "topic": topic, "run": d["runs"],
            "summary": d["last_summary"], "message": msg,
            "state": status()}


def tick_if_due() -> dict:
    try:
        return run_once(force=False)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__,
                                                   str(exc)[:300])}


__all__ = ["status", "set_enabled", "run_once", "tick_if_due", "TOPICS"]
