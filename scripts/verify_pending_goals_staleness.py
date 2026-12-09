# -*- coding: utf-8 -*-
"""只读判定：3 个 pending 目标哪些前提已失效 / 产物已存在。

背景：policy.next_goal 选中 g-d120b2c11a71（p=2），但它的前提是
「30+ 脏文件待收敛」，而当前工作区是干净的。本脚本核对三个目标的
验收标准与当前工作区的实际状态，判断自主循环会不会扎进无效目标。

严格只读：不改 goals.json，不写任何产物，只做检查与报告。
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FAILED = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail)[:160] if detail else ""))
    if not cond:
        FAILED.append(name)


def git(*args):
    try:
        return subprocess.run(["git", *args], cwd=str(ROOT),
                              capture_output=True, text=True,
                              timeout=20).stdout.strip()
    except Exception:
        return ""


def main():
    dirty = [ln for ln in git("status", "--porcelain").splitlines() if ln.strip()]
    print("当前工作区脏文件数: %d" % len(dirty))

    goals = json.loads((ROOT / "dgtf_memory" / "autonomy" / "goals.json")
                       .read_text(encoding="utf-8")).get("goals", [])
    pending = [g for g in goals if str(g.get("status")) == "pending"]
    pending.sort(key=lambda g: (int(g.get("priority") if g.get("priority") is not None else 5),
                                str(g.get("created_at") or "")))
    print("pending 目标数: %d" % len(pending))
    print()

    # ---- 目标 1：脏状态收敛 ----
    g1 = next((g for g in pending if g.get("id") == "g-d120b2c11a71"), {})
    print("=== #1 %s ===" % g1.get("title"))
    # 目标写于 2026-12-03，当时 30+ 脏文件；现在是「个位数」，前提实质失效。
    # 注意不能用 ==0 作判据：本验证脚本自身未提交就会产生 1 个脏文件。
    premise_dead = len(dirty) < 10
    plan = ROOT / "docs" / "reports" / "dirty_commit_plan_latest.json"
    print("  前提（30+ 脏文件）: %s" % ("已实质失效：%d 脏文件" % len(dirty) if premise_dead
                                      else "仍成立：%d 脏文件" % len(dirty)))
    print("  产物 dirty_commit_plan_latest.json: %s" % ("存在" if plan.exists() else "不存在"))
    check("#1 前提确实失效（验证判断）", premise_dead, "%d dirty" % len(dirty))

    # ---- 目标 2：一键回归脚本 ----
    g2 = next((g for g in pending if g.get("id") == "g-e341333e189c"), {})
    print("\n=== #2 %s ===" % g2.get("title"))
    art2 = ROOT / "docs" / "reports" / "app_health_regression_latest.json"
    script2 = ROOT / "scripts" / "app_health_probe.py"
    readme = ROOT / "dgtf_app" / "README.md"
    readme_has = "app_health_probe" in (readme.read_text(encoding="utf-8")
                                        if readme.exists() else "")
    print("  app_health_probe.py: %s" % ("存在" if script2.exists() else "不存在"))
    print("  app_health_regression_latest.json: %s" % ("存在" if art2.exists() else "不存在"))
    print("  README 提及 probe: %s" % readme_has)
    check("#2 回归产物未生成（验证判断）", not art2.exists())

    # ---- 目标 3：fast_gate 复现入口 ----
    g3 = next((g for g in pending if g.get("id") == "g-3645608e0531"), {})
    print("\n=== #3 %s ===" % g3.get("title"))
    art3 = ROOT / "docs" / "reports" / "fast_gate_repro_latest.json"
    repro_scripts = list((ROOT / "scripts").glob("*fast_gate*repro*"))
    print("  fast_gate_repro_latest.json: %s" % ("存在" if art3.exists() else "不存在"))
    print("  复现脚本: %s" % ([p.name for p in repro_scripts] or "无"))
    check("#3 复现产物未生成（验证判断）", not art3.exists())

    # ---- 结论 ----
    print("\n=== 结论 ===")
    if premise_dead and not plan.exists():
        print("  目标 #1 前提已失效，但验收产物缺失 ⇒ 严格意义上未完成；")
        print("  让它跑会先发现「没有脏状态可收敛」，属于空转一轮。")
    print("  三个目标都没有 stale/premise-dead 标记字段：")
    has_stale = any("stale" in g or "premise" in g for g in pending)
    check("目标无 stale 标记（发现事实）", not has_stale)
    print("  ⇒ policy 只看 status=pending，不会跳过前提已失效的目标。")

    print("\nTOTAL %d · FAIL %d" % (6, len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
