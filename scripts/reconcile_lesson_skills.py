# -*- coding: utf-8 -*-
"""Reconcile legacy polluted lesson/skill validation state (SA V0.16.28).

V0.16.25 阻断了新通胀，但历史数据里仍有：
- checks 1000+ 却没有任何 check_evidence 的 validated 教训（monitor 空转产物）；
- 由这些教训链接、无两条不同真实成功证据的 active 技能（含“水的沸点”等垃圾）。

本脚本默认 dry-run；`--apply` 前先备份两个 jsonl 到 dgtf_memory/edit_backups/：
- unsubstantiated validated lesson -> observing，checks 归 0，保留 legacy_checks；
- 其 linked active skill -> candidate，success_count/fail_count 归 0，保留 legacy 字段；
  必须重新积累 2 条不同证据才可再晋升；
- 非 lesson 链接的 active 技能、证据充足的 lesson/skill 一律不动。
"""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import failure_reflection as fr  # noqa: E402
from dgtf_engine.sa import skill_lifecycle as sl  # noqa: E402

OUT = ROOT / "docs" / "reports" / "lesson_skill_provenance_latest.json"


def audit() -> dict:
    lessons = fr._rows()
    skills = sl._load()
    fixed_lessons = []
    fixed_skills = []
    linked_ids = set()
    bad_skill_ids = set()
    for r in lessons:
        sid = str(r.get("skill_id") or "")
        if sid:
            linked_ids.add(sid)
        if str(r.get("status")) == "validated":
            evs = list(dict.fromkeys(
                str(x) for x in (r.get("check_evidence") or []) if str(x).strip()))
            if len(evs) < 2:
                bad_skill_ids.add(sid)
                fixed_lessons.append({
                    "id": r.get("id"), "skill": sid,
                    "checks": int(r.get("checks") or 0),
                    "distinct_evidence": len(evs),
                    "symptom": str(r.get("symptom") or "")[:160],
                })
    for s in skills:
        if (str(s.get("status")) == "active"
                and str(s.get("id")) in bad_skill_ids):
            fixed_skills.append({
                "id": s.get("id"), "name": str(s.get("name") or "")[:160],
                "success_count": int(s.get("success_count") or 0),
                "fail_count": int(s.get("fail_count") or 0),
            })
    return {"lessons": lessons, "skills": skills,
            "fixed_lessons": fixed_lessons, "fixed_skills": fixed_skills,
            "bad_skill_ids": bad_skill_ids, "linked_ids": linked_ids}


def reconcile(apply: bool = False) -> dict:
    a = audit()
    lessons = a["lessons"]
    skills = a["skills"]
    fixed_l, fixed_s = [], []
    if apply:
        backup_dir = ROOT / "dgtf_memory" / "edit_backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        backups = []
        for label, path in (("failure_lessons", fr.LESSONS),
                            ("skills", sl.SKILLS_PATH)):
            if path.is_file():
                dst = backup_dir / ("%s_before_reconcile_%s%s" % (
                    label, stamp, path.suffix))
                shutil.copy2(str(path), str(dst))
                backups.append(str(dst))
        for r in lessons:
            if str(r.get("status")) != "validated":
                continue
            evs = list(dict.fromkeys(
                str(x) for x in (r.get("check_evidence") or []) if str(x).strip()))
            if len(evs) >= 2:
                continue
            r["legacy_status"] = "validated"
            r["legacy_checks"] = int(r.get("checks") or 0)
            r["status"] = "observing"
            r["checks"] = 0
            r["reset_reason"] = "legacy_unsubstantiated_validation"
            r["reset_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            fixed_l.append(r.get("id"))
        bad = a["bad_skill_ids"]
        for s in skills:
            if str(s.get("status")) != "active" or str(s.get("id")) not in bad:
                continue
            s["legacy_status"] = "active"
            s["legacy_success_count"] = int(s.get("success_count") or 0)
            s["legacy_fail_count"] = int(s.get("fail_count") or 0)
            s["legacy_evidence"] = list(s.get("evidence") or [])
            s["status"] = "candidate"
            s["success_count"] = 0
            s["fail_count"] = 0
            s["evidence"] = []
            s["demote_reason"] = "legacy_unsubstantiated_validation"
            s["demoted_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            fixed_s.append(s.get("id"))
        if fixed_l or fixed_s:
            fr._save_rows(lessons)
            sl._save(skills)
        rep = {
            "schema": "dgtf.lesson_skill_provenance.v1",
            "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "applied": True,
            "backups": backups,
            "fixed_lessons": fixed_l, "fixed_skills": fixed_s,
            "audit": {"fixed_lessons": a["fixed_lessons"],
                      "fixed_skills": a["fixed_skills"]},
        }
    else:
        rep = {
            "schema": "dgtf.lesson_skill_provenance.v1",
            "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "applied": False,
            "fixed_lessons": [], "fixed_skills": [],
            "audit": {"fixed_lessons": a["fixed_lessons"],
                      "fixed_skills": a["fixed_skills"]},
        }
    try:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=1),
                       encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    return rep


def main() -> int:
    apply = "--apply" in sys.argv[1:]
    rep = reconcile(apply=apply)
    print(json.dumps({
        "applied": rep.get("applied"),
        "lessons_would_fix": len(rep["audit"]["fixed_lessons"]),
        "skills_would_fix": len(rep["audit"]["fixed_skills"]),
        "fixed_lessons": len(rep.get("fixed_lessons") or []),
        "fixed_skills": len(rep.get("fixed_skills") or []),
        "backups": rep.get("backups") or [],
    }, ensure_ascii=False, indent=1)[:4000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
