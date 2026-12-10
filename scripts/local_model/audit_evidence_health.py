#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""证据健康审计（V2.2.106；2026-12-11 增加时效判据）。

fast_gate 一项：各门禁最新证据必须处于 PASS 状态（失败计数为 0、通过数 > 0）。

★ 2026-12-11 补时效：此前只判「fail==0 && pass>0」，**完全不看证据多旧**。
  实测本机 app_selftest 证据 161 小时未刷新仍显示 PASS，probe 证据 598 小时
  且是 V2.4.1 时代生成（引擎已 V2.4.5）——证据层让门禁恒绿。
  现在入库证据（v2_tests / app_selftest）超过阈值判红，逼着刷新。

分级：
- 入库证据（git 跟踪）：超龄 = FAIL（阻塞）
- probe：outputs/ 被 gitignore，不阻塞；只报年龄与引擎版本偏差（信息项）
  —— 否则没有 outputs/ 的 checkout 永远无法提交。
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
DOCS = ROOT / "docs"
PROBE = ROOT / "outputs" / "_e2e_local" / "_layer_goals_probe_latest.json"

# 默认 7 天：记忆里「selftest 连红 11 天没人发现」，7 天能在中途拦住。
# 环境变量可调，便于临时放宽后仍留下痕迹。
DEFAULT_MAX_AGE_H = float(os.environ.get("DGTF_EVIDENCE_MAX_AGE_H") or 168.0)


def _j(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def _age_h(p: Path) -> float:
    try:
        return (time.time() - p.stat().st_mtime) / 3600.0
    except Exception:  # noqa: BLE001
        return -1.0


def _engine_version() -> str:
    best = None
    for p in (ROOT / "dgtf_engine" / "dgtf_v2" / "engine").glob("Meta-DGTF-V*.py"):
        m = re.search(r"V(\d+)\.(\d+)\.(\d+)\.py$", p.name)
        if not m:
            continue
        key = tuple(int(x) for x in m.groups())
        if best is None or key > best[0]:
            best = (key, "V%d.%d.%d" % key)
    return best[1] if best else ""


def main() -> int:
    rows = []

    def add(name, ok, detail="", blocking=True):
        rows.append((name, ok, detail, blocking))

    def fmt_age(p: Path, limit: float) -> str:
        a = _age_h(p)
        if a < 0:
            return "无证据文件"
        mark = "**过期**" if a > limit else "新鲜"
        return "%.1fh前/阈值%.0fh(%s)" % (a, limit, mark)

    v2p = DOCS / "v2_tests_latest.json"
    v2 = _j(v2p)
    v2_ok = bool(v2) and not v2.get("fail") and int(v2.get("passed") or 0) > 0
    v2_fresh = _age_h(v2p) >= 0 and _age_h(v2p) <= DEFAULT_MAX_AGE_H
    add("v2_tests", v2_ok and v2_fresh,
        "pass=%s fail=%s %s" % (v2.get("passed"), v2.get("fail"),
                                fmt_age(v2p, DEFAULT_MAX_AGE_H)))

    stp = DOCS / "app_selftest_latest.json"
    st = _j(stp)
    st_ok = bool(st) and not st.get("fail") and int(st.get("pass") or 0) > 0
    st_fresh = _age_h(stp) >= 0 and _age_h(stp) <= DEFAULT_MAX_AGE_H
    add("app_selftest", st_ok and st_fresh,
        "pass=%s fail=%s %s" % (st.get("pass"), st.get("fail"),
                                fmt_age(stp, DEFAULT_MAX_AGE_H)))

    # ★ [V2.2.109 hotfix] 不再把 acceptance 作为阻塞项：
    #   验收内部第一步就是 fast_gate；若 acceptance 自身失败被写进证据，
    #   下一次验收的 fast_gate 会因 evidence_health 判红而再次失败 —— 自指循环。
    #   验收证据由 release_process（通过数/新鲜度）单独校验。
    acp = DOCS / "acceptance_latest.json"
    ac = _j(acp)
    add("acceptance(信息项)", bool(ac) and int(ac.get("passed") or 0) > 0,
        "pass=%s fail=%s %s（不阻塞，见注释）"
        % (ac.get("passed"), ac.get("failed"), fmt_age(acp, DEFAULT_MAX_AGE_H)),
        blocking=False)

    # probe：outputs/ 不入库，不作为阻塞项；但年龄与引擎版本偏差必须可见。
    pr = _j(PROBE)
    pr_ok = bool(pr) and not pr.get("fail") and int(pr.get("pass") or 0) > 0
    pr_age = fmt_age(PROBE, DEFAULT_MAX_AGE_H)
    pr_engine = str((pr.get("meta") or {}).get("engine_version") or "?")
    cur_engine = _engine_version()
    ver_note = ("" if pr_engine == cur_engine
                else " **版本偏差 %s≠%s**" % (pr_engine, cur_engine))
    add("probe(信息项)", pr_ok,
        "pass=%s fail=%s %s%s（outputs/ 不入库，不阻塞）"
        % (pr.get("pass"), pr.get("fail"), pr_age, ver_note),
        blocking=False)

    bad = [r for r in rows if not r[1] and r[3]]
    for name, ok, detail, blocking in rows:
        tag = "" if blocking else " [信息项]"
        print(("PASS " if ok else "FAIL ") + "%s%s: %s" % (name, tag, detail))
    print("evidence items=%d fail=%d (阈值 %.0fh)"
          % (len(rows), len(bad), DEFAULT_MAX_AGE_H))
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
