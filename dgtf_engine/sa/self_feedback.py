# -*- coding: utf-8 -*-
"""Computer-operation practice + self-feedback memory loop.

SA performs a small, reversible operation on the local computer, verifies it,
then quizzes its own learned knowledge and consolidates a memory summary. This
closes the loop: operate -> verify -> recall test -> remediate gaps -> memory.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT / "dgtf_memory" / "self" / "practice"
STATE_PATH = ROOT / "dgtf_memory" / "self" / "feedback_state.json"
MEMORY_PATH = ROOT / "dgtf_memory" / "self" / "memory_summary.json"
GAP_PATH = ROOT / "dgtf_memory" / "self" / "feedback_gaps.jsonl"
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


def _append_gap(question: str, domain: str, detail: str = "") -> None:
    try:
        GAP_PATH.parent.mkdir(parents=True, exist_ok=True)
        rec = {"id": "gap-" + hashlib.sha1((question + _now()).encode()).hexdigest()[:10],
               "question": question, "domain": domain, "status": "open",
               "detail": str(detail or "")[:500], "at": _now()}
        with GAP_PATH.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + chr(10))
    except Exception:
        pass


def _resolve_gap(question: str) -> None:
    try:
        if not GAP_PATH.is_file():
            return
        rows = []
        for line in GAP_PATH.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                r = json.loads(line)
            except Exception:
                continue
            if str(r.get("question")) == str(question) and r.get("status") == "open":
                r["status"] = "resolved"
                r["resolved_at"] = _now()
            rows.append(r)
        GAP_PATH.write_text("".join(json.dumps(r, ensure_ascii=False) + chr(10)
                                    for r in rows), encoding="utf-8")
    except Exception:
        pass


def _domain_for(question: str) -> str:
    q = str(question or "")
    if re.search(r"(显卡|内存|磁盘|硬件)", q):
        return "hardware"
    if re.search(r"(底层代码|核心模块|代码)", q):
        return "code_deep"
    if re.search(r"(学过|学习|记忆)", q):
        return "memory"
    return "general"


def _remediate(question: str) -> dict:
    """Re-run the narrow source of the failed self-test question."""
    domain = _domain_for(question)
    try:
        if domain == "hardware":
            from dgtf_engine.sa import host_profile
            r = host_profile.refresh(record=True)
            return {"domain": domain, "ok": bool(r.get("ok")),
                    "summary": str(r.get("summary") or "")[:300]}
        if domain == "code_deep":
            from dgtf_engine.sa import code_learning
            r = code_learning.learn()
            return {"domain": domain, "ok": bool(r.get("ok")),
                    "summary": str(r.get("summary") or "")[:300]}
        if domain == "memory":
            from dgtf_engine.sa import self_kernel
            self_kernel.refresh_state()
            return {"domain": domain, "ok": True,
                    "summary": "已刷新自我状态与记忆快照"}
    except Exception as exc:  # noqa: BLE001
        return {"domain": domain, "ok": False,
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
    return {"domain": domain, "ok": True, "summary": "无可执行的定向补学动作"}


def practice() -> dict:
    DIR.mkdir(parents=True, exist_ok=True)
    out = {"file": "", "screen": "", "checks": []}
    p = DIR / "roundtrip.txt"
    payload = ("SA practice " + _now()).encode("utf-8")
    p.write_bytes(payload)
    readback = p.read_bytes()
    digest = hashlib.sha256(readback).hexdigest()
    out["file"] = str(p)
    out["checks"].append({"name": "file_roundtrip", "ok": readback == payload,
                          "sha256": digest[:16]})
    # ★ 2026-12-23：清理失败（如运行环境 safe-delete 拦截 unlink）不得中断
    #   整个自反馈周期 —— 否则 practice 抛异常 → tick 在写 last_run 前中断 →
    #   600s 节流失效 → autonomy 每轮重试并刷屏（曾连刷 3532 行、自测停滞 21h）。
    try:
        p.unlink(missing_ok=True)
    except Exception:  # noqa: BLE001
        pass
    try:
        import pyautogui
        shot = DIR / "screen.png"
        pyautogui.screenshot(str(shot))
        ok = shot.is_file() and shot.stat().st_size > 1000
        out["screen"] = str(shot)
        out["checks"].append({"name": "screen_observation", "ok": bool(ok),
                              "bytes": shot.stat().st_size if shot.is_file() else 0})
        try:
            w, h = pyautogui.size()
            x, y = pyautogui.position()
            out["checks"].append({"name": "desktop_observation", "ok": w > 0 and h > 0,
                                  "screen": [int(w), int(h)],
                                  "cursor": [int(x), int(y)]})
        except Exception as exc:  # noqa: BLE001
            out["checks"].append({"name": "desktop_observation", "ok": False,
                                  "error": str(exc)[:160]})
    except Exception as exc:  # noqa: BLE001
        out["checks"].append({"name": "screen_observation", "ok": False,
                              "error": str(exc)[:200]})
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
    # 4. local eyes/hands: screenshot + local OCR test + short mouse move
    try:
        from dgtf_engine.sa import local_vision
        lh = local_vision.practice()
        out["eyes_hands"] = lh
        out["checks"].append({"name": "local_eyes",
                              "ok": bool((lh.get("eyes") or {}).get("ok")),
                              "local_ocr": bool(lh.get("local_ocr_ok")),
                              "ocr_text": str(lh.get("ocr_text") or "")[:80]})
        out["checks"].append({"name": "local_hands",
                              "ok": bool((lh.get("hands") or {}).get("ok"))})
        _typing = lh.get("window_typing")
        if _typing:
            out["checks"].append({"name": "local_window_typing",
                                  "ok": bool((_typing or {}).get("ok")),
                                  "readback": str((_typing or {}).get("readback") or "")[:80]})
        try:
            from dgtf_engine.sa import self_tooling
            _tool = self_tooling.tick(force=True)
            out["tooling"] = _tool.get("exercise") or _tool
            out["checks"].append({"name": "local_tool_task",
                                  "ok": bool(_tool.get("ok")),
                                  "checks": [(c.get("name"), c.get("ok"))
                                             for c in _tool.get("checks") or []]})
        except Exception as exc:  # noqa: BLE001
            out["checks"].append({"name": "local_tool_task", "ok": False,
                                  "error": str(exc)[:200]})
    except Exception as exc:  # noqa: BLE001
        out["checks"].append({"name": "local_eyes_hands", "ok": False,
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
    from dgtf_engine.sa import self_kernel
    rows = []
    for q, expected in QUIZ:
        try:
            a = self_kernel.answer_query(q)
            text = str(a.get("answer") or "")
        except Exception as exc:  # noqa: BLE001
            text = "ERR:" + str(exc)[:100]
        ok = any(str(e).lower() in text.lower() for e in expected)
        rows.append({"q": q, "ok": ok, "expected": expected, "answer": text[:500],
                     "domain": _domain_for(q)})
        if ok:
            _resolve_gap(q)
        else:
            _append_gap(q, _domain_for(q), text[:300])
    score = sum(1 for x in rows if x["ok"])
    return {"score": score, "total": len(rows),
            "ok": score >= max(3, len(rows) - 1), "rows": rows}


def remediate_failures(qz: dict) -> list:
    out = []
    for row in qz.get("rows") or []:
        if row.get("ok"):
            continue
        r = _remediate(str(row.get("q") or ""))
        out.append({"question": row.get("q"), "remediation": r})
    return out


def consolidate() -> dict:
    from dgtf_engine.sa import learning_agenda as la
    from dgtf_engine.sa import learning_recall as lr
    from dgtf_engine.sa import self_kernel
    snap = lr.snapshot()
    facts = la.get_facts().get("facts") or {}
    journal = self_kernel.journal(30)
    mem = {"schema": "meta_dgtf.memory_summary.v1", "at": _now(),
           "facts": snap.get("facts"), "domains": snap.get("domains"),
           "stage": snap.get("stage"), "skills": snap.get("skills"),
           "deep_modules": snap.get("deep_modules"),
           "last_quiz": _load().get("last_quiz") or {},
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
    # ★ 2026-12-23：逐阶段兜底 —— 任一阶段异常仍要走到末尾写 last_run，否则
    #   600s 节流失效，autonomy 每轮（~20s）重试同一失败并在错误日志刷屏。
    try:
        pr = practice()
    except Exception as exc:  # noqa: BLE001
        pr = {"ok": False, "checks": [],
              "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
    try:
        qz = quiz()
    except Exception as exc:  # noqa: BLE001
        qz = {"score": 0, "total": 0, "ok": False, "rows": [],
              "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
    try:
        remediation = remediate_failures(qz)
        if remediation:
            qz = quiz()
    except Exception as exc:  # noqa: BLE001
        remediation = [{"error": "%s: %s" % (type(exc).__name__,
                                             str(exc)[:200])}]
    try:
        mem = consolidate()
    except Exception as exc:  # noqa: BLE001
        mem = {"error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
    d["runs"] = int(d.get("runs") or 0) + 1
    d["last_run"] = now
    d["last_practice"] = pr
    d["last_quiz"] = qz
    d["last_remediation"] = remediation
    d["last_memory"] = mem
    d["updated"] = _now()
    _save(d)
    try:
        from dgtf_engine.sa import self_kernel
        self_kernel.append_journal({"type": "self_feedback",
                                    "practice_ok": pr.get("ok"),
                                    "quiz": "%s/%s" % (qz.get("score"), qz.get("total")),
                                    "remediation": len(remediation),
                                    "memory": mem.get("path")})
    except Exception:
        pass
    try:
        from dgtf_engine.sa import self_messages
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
            "remediation": remediation, "memory": mem, "state": d}


def status() -> dict:
    d = _load()
    return {"ok": True, "runs": int(d.get("runs") or 0),
            "last_run": d.get("last_run") or 0,
            "last_practice": d.get("last_practice") or {},
            "last_quiz": d.get("last_quiz") or {},
            "last_remediation": d.get("last_remediation") or [],
            "last_memory": d.get("last_memory") or {},
            "interval_s": INTERVAL, "memory_path": str(MEMORY_PATH),
            "gap_path": str(GAP_PATH)}


__all__ = ["practice", "quiz", "consolidate", "remediate_failures", "tick", "status"]
