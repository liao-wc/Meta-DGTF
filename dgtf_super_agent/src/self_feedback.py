# -*- coding: utf-8 -*-
"""Computer-operation practice + self-feedback memory loop.

SA performs a small, reversible operation on the local computer, verifies it,
then quizzes its own learned knowledge and consolidates a memory summary. This
closes the loop: operate -> verify -> recall test -> memory update -> feedback.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT / "dgtf_memory" / "self" / "practice"
STATE_PATH = ROOT / "dgtf_memory" / "self" / "feedback_state.json"
MEMORY_PATH = ROOT / "dgtf_memory" / "self" / "memory_summary.json"
INTERVAL = 600.0


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _load() -> dict:
    try:
        d = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {"runs": 0, "last_run": 0, "last_quiz": {}, "last_practice": {}}


def _save(d: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_PATH.with_name(STATE_PATH.name + ".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(STATE_PATH)


def practice() -> dict:
    DIR.mkdir(parents=True, exist_ok=True)
    out = {"file": "", "screen": "", "checks": []}
    # 1. reversible file round-trip
    p = DIR / "roundtrip.txt"
    payload = ("SA practice " + _now()).encode("utf-8")
    p.write_bytes(payload)
    readback = p.read_bytes()
    digest = hashlib.sha256(readback).hexdigest()
    out["file"] = str(p)
    out["checks"].append({"name": "file_roundtrip", "ok": readback == payload,
                          "sha256": digest[:16]})
    p.unlink(missing_ok=True)
    # 2. screen observation (local only, not uploaded)
    try:
        import pyautogui
        shot = DIR / "screen.png"
        pyautogui.screenshot(str(shot))
        ok = shot.is_file() and shot.stat().st_size > 1000
        out["screen"] = str(shot)
        out["checks"].append({"name": "screen_observation", "ok": bool(ok),
                              "bytes": shot.stat().st_size if shot.is_file() else 0})
    except Exception as exc:  # noqa: BLE001
        out["checks"].append({"name": "screen_observation", "ok": False,
                              "error": str(exc)[:200]})
    # 3. command probe through the host Python
    try:
        r = subprocess.run([sys.executable, "-c", "print('sa-practice-ok')"],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=10)
        out["checks"].append({"name": "command_probe",
                              "ok": r.returncode == 0 and "sa-practice-ok" in (r.stdout or ""),
                              "stdout": (r.stdout or "").strip()[:80]})
    except Exception as exc:  # noqa: BLE001
        out["checks"].append({"name": "command_probe", "ok": False,
                              "error": str(exc)[:200]})
    out["ok"] = all(x.get("ok") for x in out["checks"])
    return out


QUIZ = [
    ("本机显卡是什么", ["1660", "GTX"]),
    ("本机内存多大", ["GB"]),
    ("本机磁盘", ["D:"]),
    ("底层代码有哪些核心模块", ["loop.py", "self_kernel.py"]),
    ("你学过什么", ["学习事实", "深度"]),
]


def quiz() -> dict:
    from . import self_kernel
    rows = []
    for q, expected in QUIZ:
        try:
            a = self_kernel.answer_query(q)
            text = str(a.get("answer") or "")
        except Exception as exc:  # noqa: BLE001
            text = "ERR:" + str(exc)[:100]
        ok = any(str(e).lower() in text.lower() for e in expected)
        rows.append({"q": q, "ok": ok, "expected": expected, "answer": text[:500]})
    score = sum(1 for x in rows if x["ok"])
    return {"score": score, "total": len(rows),
            "ok": score >= max(3, len(rows) - 1), "rows": rows}


def consolidate() -> dict:
    from . import learning_agenda as la
    from . import learning_recall as lr
    from . import self_kernel
    snap = lr.snapshot()
    facts = la.get_facts().get("facts") or {}
    journal = self_kernel.journal(30)
    mem = {"schema": "meta_dgtf.memory_summary.v1", "at": _now(),
           "facts": snap.get("facts"), "domains": snap.get("domains"),
           "stage": snap.get("stage"), "skills": snap.get("skills"),
           "deep_modules": snap.get("deep_modules"),
           "recent_journal": journal[-20:],
           "fact_keys": sorted(facts.keys())[:500]}
    MEMORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    MEMORY_PATH.write_text(json.dumps(mem, ensure_ascii=False, indent=1),
                           encoding="utf-8")
    return {"path": str(MEMORY_PATH), "facts": mem["facts"],
            "domains": mem["domains"], "skills": mem["skills"]}


def tick(force: bool = False) -> dict:
    d = _load()
    now = time.time()
    if not force and d.get("last_run") and now - float(d["last_run"]) < INTERVAL:
        return {"ok": True, "skipped": "not_due"}
    pr = practice()
    qz = quiz()
    mem = consolidate()
    d["runs"] = int(d.get("runs") or 0) + 1
    d["last_run"] = now
    d["last_practice"] = pr
    d["last_quiz"] = qz
    d["last_memory"] = mem
    d["updated"] = _now()
    _save(d)
    try:
        from . import self_kernel
        self_kernel.append_journal({"type": "self_feedback",
                                    "practice_ok": pr.get("ok"),
                                    "quiz": "%s/%s" % (qz.get("score"), qz.get("total")),
                                    "memory": mem.get("path")})
    except Exception:
        pass
    try:
        from . import self_messages
        failed = [x["q"] for x in qz.get("rows") or [] if not x.get("ok")]
        text = ("我刚在本机做了一轮操作练习和记忆自测：%d 项操作%s，"
                "知识自测 %d/%d 通过；%s。"
                % (len(pr.get("checks") or []),
                   "全部成功" if pr.get("ok") else "有失败",
                   qz.get("score"), qz.get("total"),
                   ("需要补的：" + "、".join(failed[:3])) if failed
                   else "已把结果写进长期记忆摘要"))
        self_messages.push_sa(text, kind="feedback",
                              refs=[str(MEMORY_PATH)])
    except Exception:
        pass
    return {"ok": True, "run": d["runs"], "practice": pr, "quiz": qz,
            "memory": mem, "state": d}


def status() -> dict:
    d = _load()
    return {"ok": True, "runs": int(d.get("runs") or 0),
            "last_run": d.get("last_run") or 0,
            "last_practice": d.get("last_practice") or {},
            "last_quiz": d.get("last_quiz") or {},
            "last_memory": d.get("last_memory") or {},
            "interval_s": INTERVAL, "path": str(MEMORY_PATH)}


__all__ = ["practice", "quiz", "consolidate", "tick", "status"]
